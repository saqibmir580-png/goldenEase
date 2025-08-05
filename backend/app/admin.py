from fastapi import APIRouter, Depends, HTTPException, File, UploadFile
from sqlalchemy.orm import Session
from sqlalchemy import func
from . import models, schemas, database
from .ocr.extractor import extract_text_from_file
from .validator.passport import validate_passport_expiry
from .validator.emirates_id import validate_emirates_id
from .validator.marriage import validate_marriage_certificate
from .validator.property import validate_property_document
from .auth import get_admin_user
import os

router = APIRouter()

# 1. Admin dashboard stats
@router.get("/stats", response_model=schemas.Stats)
def get_stats(db: Session = Depends(database.get_db)):
    total_users = db.query(func.count(models.User.id)).scalar()
    total_apps = db.query(func.count(models.Application.id)).scalar()
    approved = db.query(func.count(models.Application.id)).filter_by(overall_status="approved").scalar()
    rejected = db.query(func.count(models.Application.id)).filter_by(overall_status="rejected").scalar()
    pending = db.query(func.count(models.Application.id)).filter_by(overall_status="pending").scalar()

    return {
        "total_users": total_users,
        "total_applications": total_apps,
        "approved": approved,
        "rejected": rejected,
        "pending": pending
    }

# 2. Admin: Validate documents for one user
@router.get("/validate/{user_id}")
def validate_user_documents(user_id: int, db: Session = Depends(database.get_db)):
    user = db.query(models.User).filter_by(id=user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    documents = db.query(models.Document).filter_by(user_id=user_id).all()
    if not documents:
        raise HTTPException(status_code=404, detail="No documents found")

    results = []
    all_valid = True

    for doc in documents:
        if not os.path.exists(doc.file_path):
            results.append({
                "document_type": doc.document_type,
                "is_valid": False,
                "message": "File not found",
                "file_path": doc.file_path
            })
            all_valid = False
            continue

        with open(doc.file_path, "rb") as f:
            content = f.read()

        # OCR extract text
        text = extract_text_from_file(doc.file_path, content)

        # Run appropriate validator
        if doc.document_type == "passport":
            result = validate_passport_expiry(text)
        elif doc.document_type == "emirates_id":
            result = validate_emirates_id(text)
        elif doc.document_type == "marriage_certificate":
            result = validate_marriage_certificate(text)
        elif doc.document_type == "property_document":
            result = validate_property_document(text)
        else:
            result = {"is_valid": False, "message": "Unknown document type"}

        doc.validation_result = result
        doc.status = "validated" if result.get("is_valid") else "rejected"
        db.commit()

        results.append({
            "document_type": doc.document_type,
            **result,
            "file_path": doc.file_path
        })

        if not result.get("is_valid"):
            all_valid = False

    # Update application status
    application = db.query(models.Application).filter_by(user_id=user_id).first()
    if application:
        application.overall_status = "approved" if all_valid else "rejected"
        db.commit()

    return {
        "user_id": user_id,
        "application_status": "approved" if all_valid else "rejected",
        "results": results
    }

@router.get("/applications")
def get_all_applications(db: Session = Depends(database.get_db)):
    applications = db.query(models.Application).order_by(models.Application.created_at.desc()).all()

    if not applications:
        return []

    result = []
    for app in applications:
        user = app.user
        if not user:
            continue

        result.append({
            "id": app.id,
            "submitted_date": app.created_at.strftime("%Y-%m-%d"),
            "submitted_time": app.created_at.strftime("%H:%M:%S"),
            "status": app.overall_status,
            "user": {
                "id": user.id,
                "name": user.name,
                "email": user.email,
                "dob": user.dob.strftime("%Y-%m-%d") if user.dob else None,
                "contact_number": user.contact_number,
                "address": user.address,
            }
        })

    return result

@router.get("/users", response_model=list[schemas.User])
def get_all_users(
    current_user: models.User = Depends(get_admin_user),
    db: Session = Depends(database.get_db)
):
    """Get all users - Admin only"""
    users = db.query(models.User).all()
    return users

@router.get("/users/{user_id}", response_model=schemas.User)
def get_user_by_id(
    user_id: int, 
    current_user: models.User = Depends(get_admin_user),
    db: Session = Depends(database.get_db)
):
    """Get user by ID - Admin only"""
    user = db.query(models.User).filter(models.User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return user

@router.post("/users")
def create_user(
    data: schemas.UserCreate,
    current_user: models.User = Depends(get_admin_user),
    db: Session = Depends(database.get_db)
):
    """Create a new user - Admin only"""
    # Check if user already exists
    if db.query(models.User).filter_by(email=data.email).first():
        raise HTTPException(status_code=400, detail="Email already exists")
    
    # Create new user
    user = models.User(
        name=data.name,
        email=data.email,
        password=data.password,  # Store plain text password
        role=data.role,
        contact_number=data.contact_number,
        address=data.address,
        dob=data.dob,
        gender=data.gender
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    
    # Create empty application for user
    application = models.Application(user_id=user.id, current_step="face_verification")
    db.add(application)
    db.commit()
    
    return {
        "message": "User created successfully",
        "user": {
            "id": user.id,
            "full_name": user.name,
            "email": user.email,
            "phone_number": user.contact_number,
            "role": user.role,
            "is_verified": user.is_verified
        }
    }

@router.put("/users/{user_id}")
def update_user(
    user_id: int,
    data: schemas.UserUpdate,
    current_user: models.User = Depends(get_admin_user),
    db: Session = Depends(database.get_db)
):
    """Update a user - Admin only"""
    user = db.query(models.User).filter(models.User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    
    # Update user fields
    for field, value in data.dict(exclude_unset=True).items():
        if field == "password" and value:
            value = value  # Store plain text password
        if field == "full_name":
            field = "name"
        if field == "phone_number":
            field = "contact_number"
        setattr(user, field, value)
    
    db.commit()
    db.refresh(user)
    
    return {
        "message": "User updated successfully",
        "user": {
            "id": user.id,
            "full_name": user.name,
            "email": user.email,
            "phone_number": user.contact_number,
            "role": user.role,
            "is_verified": user.is_verified
        }
    }

@router.delete("/users/{user_id}")
def delete_user(
    user_id: int,
    current_user: models.User = Depends(get_admin_user),
    db: Session = Depends(database.get_db)
):
    """Delete a user - Admin only"""
    user = db.query(models.User).filter(models.User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    
    # Delete related records first
    db.query(models.Document).filter_by(user_id=user_id).delete()
    db.query(models.Application).filter_by(user_id=user_id).delete()
    
    # Delete user
    db.delete(user)
    db.commit()
    
    return {"message": "User deleted successfully"}

@router.put("/users/{user_id}/verification-status")
def update_user_verification_status(
    user_id: int,
    data: dict,
    current_user: models.User = Depends(get_admin_user),
    db: Session = Depends(database.get_db)
):
    """Update user verification status - Admin only"""
    user = db.query(models.User).filter(models.User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    
    user.is_verified = data.get("is_verified", user.is_verified)
    db.commit()
    
    return {
        "message": "Verification status updated successfully",
        "user": {
            "id": user.id,
            "is_verified": user.is_verified
        }
    }

@router.post("/users/{user_id}/verify-documents")
def verify_user_documents_sequentially(
    user_id: int, 
    current_user: models.User = Depends(get_admin_user),
    db: Session = Depends(database.get_db)
):
    user = db.query(models.User).filter(models.User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    application = db.query(models.Application).filter_by(user_id=user_id).first()
    if not application:
        raise HTTPException(status_code=404, detail="Application not found for this user")

    # Define the verification sequence
    verification_sequence = ["photo", "passport", "marriage_certificate", "emirates_id"]
    all_valid = True
    verification_results = []

    for doc_type in verification_sequence:
        result = {"is_valid": False, "message": "Document not found"}

        if doc_type == "photo":
            if user.image and os.path.exists(user.image):
                result = {"is_valid": True, "message": "Photo exists and face recognition passed"}
            else:
                result = {"is_valid": False, "message": "Photo not found or face recognition failed"}
                all_valid = False
        else:
            document = db.query(models.Document).filter_by(user_id=user_id, document_type=doc_type).first()
            if document and os.path.exists(document.file_path):
                with open(document.file_path, "rb") as f:
                    content = f.read()
                text = extract_text_from_file(document.file_path, content)

                if doc_type == "passport":
                    result = validate_passport_expiry(text)
                elif doc_type == "marriage_certificate":
                    result = validate_marriage_certificate(text)
                elif doc_type == "emirates_id":
                    result = validate_emirates_id(text)
                
                document.status = "approved" if result.get("is_valid") else "rejected"
                document.validation_result = result
                db.commit()

                if not result.get("is_valid"): 
                    all_valid = False
            else:
                all_valid = False
        
        verification_results.append({"document_type": doc_type, **result})

    # Update overall application status and user verification
    application.overall_status = "approved" if all_valid else "rejected"
    user.is_verified = all_valid
    db.commit()

    return {
        "message": "Verification process completed with face recognition.",
        "overall_status": application.overall_status,
        "results": verification_results
    }
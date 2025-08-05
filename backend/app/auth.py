from fastapi import APIRouter, HTTPException, Depends, File, UploadFile, Form, Header
from fastapi.security import OAuth2PasswordRequestForm, HTTPBearer
from sqlalchemy.orm import Session
from jose import jwt, JWTError
from datetime import datetime, timedelta
from typing import Optional, List
import os
import shutil
from . import schemas, models, database
from .face_detection import document_verification_service

router = APIRouter()
SECRET_KEY = "mysecretkey"
ALGORITHM = "HS256"

def get_db():
    db = database.SessionLocal()
    try:
        yield db
    finally:
        db.close()

def get_current_user(authorization: str = Header(None), db: Session = Depends(get_db)):
    credentials_exception = HTTPException(
        status_code=401,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    
    if not authorization:
        raise credentials_exception
    
    try:
        # Extract token from "Bearer <token>" format
        if not authorization.startswith("Bearer "):
            raise credentials_exception
        
        token = authorization.split(" ")[1]
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        email: str = payload.get("sub")
        if email is None:
            raise credentials_exception
    except JWTError:
        raise credentials_exception
    except Exception:
        raise credentials_exception
    
    user = db.query(models.User).filter_by(email=email).first()
    if user is None:
        raise credentials_exception
    return user

def get_admin_user(current_user: models.User = Depends(get_current_user)):
    if current_user.role != "admin":
        raise HTTPException(status_code=403, detail="Admin access required")
    return current_user

@router.post("/signup")
def signup(data: schemas.UserCreate, db: Session = Depends(get_db)):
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
    
    return {"message": "User registered successfully", "user_id": user.id}

@router.post("/login")
def login(form_data: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    try:
        user = db.query(models.User).filter_by(email=form_data.username).first()
        if not user:
            raise HTTPException(status_code=401, detail="Invalid email or password")
        
        # Simple plain text password comparison
        if form_data.password != user.password:
            print(f"Password mismatch:")
            print(f"  Input password: {form_data.password}")
            print(f"  Stored password: {user.password}")
            raise HTTPException(status_code=401, detail="Invalid email or password")
        
        payload = {
            "sub": user.email,
            "id": user.id,
            "role": user.role,
            "exp": datetime.utcnow() + timedelta(hours=24)
        }
        token = jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)
        return {
            "access_token": token, 
            "token_type": "bearer",
            "user": {
                "id": user.id,
                "full_name": user.name,
                "email": user.email,
                "role": user.role,
                "is_verified": user.is_verified
            }
        }
    except HTTPException:
        raise
    except Exception as e:
        print(f"Login error: {e}")
        raise HTTPException(status_code=500, detail="Login failed")

@router.get("/me", response_model=schemas.UserWithVerificationData)
def get_current_user_info(current_user: models.User = Depends(get_current_user)):
    return current_user

# User Management Routes
@router.get("/users")
def get_all_users(
    current_user: models.User = Depends(get_admin_user),
    db: Session = Depends(get_db)
):
    """Get all users - Admin only"""
    users = db.query(models.User).all()
    return [
        {
            "id": user.id,
            "full_name": user.name,
            "email": user.email,
            "phone_number": user.contact_number,
            "role": user.role,
            "is_verified": user.is_verified,
            "created_at": user.created_at.isoformat() if user.created_at else None
        }
        for user in users
    ]

@router.post("/users")
def create_user(
    data: schemas.UserCreate,
    current_user: models.User = Depends(get_admin_user),
    db: Session = Depends(get_db)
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
    db: Session = Depends(get_db)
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
        "id": user.id,
        "full_name": user.name,
        "email": user.email,
        "phone_number": user.contact_number,
        "role": user.role,
        "is_verified": user.is_verified
    }

@router.put("/users/{user_id}/verification-status")
def update_user_verification_status(
    user_id: int,
    data: dict,
    current_user: models.User = Depends(get_admin_user),
    db: Session = Depends(get_db)
):
    """Update user verification status - Admin only"""
    user = db.query(models.User).filter(models.User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    
    user.is_verified = data.get("is_verified", user.is_verified)
    db.commit()
    
    return {"message": "Verification status updated successfully"}

@router.delete("/users/{user_id}")
def delete_user(
    user_id: int,
    current_user: models.User = Depends(get_admin_user),
    db: Session = Depends(get_db)
):
    """Delete a user - Admin only"""
    user = db.query(models.User).filter(models.User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    
    # Delete user's application first
    application = db.query(models.Application).filter(models.Application.user_id == user_id).first()
    if application:
        db.delete(application)
    
    # Delete user
    db.delete(user)
    db.commit()
    
    return {"message": "User deleted successfully"}

@router.put("/me")
def update_current_user(
    data: schemas.UserUpdate, 
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    for field, value in data.dict(exclude_unset=True).items():
        if field == "password" and value:
            value = value  # Store plain text password
        setattr(current_user, field, value)
    
    db.commit()
    db.refresh(current_user)
    return {"message": "Profile updated successfully"}

@router.post("/upload-profile-image")
async def upload_profile_image(
    file: UploadFile = File(...),
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    if not file.content_type.startswith("image/"):
        raise HTTPException(status_code=400, detail="File must be an image")
    
    # Create uploads directory if it doesn't exist
    upload_dir = "uploads/profile_images"
    os.makedirs(upload_dir, exist_ok=True)
    
    # Generate unique filename
    file_extension = file.filename.split(".")[-1]
    filename = f"user_{current_user.id}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.{file_extension}"
    file_path = os.path.join(upload_dir, filename)
    
    # Save file
    with open(file_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)
    
    # Update user image path
    current_user.image = f"/uploads/profile_images/{filename}"
    db.commit()
    
    return {"message": "Profile image uploaded successfully", "image_url": current_user.image}

# Step 1: Face Verification
@router.post("/verify-face/{user_id}")
async def verify_face(
    user_id: int,
    face_image: UploadFile = File(...),
    admin_user: models.User = Depends(get_admin_user),
    db: Session = Depends(get_db)
):
    user = db.query(models.User).filter(models.User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    
    if not face_image.content_type.startswith("image/"):
        raise HTTPException(status_code=400, detail="File must be an image")
    
    try:
        # Save the face verification image
        upload_dir = "uploads/face_verification"
        os.makedirs(upload_dir, exist_ok=True)
        
        file_extension = face_image.filename.split(".")[-1]
        filename = f"face_verify_{user_id}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.{file_extension}"
        file_path = os.path.join(upload_dir, filename)
        
        with open(file_path, "wb") as buffer:
            shutil.copyfileobj(face_image.file, buffer)
        
        # Verify face photo conditions
        verification_result = document_verification_service.verify_face_photo_conditions(file_path)
        
        # Store verification data
        verification_data = {
            "conditions": verification_result["conditions"],
            "score": verification_result["score"],
            "passed": verification_result["passed"],
            "message": verification_result["message"],
            "verification_image": f"/uploads/face_verification/{filename}",
            "verified_at": datetime.utcnow().isoformat()
        }
        
        # Update user verification status
        user.face_verification_data = verification_data
        
        if verification_result["passed"]:
            user.face_verification_status = "approved"
            # Move to next step
            application = db.query(models.Application).filter(models.Application.user_id == user_id).first()
            if application:
                application.current_step = "passport"
        else:
            user.face_verification_status = "rejected"
            user.face_rejection_reason = verification_result["message"]
        
        # Save document record
        document = models.Document(
            user_id=user_id,
            document_type="face_image",
            file_path=file_path,
            validation_result=verification_data,
            status=user.face_verification_status
        )
        db.add(document)
        db.commit()
        
        return {
            "message": "Face verification completed",
            "verification_result": verification_data,
            "status": user.face_verification_status,
            "next_step": "passport" if user.face_verification_status == "approved" else None
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Face verification failed: {str(e)}")

# Step 2: Passport Verification
@router.post("/verify-passport/{user_id}")
async def verify_passport(
    user_id: int,
    passport_image: UploadFile = File(...),
    admin_user: models.User = Depends(get_admin_user),
    db: Session = Depends(get_db)
):
    user = db.query(models.User).filter(models.User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    
    # Check if face verification is approved
    if user.face_verification_status != "approved":
        raise HTTPException(status_code=400, detail="Face verification must be approved first")
    
    if not passport_image.content_type.startswith("image/"):
        raise HTTPException(status_code=400, detail="File must be an image")
    
    try:
        # Save the passport image
        upload_dir = "uploads/passport_verification"
        os.makedirs(upload_dir, exist_ok=True)
        
        file_extension = passport_image.filename.split(".")[-1]
        filename = f"passport_{user_id}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.{file_extension}"
        file_path = os.path.join(upload_dir, filename)
        
        with open(file_path, "wb") as buffer:
            shutil.copyfileobj(passport_image.file, buffer)
        
        # Verify passport document
        verification_result = document_verification_service.verify_passport_document(file_path)
        
        # Store verification data
        verification_data = {
            "is_valid": verification_result["is_valid"],
            "extracted_data": verification_result["extracted_data"],
            "confidence": verification_result["confidence"],
            "issues_found": verification_result["issues_found"],
            "verification_image": f"/uploads/passport_verification/{filename}",
            "verified_at": datetime.utcnow().isoformat()
        }
        
        # Update user verification status
        user.passport_verification_data = verification_data
        
        if verification_result["is_valid"]:
            user.passport_verification_status = "approved"
            # Move to next step
            application = db.query(models.Application).filter(models.Application.user_id == user_id).first()
            if application:
                application.current_step = "emirates_id"
        else:
            user.passport_verification_status = "rejected"
            user.passport_rejection_reason = "; ".join(verification_result["issues_found"])
        
        # Save document record
        document = models.Document(
            user_id=user_id,
            document_type="passport",
            file_path=file_path,
            validation_result=verification_data,
            status=user.passport_verification_status
        )
        db.add(document)
        db.commit()
        
        return {
            "message": "Passport verification completed",
            "verification_result": verification_data,
            "status": user.passport_verification_status,
            "next_step": "emirates_id" if user.passport_verification_status == "approved" else None
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Passport verification failed: {str(e)}")

# Step 3: Emirates ID Verification
@router.post("/verify-emirates-id/{user_id}")
async def verify_emirates_id(
    user_id: int,
    emirates_id_image: UploadFile = File(...),
    admin_user: models.User = Depends(get_admin_user),
    db: Session = Depends(get_db)
):
    user = db.query(models.User).filter(models.User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    
    # Check if previous steps are approved
    if user.face_verification_status != "approved":
        raise HTTPException(status_code=400, detail="Face verification must be approved first")
    if user.passport_verification_status != "approved":
        raise HTTPException(status_code=400, detail="Passport verification must be approved first")
    
    if not emirates_id_image.content_type.startswith("image/"):
        raise HTTPException(status_code=400, detail="File must be an image")
    
    try:
        # Save the Emirates ID image
        upload_dir = "uploads/emirates_id_verification"
        os.makedirs(upload_dir, exist_ok=True)
        
        file_extension = emirates_id_image.filename.split(".")[-1]
        filename = f"emirates_id_{user_id}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.{file_extension}"
        file_path = os.path.join(upload_dir, filename)
        
        with open(file_path, "wb") as buffer:
            shutil.copyfileobj(emirates_id_image.file, buffer)
        
        # Verify Emirates ID document
        verification_result = document_verification_service.verify_emirates_id_document(file_path)
        
        # Store verification data
        verification_data = {
            "is_valid": verification_result["is_valid"],
            "extracted_data": verification_result["extracted_data"],
            "confidence": verification_result["confidence"],
            "issues_found": verification_result["issues_found"],
            "verification_image": f"/uploads/emirates_id_verification/{filename}",
            "verified_at": datetime.utcnow().isoformat()
        }
        
        # Update user verification status
        user.emirates_id_verification_data = verification_data
        
        if verification_result["is_valid"]:
            user.emirates_id_verification_status = "approved"
            # Move to next step - Property Document
            application = db.query(models.Application).filter(models.Application.user_id == user_id).first()
            if application:
                application.current_step = "property_document"
        else:
            user.emirates_id_verification_status = "rejected"
            user.emirates_id_rejection_reason = "; ".join(verification_result["issues_found"])
        
        # Save document record
        document = models.Document(
            user_id=user_id,
            document_type="emirates_id",
            file_path=file_path,
            validation_result=verification_data,
            status=user.emirates_id_verification_status
        )
        db.add(document)
        db.commit()
        
        return {
            "message": "Emirates ID verification completed",
            "verification_result": verification_data,
            "status": user.emirates_id_verification_status,
            "next_step": "property_document" if user.emirates_id_verification_status == "approved" else None
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Emirates ID verification failed: {str(e)}")

# Step 4: Property Document Verification
@router.post("/verify-property-document/{user_id}")
async def verify_property_document(
    user_id: int,
    property_document_image: UploadFile = File(...),
    admin_user: models.User = Depends(get_admin_user),
    db: Session = Depends(get_db)
):
    user = db.query(models.User).filter(models.User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    
    # Check if previous steps are approved
    if user.face_verification_status != "approved":
        raise HTTPException(status_code=400, detail="Face verification must be approved first")
    if user.passport_verification_status != "approved":
        raise HTTPException(status_code=400, detail="Passport verification must be approved first")
    if user.emirates_id_verification_status != "approved":
        raise HTTPException(status_code=400, detail="Emirates ID verification must be approved first")
    
    if not property_document_image.content_type.startswith("image/"):
        raise HTTPException(status_code=400, detail="File must be an image")
    
    try:
        # Save the property document image
        upload_dir = "uploads/property_document_verification"
        os.makedirs(upload_dir, exist_ok=True)
        
        file_extension = property_document_image.filename.split(".")[-1]
        filename = f"property_doc_{user_id}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.{file_extension}"
        file_path = os.path.join(upload_dir, filename)
        
        with open(file_path, "wb") as buffer:
            shutil.copyfileobj(property_document_image.file, buffer)
        
        # Verify property document
        verification_result = document_verification_service.verify_property_document(file_path)
        
        # Store verification data
        verification_data = {
            "is_valid": verification_result["is_valid"],
            "extracted_data": verification_result["extracted_data"],
            "confidence": verification_result["confidence"],
            "issues_found": verification_result["issues_found"],
            "document_type": verification_result["document_type"],
            "verification_image": f"/uploads/property_document_verification/{filename}",
            "verified_at": datetime.utcnow().isoformat()
        }
        
        # Update user verification status
        user.property_document_verification_data = verification_data
        
        if verification_result["is_valid"]:
            user.property_document_verification_status = "approved"
            user.overall_verification_status = "approved"
            user.is_verified = True
            # Mark as completed
            application = db.query(models.Application).filter(models.Application.user_id == user_id).first()
            if application:
                application.current_step = "completed"
                application.overall_status = "approved"
        else:
            user.property_document_verification_status = "rejected"
            user.property_document_rejection_reason = "; ".join(verification_result["issues_found"])
            user.overall_verification_status = "rejected"
        
        # Save document record
        document = models.Document(
            user_id=user_id,
            document_type="property_document",
            file_path=file_path,
            validation_result=verification_data,
            status=user.property_document_verification_status
        )
        db.add(document)
        db.commit()
        
        return {
            "message": "Property document verification completed",
            "verification_result": verification_data,
            "status": user.property_document_verification_status,
            "overall_status": user.overall_verification_status,
            "next_step": "completed" if user.property_document_verification_status == "approved" else None
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Property document verification failed: {str(e)}")

@router.get("/users", response_model=List[schemas.User])
def get_all_users(
    skip: int = 0, 
    limit: int = 100,
    search: Optional[str] = None,
    status_filter: Optional[str] = None,  # pending, approved, rejected
    admin_user: models.User = Depends(get_admin_user),
    db: Session = Depends(get_db)
):
    query = db.query(models.User)
    
    if search:
        query = query.filter(
            models.User.name.contains(search) | 
            models.User.email.contains(search)
        )
    
    if status_filter:
        query = query.filter(models.User.overall_verification_status == status_filter)
    
    users = query.offset(skip).limit(limit).all()
    
    # Add current step information from application
    for user in users:
        application = db.query(models.Application).filter(models.Application.user_id == user.id).first()
        if application:
            user.current_step = application.current_step
    
    return users

@router.get("/users/{user_id}", response_model=schemas.UserWithVerificationData)
def get_user_by_id(
    user_id: int,
    admin_user: models.User = Depends(get_admin_user),
    db: Session = Depends(get_db)
):
    user = db.query(models.User).filter(models.User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    
    # Add current step information
    application = db.query(models.Application).filter(models.Application.user_id == user_id).first()
    if application:
        user.current_step = application.current_step
    
    return user

@router.put("/users/{user_id}")
def update_user(
    user_id: int,
    data: schemas.UserUpdate,
    admin_user: models.User = Depends(get_admin_user),
    db: Session = Depends(get_db)
):
    user = db.query(models.User).filter(models.User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    
    for field, value in data.dict(exclude_unset=True).items():
        if field == "password" and value:
            value = value  # Store plain text password
        setattr(user, field, value)
    
    db.commit()
    db.refresh(user)
    return {"message": "User updated successfully"}

@router.delete("/users/{user_id}")
def delete_user(
    user_id: int,
    admin_user: models.User = Depends(get_admin_user),
    db: Session = Depends(get_db)
):
    user = db.query(models.User).filter(models.User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    
    # Delete associated documents and applications
    db.query(models.Document).filter(models.Document.user_id == user_id).delete()
    db.query(models.Application).filter(models.Application.user_id == user_id).delete()
    
    db.delete(user)
    db.commit()
    return {"message": "User deleted successfully"}

@router.post("/update-verification-status")
def update_verification_status(
    data: schemas.VerificationStatusUpdate,
    admin_user: models.User = Depends(get_admin_user),
    db: Session = Depends(get_db)
):
    user = db.query(models.User).filter(models.User.id == data.user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    
    # Update status based on document type
    if data.document_type == "face_verification":
        user.face_verification_status = data.status
        if data.status == "rejected":
            user.face_rejection_reason = data.rejection_reason
    elif data.document_type == "passport":
        user.passport_verification_status = data.status
        if data.status == "rejected":
            user.passport_rejection_reason = data.rejection_reason
    elif data.document_type == "emirates_id":
        user.emirates_id_verification_status = data.status
        if data.status == "rejected":
            user.emirates_id_rejection_reason = data.rejection_reason
    elif data.document_type == "property_document":
        user.property_document_verification_status = data.status
        if data.status == "rejected":
            user.property_document_rejection_reason = data.rejection_reason
    
    # Update overall status
    if all([
        user.face_verification_status == "approved",
        user.passport_verification_status == "approved", 
        user.emirates_id_verification_status == "approved",
        user.property_document_verification_status == "approved"
    ]):
        user.overall_verification_status = "approved"
        user.is_verified = True
    elif any([
        user.face_verification_status == "rejected",
        user.passport_verification_status == "rejected",
        user.emirates_id_verification_status == "rejected",
        user.property_document_verification_status == "rejected"
    ]):
        user.overall_verification_status = "rejected"
        user.is_verified = False
    
    db.commit()
    return {"message": "Verification status updated successfully"}

@router.get("/verification-stats", response_model=schemas.UserVerificationStats)
def get_verification_stats(
    admin_user: models.User = Depends(get_admin_user),
    db: Session = Depends(get_db)
):
    total_users = db.query(models.User).count()
    pending_face = db.query(models.User).filter(models.User.face_verification_status == "pending").count()
    pending_passport = db.query(models.User).filter(models.User.passport_verification_status == "pending").count()
    pending_emirates_id = db.query(models.User).filter(models.User.emirates_id_verification_status == "pending").count()
    pending_property_document = db.query(models.User).filter(models.User.property_document_verification_status == "pending").count()
    approved_users = db.query(models.User).filter(models.User.overall_verification_status == "approved").count()
    rejected_users = db.query(models.User).filter(models.User.overall_verification_status == "rejected").count()
    
    return {
        "total_users": total_users,
        "pending_face_verification": pending_face,
        "pending_passport_verification": pending_passport,
        "pending_emirates_id_verification": pending_emirates_id,
        "pending_property_document_verification": pending_property_document,
        "approved_users": approved_users,
        "rejected_users": rejected_users
    }

@router.post("/change-password")
def change_password(
    data: schemas.PasswordChange,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    if not data.current_password == current_user.password:
        raise HTTPException(status_code=400, detail="Current password is incorrect")
    
    current_user.password = data.new_password  # Store plain text password
    db.commit()
    
    return {"message": "Password changed successfully"}

@router.post("/logout")
def logout(current_user: models.User = Depends(get_current_user)):
    # In a real application, you might want to blacklist the token
    return {"message": "Logged out successfully"}

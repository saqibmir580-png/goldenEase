from pydantic import BaseModel, EmailStr
from datetime import date, datetime
from typing import Optional, Dict, Any

class UserCreate(BaseModel):
    name: str
    email: EmailStr
    password: str
    role: str = "user"
    dob: Optional[date] = None
    contact_number: Optional[str] = None
    address: Optional[str] = None
    gender: Optional[str] = None

class UserUpdate(BaseModel):
    name: Optional[str] = None
    email: Optional[EmailStr] = None
    password: Optional[str] = None
    dob: Optional[date] = None
    contact_number: Optional[str] = None
    address: Optional[str] = None
    gender: Optional[str] = None
    role: Optional[str] = None

class UserLogin(BaseModel):
    email: EmailStr
    password: str

class PasswordChange(BaseModel):
    current_password: str
    new_password: str

class User(BaseModel):
    id: int
    name: str
    email: str
    dob: Optional[date] = None
    contact_number: Optional[str] = None
    address: Optional[str] = None
    image: Optional[str] = None
    is_verified: bool
    gender: Optional[str] = None
    role: Optional[str] = None
    created_at: datetime
    
    # Verification status fields
    face_verification_status: str = "pending"
    passport_verification_status: str = "pending"
    emirates_id_verification_status: str = "pending"
    property_document_verification_status: str = "pending"
    overall_verification_status: str = "pending"
    
    # Current verification step
    current_step: Optional[str] = "face_verification"

    class Config:
        orm_mode = True

class UserWithVerificationData(User):
    face_verification_data: Optional[Dict[str, Any]] = None
    passport_verification_data: Optional[Dict[str, Any]] = None
    emirates_id_verification_data: Optional[Dict[str, Any]] = None
    property_document_verification_data: Optional[Dict[str, Any]] = None
    face_rejection_reason: Optional[str] = None
    passport_rejection_reason: Optional[str] = None
    emirates_id_rejection_reason: Optional[str] = None
    property_document_rejection_reason: Optional[str] = None

class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"
    role: str
    user_id: int
    name: str

class FaceVerificationResult(BaseModel):
    is_match: bool
    confidence: float
    verification_image: str
    verified_at: str
    conditions_met: Dict[str, bool]
    overall_score: float

class PassportVerificationResult(BaseModel):
    is_valid: bool
    extracted_data: Dict[str, Any]
    confidence: float
    verification_image: str
    verified_at: str
    issues_found: list = []

class EmiratesIdVerificationResult(BaseModel):
    is_valid: bool
    extracted_data: Dict[str, Any]
    confidence: float
    verification_image: str
    verified_at: str
    issues_found: list = []

class PropertyDocumentVerificationResult(BaseModel):
    is_valid: bool
    extracted_data: Dict[str, Any]
    confidence: float
    verification_image: str
    verified_at: str
    issues_found: list = []
    document_type: str  # title_deed, lease_agreement, utility_bill, etc.

class VerificationStatusUpdate(BaseModel):
    user_id: int
    document_type: str  # face_verification, passport, emirates_id, property_document
    status: str  # approved, rejected
    rejection_reason: Optional[str] = None

class UserVerificationStats(BaseModel):
    total_users: int
    pending_face_verification: int
    pending_passport_verification: int
    pending_emirates_id_verification: int
    pending_property_document_verification: int
    approved_users: int
    rejected_users: int

class Stats(BaseModel):
    total_users: int
    total_applications: int
    approved: int
    rejected: int
    pending: int

    class Config:
        orm_mode = True

class FaceVerificationResult(BaseModel):
    is_match: bool
    confidence: float
    verification_image: str
    verified_at: str

class Stats(BaseModel):
    total_users: int
    total_applications: int
    approved: int
    rejected: int
    pending: int

    class Config:
        orm_mode = True

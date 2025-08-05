from sqlalchemy import Column, Integer, String, ForeignKey, DateTime, JSON, Date, Boolean, Text
from sqlalchemy.orm import relationship
from datetime import datetime
from .database import Base

class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True)
    name = Column(String)
    email = Column(String, unique=True)
    password = Column(String)
    role = Column(String, default="user")
    dob = Column(Date)
    contact_number = Column(String) 
    address = Column(String)  
    image = Column(String, nullable=True)
    is_verified = Column(Boolean, default=False)
    gender = Column(String, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    
    # Verification status fields
    face_verification_status = Column(String, default="pending")  # pending, approved, rejected
    passport_verification_status = Column(String, default="pending")
    emirates_id_verification_status = Column(String, default="pending")
    property_document_verification_status = Column(String, default="pending")
    overall_verification_status = Column(String, default="pending")
    
    # Verification data
    face_verification_data = Column(JSON, nullable=True)
    passport_verification_data = Column(JSON, nullable=True)
    emirates_id_verification_data = Column(JSON, nullable=True)
    property_document_verification_data = Column(JSON, nullable=True)
    
    # Rejection reasons
    face_rejection_reason = Column(Text, nullable=True)
    passport_rejection_reason = Column(Text, nullable=True)
    emirates_id_rejection_reason = Column(Text, nullable=True)
    property_document_rejection_reason = Column(Text, nullable=True)

    documents = relationship("Document", back_populates="user")
    application = relationship("Application", uselist=False, back_populates="user")

class Application(Base):
    __tablename__ = "applications"
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"))
    overall_status = Column(String, default="pending")
    remarks = Column(String)
    created_at = Column(DateTime, default=datetime.utcnow)
    
    # Verification step tracking
    current_step = Column(String, default="face_verification")  # face_verification, passport, emirates_id, property_document, completed
    step_completed_at = Column(DateTime, nullable=True)

    user = relationship("User", back_populates="application")

class Document(Base):
    __tablename__ = "documents"
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"))
    document_type = Column(String)  # face_image, passport, emirates_id, property_document
    file_path = Column(String)
    validation_result = Column(JSON)
    status = Column(String, default="pending")
    uploaded_at = Column(DateTime, default=datetime.utcnow)
    verified_at = Column(DateTime, nullable=True)

    user = relationship("User", back_populates="documents")

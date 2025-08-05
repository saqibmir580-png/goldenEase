import os
import sys
from sqlalchemy import create_engine
from app.database import Base, SQLALCHEMY_DATABASE_URL
from app import models
from app.database import SessionLocal
from passlib.context import CryptContext

def reset_database():
    """Reset and recreate the database with proper schema"""
    
    # Remove existing database file
    db_file = ".document_validation.db"
    if os.path.exists(db_file):
        os.remove(db_file)
        print(f"✅ Removed existing database: {db_file}")
    
    # Create new engine and tables
    engine = create_engine(SQLALCHEMY_DATABASE_URL)
    Base.metadata.create_all(bind=engine)
    print("✅ Created all database tables with proper schema")
    
    # Create default admin user
    pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
    db = SessionLocal()
    
    try:
        # Create admin user
        admin_user = models.User(
            name="Admin User",
            email="admin@example.com",
            password=pwd_context.hash("admin123"),
            role="admin",
            is_verified=True,
            face_verification_status="approved",
            passport_verification_status="approved", 
            emirates_id_verification_status="approved",
            property_document_verification_status="approved",
            overall_verification_status="approved"
        )
        db.add(admin_user)
        
        # Create a test user
        test_user = models.User(
            name="Test User",
            email="user@example.com",
            password=pwd_context.hash("user123"),
            role="user",
            contact_number="1234567890",
            is_verified=False
        )
        db.add(test_user)
        
        # Create applications for users
        admin_app = models.Application(
            user_id=1,
            overall_status="approved",
            current_step="completed"
        )
        db.add(admin_app)
        
        user_app = models.Application(
            user_id=2,
            overall_status="pending",
            current_step="face_verification"
        )
        db.add(user_app)
        
        db.commit()
        print("✅ Created default users:")
        print("   Admin: admin@example.com / admin123")
        print("   User: user@example.com / user123")
        
    except Exception as e:
        print(f"❌ Error creating default users: {e}")
        db.rollback()
    finally:
        db.close()

if __name__ == "__main__":
    print("🔄 Resetting database...")
    reset_database()
    print("🎉 Database reset complete!")

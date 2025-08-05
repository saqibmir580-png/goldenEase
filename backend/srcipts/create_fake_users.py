import sys, os, random
from faker import Faker
from datetime import datetime, date

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.database import SessionLocal, engine
from app import models

# Drop and recreate all tables
print("Initializing database...")
models.Base.metadata.drop_all(bind=engine)
models.Base.metadata.create_all(bind=engine)
print("Database initialized successfully.")

fake = Faker()
db = SessionLocal()

# Dummy file generator
def create_dummy_file(path, is_image=False):
    # Create files in the main backend uploads directory
    main_backend_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", path))
    os.makedirs(os.path.dirname(main_backend_path), exist_ok=True)
    with open(main_backend_path, "wb") as f:
        if is_image:
            # Minimal JPEG header for fake image
            f.write(b"\xff\xd8\xff\xe0FakeJPEG")
        else:
            # Minimal PDF header
            f.write(b"%PDF-1.4\n%Fake PDF content\n%%EOF")

doc_types = [
    ("passport", "pdf"),
    ("emirates_id", "pdf"),
    ("marriage_certificate", "pdf"),
    ("property_document", "pdf"),
    ("profile_image", "jpg")
]

def create_fake_user():
    # 1. User
    user = models.User(
        name=fake.name(),
        email=fake.email(),
        password="password123",  # Plain text password
        role="user",
        dob=fake.date_of_birth(minimum_age=18, maximum_age=80),
        contact_number=fake.phone_number()[:15],  # Limit to 15 chars
        address=fake.address(),
        gender=random.choice(["Male", "Female"]),
        is_verified=random.choice([True, False]),
        face_verification_status=random.choice(["pending", "approved", "rejected"]),
        passport_verification_status=random.choice(["pending", "approved", "rejected"]),
        emirates_id_verification_status=random.choice(["pending", "approved", "rejected"]),
        property_document_verification_status=random.choice(["pending", "approved", "rejected"]),
        overall_verification_status=random.choice(["pending", "approved", "rejected"]),
        created_at=datetime.utcnow()
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    # 2. Application
    application = models.Application(
        user_id=user.id,
        overall_status="pending",
        remarks="Auto-generated user",
        created_at=datetime.utcnow()
    )
    db.add(application)
    db.commit()

    # 3. Create dummy documents
    user_folder = f"uploads/user_{user.id}"
    for doc_type, ext in doc_types:
        file_path = f"{user_folder}/{doc_type}.{ext}"
        create_dummy_file(file_path, is_image=(ext == "jpg"))

        document = models.Document(
            user_id=user.id,
            document_type=doc_type,
            file_path=file_path,
            status="pending",
            validation_result=None
        )
        db.add(document)

    db.commit()
    print(f"✅ Created user {user.name} with documents")

# Create admin user first
print("Creating admin user...")
admin_user = models.User(
    name="Admin User",
    email="admin@example.com",
    password="admin123",  # Plain text password
    role="admin",
    is_verified=True,
    face_verification_status="approved",
    passport_verification_status="approved", 
    emirates_id_verification_status="approved",
    property_document_verification_status="approved",
    overall_verification_status="approved",
    created_at=datetime.utcnow()
)
db.add(admin_user)
db.commit()
db.refresh(admin_user)

# Create application for admin
admin_app = models.Application(
    user_id=admin_user.id,
    overall_status="approved",
    current_step="completed",
    created_at=datetime.utcnow()
)
db.add(admin_app)
db.commit()
print("✅ Created admin user: admin@example.com / admin123")

# Create fake users
for i in range(10):
    create_fake_user()

db.close()
print("🎉 All fake users and documents created.")
print(f"📊 Database location: {engine.url}")
print("🔄 Now restart your server and login as admin@example.com / admin123")
print("📋 All fake users have password: password123")

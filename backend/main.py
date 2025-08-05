from fastapi import FastAPI
from app import models, admin, auth
from app.database import engine
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
import os

models.Base.metadata.create_all(bind=engine)

app = FastAPI(title="Document Validator API", version="1.0.0")

# Create upload directories
os.makedirs("uploads", exist_ok=True)
os.makedirs("uploads/profile_images", exist_ok=True)
os.makedirs("uploads/face_verification", exist_ok=True)

# Serve static files from the 'uploads' directory
app.mount("/uploads", StaticFiles(directory="uploads"), name="uploads")

origins = [
    "http://localhost:5173",
    "http://localhost:3000",
    "http://127.0.0.1:5173",
    "http://127.0.0.1:3000"
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Root
@app.get("/")
def root():
    return {
        "message": "Welcome to the Document Validator API",
        "version": "1.0.0",
        "features": [
            "User Management",
            "Authentication",
            "Face Detection & Verification",
            "Document Validation",
            "Admin Panel"
        ]
    }

# Health check endpoint
@app.get("/health")
def health_check():
    return {"status": "healthy", "service": "document-validator-api"}

# Routes - Include auth routes at root level for /login and /signup
app.include_router(auth.router, tags=["Authentication & User Management"])
app.include_router(admin.router, prefix="/admin", tags=["Admin Panel"])

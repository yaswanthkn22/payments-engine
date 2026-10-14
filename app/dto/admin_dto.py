from datetime import datetime
from pydantic import BaseModel, EmailStr, Field

class CheckEmailRequest(BaseModel):
    email: str = Field(..., description="Admin email address to check against the whitelist")

class CheckEmailResponse(BaseModel):
    allowed: bool
    exists: bool
    email: str
    message: str

class SetupAdminRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=100, description="Full name of admin")
    email: str = Field(..., description="Whitelisted admin email address")
    password: str = Field(..., min_length=8, description="Admin password (at least 8 characters)")

class AdminLoginRequest(BaseModel):
    email: str = Field(..., description="Registered admin email address")
    password: str = Field(..., description="Admin password")

class AdminResponse(BaseModel):
    id: str
    name: str
    email: str
    created_at: datetime

    class Config:
        from_attributes = True

class AdminTokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    admin: AdminResponse

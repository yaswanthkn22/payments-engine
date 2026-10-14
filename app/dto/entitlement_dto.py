from datetime import datetime
from typing import Optional
from pydantic import BaseModel

class UserEntitlementResponse(BaseModel):
    id: int
    app_id: str
    user_id: str
    plan_id: str
    starts_at: datetime
    expires_at: datetime
    status: str
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True

class AccessCheckResponse(BaseModel):
    has_active_access: bool
    app_id: str
    user_id: str
    plan_id: Optional[str] = None
    starts_at: Optional[datetime] = None
    expires_at: Optional[datetime] = None
    days_remaining: Optional[int] = None

class UpdateEntitlementRequest(BaseModel):
    status: Optional[str] = None
    expires_at: Optional[datetime] = None


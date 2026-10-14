from datetime import datetime
from typing import Dict, Any, Optional
from pydantic import BaseModel, Field
from app.domain.enums import GatewayType

class CreateAppRequest(BaseModel):
    id: str = Field(..., description="Unique slug for app, e.g. 'project_alpha'")
    name: str = Field(..., description="Human readable name, e.g. 'Project Alpha'")

class AppResponse(BaseModel):
    id: str
    name: str
    created_at: datetime

    class Config:
        from_attributes = True

class ConfigureGatewayRequest(BaseModel):
    gateway: GatewayType
    credentials: Dict[str, Any] = Field(..., description="Gateway specific API keys, secrets, and webhook secrets")
    is_active: bool = True

class AppGatewayConfigResponse(BaseModel):
    id: int
    app_id: str
    gateway: str
    is_active: bool

    class Config:
        from_attributes = True

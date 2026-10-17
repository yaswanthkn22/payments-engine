from datetime import datetime
from typing import Dict, Any, Optional, List
from pydantic import BaseModel, Field, model_validator
from app.domain.enums import GatewayType
from app.dto.gateway_dto import validate_gateway_credentials

class CreateAppRequest(BaseModel):
    id: str = Field(..., description="Unique slug for app, e.g. 'project_alpha'")
    name: str = Field(..., description="Human readable name, e.g. 'Project Alpha'")

class CreateAppResponse(BaseModel):
    id: str
    name: str
    api_key: str = Field(..., description="Secret API key for authenticating app requests. Shown ONLY once.")
    api_key_prefix: str
    created_at: datetime

    class Config:
        from_attributes = True

class AppResponse(BaseModel):
    id: str
    name: str
    api_key_prefix: str
    created_at: datetime

    class Config:
        from_attributes = True

class ConfigureGatewayRequest(BaseModel):
    gateway: GatewayType
    credentials: Dict[str, Any] = Field(..., description="Gateway specific API keys, secrets, and webhook secrets")
    is_active: bool = True

    @model_validator(mode="after")
    def validate_gateway_credentials(self) -> "ConfigureGatewayRequest":
        if not self.credentials or not isinstance(self.credentials, dict):
            raise ValueError("Credentials must be a non-empty dictionary.")
        self.credentials = validate_gateway_credentials(self.gateway, self.credentials)
        return self

class ConfigureGatewaysBatchRequest(BaseModel):
    gateways: List[ConfigureGatewayRequest] = Field(..., min_length=1, description="List of gateway configurations to insert or update")

class CreateAppGatewayConfigDirectRequest(BaseModel):
    app_id: str = Field(..., description="Target App ID")
    gateway: GatewayType
    credentials: Dict[str, Any] = Field(..., description="Gateway specific API keys, secrets, and webhook secrets")
    is_active: bool = True

    @model_validator(mode="after")
    def validate_gateway_credentials(self) -> "CreateAppGatewayConfigDirectRequest":
        if not self.credentials or not isinstance(self.credentials, dict):
            raise ValueError("Credentials must be a non-empty dictionary.")
        self.credentials = validate_gateway_credentials(self.gateway, self.credentials)
        return self

class AppGatewayConfigResponse(BaseModel):
    id: int
    app_id: str
    gateway: str
    is_active: bool

    class Config:
        from_attributes = True

class RotateApiKeyResponse(BaseModel):
    id: str
    api_key: str = Field(..., description="New secret API key for authenticating app requests. Shown ONLY once.")
    api_key_prefix: str
    message: str = "API key successfully rotated. Store this key securely."

    class Config:
        from_attributes = True

class UpdateAppRequest(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=128)

class UpdateAppGatewayConfigRequest(BaseModel):
    is_active: Optional[bool] = None
    credentials: Optional[Dict[str, Any]] = None

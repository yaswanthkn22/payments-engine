from datetime import datetime
from typing import Optional, Dict, Any
from pydantic import BaseModel, Field, AliasChoices

class CreatePlanRequest(BaseModel):
    id: str = Field(..., description="Unique plan slug, e.g. 'pro_monthly'")
    app_id: str = Field(..., description="App slug this plan belongs to")
    name: str = Field(..., description="Display name, e.g. 'Pro Monthly Plan'")
    amount: float = Field(..., gt=0, description="Plan price, e.g. 999.00")
    currency: str = Field("INR", min_length=3, max_length=3, description="Currency code (INR, USD, etc.)")
    duration_days: int = Field(..., gt=0, description="Validity period in days, e.g. 30")
    metadata: Optional[Dict[str, Any]] = Field(default_factory=dict, description="Custom metadata dictionary")

class UpdatePlanRequest(BaseModel):
    name: Optional[str] = None
    amount: Optional[float] = Field(None, gt=0)
    currency: Optional[str] = Field(None, min_length=3, max_length=3)
    duration_days: Optional[int] = Field(None, gt=0)
    is_active: Optional[bool] = None
    metadata: Optional[Dict[str, Any]] = Field(None, description="Custom metadata dictionary")

class PlanResponse(BaseModel):
    id: str
    app_id: str
    name: str
    amount: float
    currency: str
    duration_days: int
    is_active: bool
    metadata: Optional[Dict[str, Any]] = Field(default_factory=dict, validation_alias=AliasChoices("meta_data", "metadata"), serialization_alias="metadata")
    created_at: datetime

    class Config:
        from_attributes = True
        populate_by_name = True

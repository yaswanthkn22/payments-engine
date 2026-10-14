from typing import List
from fastapi import APIRouter, Depends, HTTPException, Query, status
from app.dto.plan_dto import CreatePlanRequest, UpdatePlanRequest, PlanResponse
from app.services.plan_service import PlanService
from app.core.dependencies import get_plan_service

router = APIRouter(prefix="/api/v1/plans", tags=["Dynamic Plan Catalog"])

@router.post("", response_model=PlanResponse, status_code=status.HTTP_201_CREATED)
async def create_plan(
    request: CreatePlanRequest,
    service: PlanService = Depends(get_plan_service)
):
    try:
        plan = await service.create_plan(request)
        return PlanResponse.model_validate(plan)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

@router.get("", response_model=List[PlanResponse])
async def list_plans(
    app_id: str = Query(..., description="App slug to fetch plans for"),
    active_only: bool = Query(True, description="Filter for active plans only"),
    service: PlanService = Depends(get_plan_service)
):
    plans = await service.get_plans_by_app(app_id=app_id, active_only=active_only)
    return [PlanResponse.model_validate(p) for p in plans]

@router.get("/{plan_id}", response_model=PlanResponse)
async def get_plan(
    plan_id: str,
    service: PlanService = Depends(get_plan_service)
):
    plan = await service.get_plan(plan_id)
    if not plan:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Plan '{plan_id}' not found.")
    return PlanResponse.model_validate(plan)

@router.patch("/{plan_id}", response_model=PlanResponse)
async def update_plan(
    plan_id: str,
    request: UpdatePlanRequest,
    service: PlanService = Depends(get_plan_service)
):
    updated = await service.update_plan(plan_id, request)
    if not updated:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Plan '{plan_id}' not found.")
    return PlanResponse.model_validate(updated)

from typing import List, Optional, Union
from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.domain.app import App
from app.dto.plan_dto import CreatePlanRequest, UpdatePlanRequest, PlanResponse
from app.dto.pagination_dto import PaginatedResponse, PaginationMeta
from app.services.plan_service import PlanService
from app.core.dependencies import get_plan_service, get_current_app

router = APIRouter(prefix="/api/v1/plans", tags=["Client Plan Catalog"])

@router.post("", response_model=PlanResponse, status_code=status.HTTP_201_CREATED)
async def create_plan(
    request: CreatePlanRequest,
    current_app: App = Depends(get_current_app),
    service: PlanService = Depends(get_plan_service)
):
    """Creates a new pricing plan for the authenticated tenant app."""
    if request.app_id != current_app.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Forbidden: Authenticated app '{current_app.id}' cannot create plans for '{request.app_id}'."
        )

    try:
        plan = await service.create_plan(request)
        return PlanResponse.model_validate(plan)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

@router.get("", response_model=Union[PaginatedResponse[PlanResponse], List[PlanResponse]])
async def list_plans(
    app_id: Optional[str] = Query(None, description="App slug to fetch plans for"),
    active_only: Optional[bool] = Query(True, description="Filter for active plans only"),
    page: Optional[int] = Query(None, ge=1, description="Page number for pagination"),
    page_size: int = Query(20, ge=1, le=100, description="Items per page"),
    search: Optional[str] = Query(None, description="Search plan name or ID"),
    current_app: App = Depends(get_current_app),
    service: PlanService = Depends(get_plan_service)
):
    """Lists plans belonging to the authenticated tenant app."""
    if app_id and app_id != current_app.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Forbidden: Authenticated app '{current_app.id}' cannot access resources belonging to '{app_id}'."
        )

    target_app_id = current_app.id

    if page is not None:
        items, total = await service.get_paginated_plans(
            page=page,
            page_size=page_size,
            app_id=target_app_id,
            active_only=active_only,
            search=search
        )
        total_pages = (total + page_size - 1) // page_size if total > 0 else 1
        return PaginatedResponse(
            items=[PlanResponse.model_validate(p) for p in items],
            pagination=PaginationMeta(
                page=page,
                page_size=page_size,
                total_records=total,
                total_pages=total_pages,
                has_next=page < total_pages,
                has_prev=page > 1
            )
        )

    plans = await service.get_plans_by_app(app_id=target_app_id, active_only=active_only if active_only is not None else True)
    return [PlanResponse.model_validate(p) for p in plans]

@router.get("/{plan_id}", response_model=PlanResponse)
async def get_plan(
    plan_id: str,
    current_app: App = Depends(get_current_app),
    service: PlanService = Depends(get_plan_service)
):
    """Retrieves a specific plan belonging to the authenticated tenant app."""
    plan = await service.get_plan(plan_id)
    if not plan:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Plan '{plan_id}' not found.")
    if plan.app_id != current_app.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Forbidden: Authenticated app '{current_app.id}' cannot access resources belonging to '{plan.app_id}'."
        )
    return PlanResponse.model_validate(plan)

@router.put("/{plan_id}", response_model=PlanResponse)
@router.patch("/{plan_id}", response_model=PlanResponse)
async def update_plan(
    plan_id: str,
    request: UpdatePlanRequest,
    current_app: App = Depends(get_current_app),
    service: PlanService = Depends(get_plan_service)
):
    """Updates a plan belonging to the authenticated tenant app."""
    plan = await service.get_plan(plan_id)
    if not plan:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Plan '{plan_id}' not found.")
    if plan.app_id != current_app.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Forbidden: Authenticated app '{current_app.id}' cannot access resources belonging to '{plan.app_id}'."
        )

    updated = await service.update_plan(plan_id, request)
    return PlanResponse.model_validate(updated)

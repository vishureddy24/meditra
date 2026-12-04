"""
Clinical Pharmacy Store & Automated Dispensing Verification Router.
Endpoints:
  GET  /api/v1/pharmacy/catalog        — Enriched catalog with live OTC / Rx eligibility
  POST /api/v1/pharmacy/verify-item    — Automated dispensing verification + prospective safety
  POST /api/v1/pharmacy/orders         — Cart checkout, multi-item verification & order persistence
  GET  /api/v1/pharmacy/orders/history — Patient order history
"""

import logging
from typing import Optional
from fastapi import APIRouter, HTTPException, Query, status

from app.api.auth import CurrentUser
from app.schemas.pharmacy import (
    CatalogListResponse,
    CatalogItemResponse,
    VerifyItemRequest,
    VerifyItemResponse,
    CreateOrderRequest,
    PharmacyOrderResponse,
    OrderHistoryResponse,
)
from app.services.pharmacy import dispensing_service

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/pharmacy", tags=["pharmacy"])


@router.get(
    "/catalog",
    response_model=CatalogListResponse,
    summary="Get enriched clinical pharmacy medication catalog",
)
async def get_pharmacy_catalog(
    current_user: CurrentUser,
    patient_id: Optional[str] = Query(default=None, description="Optional scoped patient ID"),
    q: Optional[str] = Query(default=None, description="Search query by brand name, generic salt, or category"),
    filter: str = Query(default="all", description="Eligibility/regulatory filter: all | eligible | otc | rx"),
    category: Optional[str] = Query(default=None, description="Optional therapeutic category filter"),
    page: int = Query(default=1, ge=1, description="1-based catalog page number"),
    limit: int = Query(default=24, ge=1, le=100, description="Items per page"),
    include_discontinued: bool = Query(default=True, description="Include discontinued Indian retail formulations"),
):
    uid = current_user["uid"]
    try:
        pid = patient_id or uid
        result = await dispensing_service.search_catalog(
            owner_user_id=uid,
            patient_id=pid,
            q=q,
            filter_mode=filter,
            category=category,
            page=page,
            limit=limit,
            include_discontinued=include_discontinued,
        )
        return CatalogListResponse(**result)
    except Exception as exc:
        logger.error(f"[Pharmacy Router] Error retrieving catalog for user '{uid}': {exc}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve pharmacy catalog",
        )


@router.post(
    "/verify-item",
    response_model=VerifyItemResponse,
    summary="Verify medication dispensing eligibility and prospective interaction safety",
)
async def verify_pharmacy_item(
    request: VerifyItemRequest,
    current_user: CurrentUser,
    patient_id: Optional[str] = Query(default=None, description="Optional scoped patient ID"),
):
    uid = current_user["uid"]
    try:
        pid = patient_id or uid
        result = await dispensing_service.verify_item(
            owner_user_id=uid,
            patient_id=pid,
            medication_id=request.medication_id,
            quantity=request.quantity,
        )
        return VerifyItemResponse(**result)
    except Exception as exc:
        logger.error(f"[Pharmacy Router] Error verifying item '{request.medication_id}' for user '{uid}': {exc}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to verify medication dispensing eligibility",
        )


@router.post(
    "/orders",
    response_model=PharmacyOrderResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Place pharmacy order with multi-item automated verification and audit logging",
)
async def create_pharmacy_order(
    request: CreateOrderRequest,
    current_user: CurrentUser,
    patient_id: Optional[str] = Query(default=None, description="Optional scoped patient ID"),
):
    uid = current_user["uid"]
    if not request.items:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Order must contain at least one medication item",
        )
    if not request.delivery_address or len(request.delivery_address.strip()) < 5:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Please provide a valid delivery address (minimum 5 characters)",
        )

    try:
        pid = patient_id or uid
        order = await dispensing_service.create_order(
            owner_user_id=uid,
            patient_id=pid,
            items=[it.model_dump() for it in request.items],
            delivery_address=request.delivery_address,
            patient_notes=request.patient_notes,
        )
        return PharmacyOrderResponse(**order)
    except Exception as exc:
        logger.error(f"[Pharmacy Router] Error creating order for user '{uid}': {exc}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to process pharmacy order",
        )


@router.get(
    "/orders/history",
    response_model=OrderHistoryResponse,
    summary="Get patient clinical pharmacy order history",
)
async def get_order_history(
    current_user: CurrentUser,
    patient_id: Optional[str] = Query(default=None, description="Optional scoped patient ID"),
):
    uid = current_user["uid"]
    try:
        pid = patient_id or uid
        orders = await dispensing_service.get_order_history(owner_user_id=uid, patient_id=pid)
        return OrderHistoryResponse(
            total_orders=len(orders),
            orders=[PharmacyOrderResponse(**o) for o in orders],
        )
    except Exception as exc:
        logger.error(f"[Pharmacy Router] Error retrieving order history for user '{uid}': {exc}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve order history",
        )

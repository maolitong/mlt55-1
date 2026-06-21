from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from common.models import get_db

from blood_order_module.schemas import (
    PatientCreate,
    PatientUpdate,
    PatientResponse,
    BloodOrderCreate,
    BloodOrderUpdate,
    BloodOrderResponse,
    OrderApprovalRequest,
    OrderRejectionRequest,
    OrderCancellationRequest,
    PreemptionRequest,
    PreemptionResult,
)
from blood_order_module.services import (
    PatientService,
    OrderService,
)

router = APIRouter(prefix="/order", tags=["临床订血管理"])


@router.post("/patients", response_model=PatientResponse, status_code=status.HTTP_201_CREATED)
def create_patient(patient_in: PatientCreate, db: Session = Depends(get_db)):
    existing = PatientService.get_patient_by_patient_id(db, patient_in.patient_id)
    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="该患者ID已存在",
        )
    return PatientService.create_patient(db, patient_in)


@router.get("/patients", response_model=List[PatientResponse])
def get_patients(
    skip: int = 0,
    limit: int = 100,
    department: Optional[str] = None,
    db: Session = Depends(get_db),
):
    return PatientService.get_patients(db, skip=skip, limit=limit, department=department)


@router.get("/patients/{patient_id}", response_model=PatientResponse)
def get_patient(patient_id: int, db: Session = Depends(get_db)):
    patient = PatientService.get_patient(db, patient_id)
    if not patient:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="患者不存在",
        )
    return patient


@router.put("/patients/{patient_id}", response_model=PatientResponse)
def update_patient(patient_id: int, patient_in: PatientUpdate, db: Session = Depends(get_db)):
    patient = PatientService.update_patient(db, patient_id, patient_in)
    if not patient:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="患者不存在",
        )
    return patient


@router.post("/orders", response_model=BloodOrderResponse, status_code=status.HTTP_201_CREATED)
def create_order(order_in: BloodOrderCreate, db: Session = Depends(get_db)):
    patient = PatientService.get_patient(db, order_in.patient_id)
    if not patient:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="患者不存在",
        )
    return OrderService.create_order(db, order_in)


@router.get("/orders", response_model=List[BloodOrderResponse])
def get_orders(
    skip: int = 0,
    limit: int = 100,
    status: Optional[str] = None,
    urgency_level: Optional[str] = None,
    department: Optional[str] = None,
    patient_id: Optional[int] = None,
    db: Session = Depends(get_db),
):
    return OrderService.get_orders(
        db, skip=skip, limit=limit, status=status,
        urgency_level=urgency_level, department=department,
        patient_id=patient_id,
    )


@router.get("/orders/pending-by-priority", response_model=List[BloodOrderResponse])
def get_pending_orders_by_priority(db: Session = Depends(get_db)):
    return OrderService.get_pending_orders_by_priority(db)


@router.get("/orders/{order_id}", response_model=BloodOrderResponse)
def get_order(order_id: int, db: Session = Depends(get_db)):
    order = OrderService.get_order(db, order_id)
    if not order:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="订血单不存在",
        )
    return order


@router.put("/orders/{order_id}", response_model=BloodOrderResponse)
def update_order(order_id: int, order_in: BloodOrderUpdate, db: Session = Depends(get_db)):
    order = OrderService.update_order(db, order_id, order_in)
    if not order:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="订血单不存在或状态不允许修改",
        )
    return order


@router.post("/orders/{order_id}/approve", response_model=BloodOrderResponse)
def approve_order(
    order_id: int,
    request: OrderApprovalRequest,
    db: Session = Depends(get_db),
):
    order = OrderService.approve_order(db, order_id, request.approved_by, request.notes)
    if not order:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="订血单不存在或状态不允许审核",
        )
    return order


@router.post("/orders/{order_id}/reject", response_model=BloodOrderResponse)
def reject_order(
    order_id: int,
    request: OrderRejectionRequest,
    db: Session = Depends(get_db),
):
    order = OrderService.reject_order(db, order_id, request.reason, request.rejected_by, request.notes)
    if not order:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="订血单不存在或状态不允许拒绝",
        )
    return order


@router.post("/orders/{order_id}/cancel", response_model=BloodOrderResponse)
def cancel_order(
    order_id: int,
    request: OrderCancellationRequest,
    db: Session = Depends(get_db),
):
    order = OrderService.cancel_order(db, order_id, request.reason, request.cancelled_by, request.notes)
    if not order:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="订血单不存在或状态不允许取消",
        )
    return order


@router.post("/orders/preempt", response_model=PreemptionResult)
def process_preemption(
    request: PreemptionRequest,
    db: Session = Depends(get_db),
):
    result = OrderService.process_preemption(
        db, request.urgent_order_id, request.target_order_ids, request.performed_by
    )
    if not result.success:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=result.message,
        )
    return result

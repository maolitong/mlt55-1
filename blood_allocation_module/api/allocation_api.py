from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from common.models import get_db
from blood_allocation_module.schemas import (
    BloodAllocationRequestCreate,
    BloodAllocationRequestResponse,
    BloodAllocationCreate,
    BloodAllocationResponse,
    ApproveAllocationRequest,
    RejectAllocationRequest,
    DispatchAllocationRequest,
    DeliverAllocationRequest,
)
from blood_allocation_module.services import (
    AllocationRequestService,
    BloodAllocationService,
)

router = APIRouter(prefix="/allocations", tags=["血液调剂"])


@router.post("/requests", response_model=BloodAllocationRequestResponse)
def create_request(request_in: BloodAllocationRequestCreate, db: Session = Depends(get_db)):
    return AllocationRequestService.create_request(db, request_in)


@router.get("/requests", response_model=List[BloodAllocationRequestResponse])
def get_requests(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    status: Optional[str] = Query(None),
    urgency: Optional[str] = Query(None),
    rare_blood_type: Optional[str] = Query(None),
    db: Session = Depends(get_db),
):
    return AllocationRequestService.get_requests(db, skip, limit, status, urgency, rare_blood_type)


@router.get("/requests/pending", response_model=List[BloodAllocationRequestResponse])
def get_pending_requests(db: Session = Depends(get_db)):
    return AllocationRequestService.get_pending_requests(db)


@router.get("/requests/{request_id}", response_model=BloodAllocationRequestResponse)
def get_request(request_id: int, db: Session = Depends(get_db)):
    request = AllocationRequestService.get_request(db, request_id)
    if not request:
        raise HTTPException(status_code=404, detail="调剂申请不存在")
    return request


@router.post("/requests/{request_id}/approve", response_model=BloodAllocationRequestResponse)
def approve_request(request_id: int, req: ApproveAllocationRequest, db: Session = Depends(get_db)):
    request = AllocationRequestService.approve_request(db, request_id, req.approved_by, req.notes)
    if not request:
        raise HTTPException(status_code=400, detail="审批失败，当前状态不允许审批")
    return request


@router.post("/requests/{request_id}/reject", response_model=BloodAllocationRequestResponse)
def reject_request(request_id: int, req: RejectAllocationRequest, db: Session = Depends(get_db)):
    request = AllocationRequestService.reject_request(db, request_id, req.approved_by, req.reason)
    if not request:
        raise HTTPException(status_code=400, detail="驳回失败，当前状态不允许驳回")
    return request


@router.post("", response_model=BloodAllocationResponse)
def create_allocation(alloc_in: BloodAllocationCreate, db: Session = Depends(get_db)):
    return BloodAllocationService.create_allocation(db, alloc_in)


@router.get("", response_model=List[BloodAllocationResponse])
def get_allocations(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    status: Optional[str] = Query(None),
    request_id: Optional[int] = Query(None),
    to_hospital: Optional[str] = Query(None),
    db: Session = Depends(get_db),
):
    return BloodAllocationService.get_allocations(db, skip, limit, status, request_id, to_hospital)


@router.get("/{alloc_id}", response_model=BloodAllocationResponse)
def get_allocation(alloc_id: int, db: Session = Depends(get_db)):
    allocation = BloodAllocationService.get_allocation(db, alloc_id)
    if not allocation:
        raise HTTPException(status_code=404, detail="调剂记录不存在")
    return allocation


@router.post("/{alloc_id}/dispatch", response_model=BloodAllocationResponse)
def dispatch_allocation(alloc_id: int, req: DispatchAllocationRequest, db: Session = Depends(get_db)):
    allocation = BloodAllocationService.dispatch_allocation(
        db, alloc_id, req.transport_method, req.courier, req.tracking_number
    )
    if not allocation:
        raise HTTPException(status_code=400, detail="发货失败，当前状态不允许发货")
    return allocation


@router.post("/{alloc_id}/deliver", response_model=BloodAllocationResponse)
def deliver_allocation(alloc_id: int, req: DeliverAllocationRequest, db: Session = Depends(get_db)):
    allocation = BloodAllocationService.deliver_allocation(
        db, alloc_id, req.received_by, req.temperature_on_arrival, req.is_accepted, req.rejection_reason
    )
    if not allocation:
        raise HTTPException(status_code=400, detail="签收失败，当前状态不允许签收")
    return allocation

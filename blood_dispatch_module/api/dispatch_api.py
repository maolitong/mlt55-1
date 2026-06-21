from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from common.models import get_db
from blood_dispatch_module.models import DispatchStatus
from blood_dispatch_module.schemas import (
    BloodDispatchCreate,
    BloodDispatchUpdate,
    BloodDispatchResponse,
    ScanDispatchRequest,
    VerifyDispatchRequest,
    IssueDispatchRequest,
    DeliverDispatchRequest,
    StartTransfusionRequest,
    CompleteTransfusionRequest,
    DispatchIssueValidation,
)
from blood_dispatch_module.services import DispatchService

router = APIRouter(prefix="/dispatches", tags=["发血管理"])


@router.post("", response_model=BloodDispatchResponse)
def create_dispatch(dispatch_in: BloodDispatchCreate, db: Session = Depends(get_db)):
    dispatch = DispatchService.create_dispatch(db, dispatch_in)
    if not dispatch:
        raise HTTPException(status_code=400, detail="配血未完成，无法创建发血记录")
    return dispatch


@router.get("", response_model=List[BloodDispatchResponse])
def get_dispatches(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    status: Optional[str] = Query(None),
    order_id: Optional[int] = Query(None),
    blood_unit_id: Optional[int] = Query(None),
    db: Session = Depends(get_db),
):
    return DispatchService.get_dispatches(db, skip, limit, status, order_id, blood_unit_id)


@router.get("/{dispatch_id}", response_model=BloodDispatchResponse)
def get_dispatch(dispatch_id: int, db: Session = Depends(get_db)):
    dispatch = DispatchService.get_dispatch(db, dispatch_id)
    if not dispatch:
        raise HTTPException(status_code=404, detail="发血记录不存在")
    return dispatch


@router.get("/{dispatch_id}/validate", response_model=DispatchIssueValidation)
def validate_dispatch(dispatch_id: int, db: Session = Depends(get_db)):
    return DispatchService.validate_dispatch(db, dispatch_id)


@router.post("/{dispatch_id}/scan", response_model=BloodDispatchResponse)
def scan_dispatch(dispatch_id: int, request: ScanDispatchRequest, db: Session = Depends(get_db)):
    dispatch = DispatchService.scan_dispatch(db, dispatch_id, request.scanned_by, request.unit_number)
    if not dispatch:
        raise HTTPException(status_code=400, detail="扫码失败，请检查血液单元条码或状态")
    return dispatch


@router.post("/{dispatch_id}/verify", response_model=BloodDispatchResponse)
def verify_dispatch(dispatch_id: int, request: VerifyDispatchRequest, db: Session = Depends(get_db)):
    dispatch = DispatchService.verify_dispatch(db, dispatch_id, request.verified_by)
    if not dispatch:
        raise HTTPException(status_code=400, detail="校验失败，请检查配血状态和血液质量")
    return dispatch


@router.post("/{dispatch_id}/issue", response_model=BloodDispatchResponse)
def issue_dispatch(dispatch_id: int, request: IssueDispatchRequest, db: Session = Depends(get_db)):
    dispatch = DispatchService.issue_dispatch(db, dispatch_id, request.issued_by, request.courier)
    if not dispatch:
        raise HTTPException(status_code=400, detail="发血失败，当前状态不允许发血")
    return dispatch


@router.post("/{dispatch_id}/deliver", response_model=BloodDispatchResponse)
def deliver_dispatch(dispatch_id: int, request: DeliverDispatchRequest, db: Session = Depends(get_db)):
    dispatch = DispatchService.deliver_dispatch(
        db, dispatch_id, request.delivered_to, request.received_by, request.courier
    )
    if not dispatch:
        raise HTTPException(status_code=400, detail="签收失败，当前状态不允许签收")
    return dispatch


@router.post("/{dispatch_id}/start-transfusion", response_model=BloodDispatchResponse)
def start_transfusion(dispatch_id: int, request: StartTransfusionRequest, db: Session = Depends(get_db)):
    dispatch = DispatchService.start_transfusion(db, dispatch_id, request.started_by)
    if not dispatch:
        raise HTTPException(status_code=400, detail="开始输血失败，当前状态不允许")
    return dispatch


@router.post("/{dispatch_id}/complete-transfusion", response_model=BloodDispatchResponse)
def complete_transfusion(dispatch_id: int, request: CompleteTransfusionRequest, db: Session = Depends(get_db)):
    dispatch = DispatchService.complete_transfusion(
        db, dispatch_id, request.completed_by, request.volume_transfused_ml
    )
    if not dispatch:
        raise HTTPException(status_code=400, detail="完成输血失败，当前状态不允许")
    return dispatch


@router.get("/{dispatch_id}/audit-log")
def get_dispatch_audit_log(dispatch_id: int, db: Session = Depends(get_db)):
    dispatch = DispatchService.get_dispatch(db, dispatch_id)
    if not dispatch:
        raise HTTPException(status_code=404, detail="发血记录不存在")
    from blood_dispatch_module.models import DispatchAuditLog
    logs = db.query(DispatchAuditLog).filter(
        DispatchAuditLog.dispatch_id == dispatch_id
    ).order_by(DispatchAuditLog.performed_at.desc()).all()
    return logs

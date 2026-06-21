from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from common.models import get_db
from blood_dispatch_module.schemas import (
    BedsideCheckCreate,
    BedsideCheckUpdate,
    BedsideCheckResponse,
    StartBedsideCheckRequest,
    CompleteBedsideCheckRequest,
    HoldBedsideCheckRequest,
)
from blood_dispatch_module.services import BedsideCheckService

router = APIRouter(prefix="/bedside-checks", tags=["床旁核对"])


@router.post("", response_model=BedsideCheckResponse)
def create_check(check_in: BedsideCheckCreate, db: Session = Depends(get_db)):
    return BedsideCheckService.create_check(db, check_in)


@router.get("", response_model=List[BedsideCheckResponse])
def get_checks(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    dispatch_id: Optional[int] = Query(None),
    status: Optional[str] = Query(None),
    db: Session = Depends(get_db),
):
    return BedsideCheckService.get_checks(db, skip, limit, dispatch_id, status)


@router.get("/{check_id}", response_model=BedsideCheckResponse)
def get_check(check_id: int, db: Session = Depends(get_db)):
    check = BedsideCheckService.get_check(db, check_id)
    if not check:
        raise HTTPException(status_code=404, detail="核对记录不存在")
    return check


@router.post("/{check_id}/start", response_model=BedsideCheckResponse)
def start_check(check_id: int, request: StartBedsideCheckRequest, db: Session = Depends(get_db)):
    check = BedsideCheckService.start_check(db, check_id, request.checked_by, request.verification_method)
    if not check:
        raise HTTPException(status_code=400, detail="开始核对失败，当前状态不允许或已被锁定")
    return check


@router.put("/{check_id}", response_model=BedsideCheckResponse)
def update_check(check_id: int, check_in: BedsideCheckUpdate, db: Session = Depends(get_db)):
    check = BedsideCheckService.update_check(db, check_id, check_in)
    if not check:
        raise HTTPException(status_code=400, detail="更新核对项失败，当前状态不允许修改")
    return check


@router.post("/{check_id}/complete", response_model=BedsideCheckResponse)
def complete_check(check_id: int, request: CompleteBedsideCheckRequest, db: Session = Depends(get_db)):
    check = BedsideCheckService.complete_check(db, check_id, request.second_checker)
    if not check:
        raise HTTPException(status_code=400, detail="完成核对失败，当前状态不允许")
    return check


@router.post("/{check_id}/hold", response_model=BedsideCheckResponse)
def hold_check(check_id: int, request: HoldBedsideCheckRequest, db: Session = Depends(get_db)):
    check = BedsideCheckService.hold_check(db, check_id, request.reason)
    if not check:
        raise HTTPException(status_code=404, detail="核对记录不存在")
    return check


@router.post("/{check_id}/release-hold", response_model=BedsideCheckResponse)
def release_hold(check_id: int, db: Session = Depends(get_db)):
    check = BedsideCheckService.release_hold(db, check_id)
    if not check:
        raise HTTPException(status_code=404, detail="核对记录不存在")
    return check


@router.post("/process-timeouts")
def process_timeouts(db: Session = Depends(get_db)):
    count = BedsideCheckService.process_timeout_checks(db)
    return {"processed": count}

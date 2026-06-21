from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from common.models import get_db
from blood_dispatch_module.schemas import (
    BloodReturnCreate,
    BloodReturnUpdate,
    BloodReturnResponse,
    RestockDecisionRequest,
)
from blood_dispatch_module.services import ReturnService

router = APIRouter(prefix="/returns", tags=["退血管理"])


@router.post("", response_model=BloodReturnResponse)
def create_return(return_in: BloodReturnCreate, db: Session = Depends(get_db)):
    blood_return = ReturnService.create_return(db, return_in)
    if not blood_return:
        raise HTTPException(status_code=400, detail="创建退血记录失败，发血记录不存在或未出库")
    return blood_return


@router.get("", response_model=List[BloodReturnResponse])
def get_returns(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    status: Optional[str] = Query(None),
    return_reason: Optional[str] = Query(None),
    dispatch_id: Optional[int] = Query(None),
    db: Session = Depends(get_db),
):
    return ReturnService.get_returns(db, skip, limit, status, return_reason, dispatch_id)


@router.get("/pending", response_model=List[BloodReturnResponse])
def get_pending_returns(db: Session = Depends(get_db)):
    return ReturnService.get_pending_returns(db)


@router.get("/{return_id}", response_model=BloodReturnResponse)
def get_return(return_id: int, db: Session = Depends(get_db)):
    blood_return = ReturnService.get_return(db, return_id)
    if not blood_return:
        raise HTTPException(status_code=404, detail="退血记录不存在")
    return blood_return


@router.post("/{return_id}/restock-decision", response_model=BloodReturnResponse)
def process_restock_decision(return_id: int, request: RestockDecisionRequest, db: Session = Depends(get_db)):
    if request.decision not in ["RESTOCK", "DISCARD"]:
        raise HTTPException(status_code=400, detail="决策必须是 RESTOCK 或 DISCARD")

    blood_return = ReturnService.process_restock_decision(
        db, return_id, request.decision, request.decided_by, request.disposal_reason
    )
    if not blood_return:
        raise HTTPException(status_code=400, detail="处理退库失败，当前状态不允许")
    return blood_return

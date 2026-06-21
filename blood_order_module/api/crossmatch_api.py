from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from common.models import get_db

from blood_order_module.schemas import (
    CrossmatchSampleCreate,
    CrossmatchSampleUpdate,
    CrossmatchSampleResponse,
    SampleAcceptanceRequest,
    SampleRejectionRequest,
    IrregularAntibodyRecordCreate,
    IrregularAntibodyRecordUpdate,
    IrregularAntibodyRecordResponse,
    CrossmatchResultCreate,
    CrossmatchResultUpdate,
    CrossmatchResultResponse,
    CrossmatchCompleteRequest,
    CrossmatchSummary,
)
from blood_order_module.services import (
    CrossmatchSampleService,
    IrregularAntibodyService,
    CrossmatchResultService,
)

router = APIRouter(prefix="/crossmatch", tags=["交叉配血管理"])


@router.post("/samples", response_model=CrossmatchSampleResponse, status_code=status.HTTP_201_CREATED)
def create_sample(sample_in: CrossmatchSampleCreate, db: Session = Depends(get_db)):
    existing = CrossmatchSampleService.get_sample_by_number(db, sample_in.sample_number)
    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="该样本编号已存在",
        )
    return CrossmatchSampleService.create_sample(db, sample_in)


@router.get("/samples", response_model=List[CrossmatchSampleResponse])
def get_samples(
    skip: int = 0,
    limit: int = 100,
    status: Optional[str] = None,
    patient_id: Optional[int] = None,
    order_id: Optional[int] = None,
    db: Session = Depends(get_db),
):
    return CrossmatchSampleService.get_samples(
        db, skip=skip, limit=limit, status=status,
        patient_id=patient_id, order_id=order_id,
    )


@router.get("/samples/{sample_id}", response_model=CrossmatchSampleResponse)
def get_sample(sample_id: int, db: Session = Depends(get_db)):
    sample = CrossmatchSampleService.get_sample(db, sample_id)
    if not sample:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="样本不存在",
        )
    return sample


@router.put("/samples/{sample_id}", response_model=CrossmatchSampleResponse)
def update_sample(sample_id: int, sample_in: CrossmatchSampleUpdate, db: Session = Depends(get_db)):
    sample = CrossmatchSampleService.update_sample(db, sample_id, sample_in)
    if not sample:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="样本不存在",
        )
    return sample


@router.post("/samples/{sample_id}/accept", response_model=CrossmatchSampleResponse)
def accept_sample(
    sample_id: int,
    request: SampleAcceptanceRequest,
    db: Session = Depends(get_db),
):
    sample = CrossmatchSampleService.accept_sample(
        db, sample_id, request.receiver, request.condition, request.notes
    )
    if not sample:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="样本不存在或状态不允许接收",
        )
    return sample


@router.post("/samples/{sample_id}/reject", response_model=CrossmatchSampleResponse)
def reject_sample(
    sample_id: int,
    request: SampleRejectionRequest,
    db: Session = Depends(get_db),
):
    sample = CrossmatchSampleService.reject_sample(
        db, sample_id, request.reason, request.receiver, request.notes
    )
    if not sample:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="样本不存在或状态不允许拒绝",
        )
    return sample


@router.post("/samples/process-expired")
def process_expired_samples(db: Session = Depends(get_db)):
    count = CrossmatchSampleService.process_expired_samples(db)
    return {"message": f"处理了{count}个过期样本", "count": count}


@router.post("/antibodies", response_model=IrregularAntibodyRecordResponse, status_code=status.HTTP_201_CREATED)
def create_antibody_record(record_in: IrregularAntibodyRecordCreate, db: Session = Depends(get_db)):
    return IrregularAntibodyService.create_record(db, record_in)


@router.get("/antibodies/patient/{patient_id}", response_model=List[IrregularAntibodyRecordResponse])
def get_patient_antibodies(
    patient_id: int,
    active_only: bool = True,
    db: Session = Depends(get_db),
):
    return IrregularAntibodyService.get_patient_records(db, patient_id, active_only)


@router.put("/antibodies/{record_id}", response_model=IrregularAntibodyRecordResponse)
def update_antibody_record(
    record_id: int,
    record_in: IrregularAntibodyRecordUpdate,
    db: Session = Depends(get_db),
):
    record = IrregularAntibodyService.update_record(db, record_id, record_in)
    if not record:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="抗体记录不存在",
        )
    return record


@router.post("/antibodies/{record_id}/deactivate")
def deactivate_antibody_record(
    record_id: int,
    notes: Optional[str] = None,
    db: Session = Depends(get_db),
):
    record = IrregularAntibodyService.deactivate_record(db, record_id, notes)
    if not record:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="抗体记录不存在",
        )
    return {"message": "已停用抗体记录", "record_id": record_id}


@router.post("/results", response_model=CrossmatchResultResponse, status_code=status.HTTP_201_CREATED)
def create_result(result_in: CrossmatchResultCreate, db: Session = Depends(get_db)):
    result = CrossmatchResultService.create_result(db, result_in)
    if not result:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="样本不存在或未被接收/已过期",
        )
    return result


@router.get("/results", response_model=List[CrossmatchResultResponse])
def get_results(
    skip: int = 0,
    limit: int = 100,
    order_id: Optional[int] = None,
    result_status: Optional[str] = None,
    is_compatible: Optional[bool] = None,
    db: Session = Depends(get_db),
):
    return CrossmatchResultService.get_results(
        db, skip=skip, limit=limit, order_id=order_id,
        result_status=result_status, is_compatible=is_compatible,
    )


@router.get("/results/{result_id}", response_model=CrossmatchResultResponse)
def get_result(result_id: int, db: Session = Depends(get_db)):
    result = CrossmatchResultService.get_result(db, result_id)
    if not result:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="配血结果不存在",
        )
    return result


@router.put("/results/{result_id}", response_model=CrossmatchResultResponse)
def update_result(
    result_id: int,
    result_in: CrossmatchResultUpdate,
    db: Session = Depends(get_db),
):
    result = CrossmatchResultService.update_result(db, result_id, result_in)
    if not result:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="配血结果不存在或状态不允许修改",
        )
    return result


@router.post("/results/{result_id}/complete", response_model=CrossmatchResultResponse)
def complete_result(
    result_id: int,
    request: CrossmatchCompleteRequest,
    db: Session = Depends(get_db),
):
    result = CrossmatchResultService.complete_result(db, result_id, request)
    if not result:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="配血结果不存在或状态不允许完成",
        )
    return result


@router.get("/orders/{order_id}/summary", response_model=CrossmatchSummary)
def get_crossmatch_summary(order_id: int, db: Session = Depends(get_db)):
    return CrossmatchResultService.get_crossmatch_summary(db, order_id)


@router.get("/orders/{order_id}/issue-eligibility")
def check_issue_eligibility(order_id: int, db: Session = Depends(get_db)):
    return CrossmatchResultService.check_issue_eligibility(db, order_id)


@router.post("/results/{result_id}/hold")
def hold_result(
    result_id: int,
    reason: str,
    held_by: str,
    db: Session = Depends(get_db),
):
    result = CrossmatchResultService.hold_result(db, result_id, reason, held_by)
    if not result:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="配血结果不存在",
        )
    return {"message": "已占位", "result_id": result_id, "reason": reason}


@router.post("/results/{result_id}/release-hold")
def release_hold(
    result_id: int,
    released_by: str,
    db: Session = Depends(get_db),
):
    result = CrossmatchResultService.release_hold(db, result_id, released_by)
    if not result:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="配血结果不存在",
        )
    return {"message": "已解除占位", "result_id": result_id}


@router.post("/results/process-expired")
def process_expired_results(db: Session = Depends(get_db)):
    count = CrossmatchResultService.process_expired_results(db)
    return {"message": f"处理了{count}个过期配血结果", "count": count}

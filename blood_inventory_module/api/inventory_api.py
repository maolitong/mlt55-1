from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from common.models import get_db

from blood_inventory_module.schemas import (
    BloodUnitCreate,
    BloodUnitUpdate,
    BloodUnitResponse,
    BloodUnitWithLogsResponse,
    TemperatureLogCreate,
    TemperatureLogResponse,
    InventoryCheckpointCreate,
    InventoryCheckpointResponse,
    FIFOAllocationRequest,
    FIFOAllocationResult,
    InventorySummary,
    TemperatureAlert,
    ExpiryAlert,
    DiscardRequest,
)
from blood_inventory_module.services import (
    BloodUnitService,
    TemperatureService,
    FIFOAllocationService,
    InventorySummaryService,
)

router = APIRouter(prefix="/inventory", tags=["库存管理"])


@router.post("/units", response_model=BloodUnitResponse, status_code=status.HTTP_201_CREATED)
def create_blood_unit(unit_in: BloodUnitCreate, db: Session = Depends(get_db)):
    unit = BloodUnitService.create_blood_unit(db, unit_in)
    if not unit:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="无法创建血液单元，采血记录不存在或未通过质检",
        )
    return unit


@router.get("/units", response_model=List[BloodUnitResponse])
def get_blood_units(
    skip: int = 0,
    limit: int = 100,
    component_type: Optional[str] = None,
    abo_type: Optional[str] = None,
    rh_type: Optional[str] = None,
    status: Optional[str] = None,
    is_rare_blood: Optional[bool] = None,
    storage_location: Optional[str] = None,
    db: Session = Depends(get_db),
):
    return BloodUnitService.get_blood_units(
        db, skip=skip, limit=limit, component_type=component_type,
        abo_type=abo_type, rh_type=rh_type, status=status,
        is_rare_blood=is_rare_blood, storage_location=storage_location,
    )


@router.get("/units/{unit_id}", response_model=BloodUnitWithLogsResponse)
def get_blood_unit(unit_id: int, db: Session = Depends(get_db)):
    unit = BloodUnitService.get_blood_unit(db, unit_id)
    if not unit:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="血液单元不存在",
        )
    return unit


@router.get("/units/number/{unit_number}", response_model=BloodUnitResponse)
def get_blood_unit_by_number(unit_number: str, db: Session = Depends(get_db)):
    unit = BloodUnitService.get_blood_unit_by_number(db, unit_number)
    if not unit:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="血液单元不存在",
        )
    return unit


@router.put("/units/{unit_id}", response_model=BloodUnitResponse)
def update_blood_unit(unit_id: int, unit_in: BloodUnitUpdate, db: Session = Depends(get_db)):
    unit = BloodUnitService.update_blood_unit(db, unit_id, unit_in)
    if not unit:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="血液单元不存在",
        )
    return unit


@router.post("/units/{unit_id}/discard")
def discard_blood_unit(
    unit_id: int,
    request: DiscardRequest,
    db: Session = Depends(get_db),
):
    unit = BloodUnitService.discard_blood_unit(
        db, unit_id, request.reason, request.discarded_by, request.notes
    )
    if not unit:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="血液单元不存在",
        )
    return {"message": "已报废", "unit_number": unit.unit_number, "reason": request.reason}


@router.post("/units/process-expired")
def process_expired_units(db: Session = Depends(get_db)):
    count = BloodUnitService.process_expired_units(db)
    return {"message": f"处理了{count}个过期血液单元", "count": count}


@router.post("/temperature-logs", response_model=TemperatureLogResponse, status_code=status.HTTP_201_CREATED)
def log_temperature(log_in: TemperatureLogCreate, db: Session = Depends(get_db)):
    log = TemperatureService.log_temperature(db, log_in)
    if not log:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="血液单元不存在",
        )
    return log


@router.get("/units/{unit_id}/temperature-logs", response_model=List[TemperatureLogResponse])
def get_temperature_logs(unit_id: int, limit: int = 100, db: Session = Depends(get_db)):
    return TemperatureService.get_temperature_logs(db, unit_id, limit)


@router.get("/temperature-alerts", response_model=List[TemperatureAlert])
def get_temperature_alerts(
    alert_level: Optional[str] = None,
    db: Session = Depends(get_db),
):
    return TemperatureService.get_temperature_alerts(db, alert_level)


@router.post("/allocate-fifo", response_model=FIFOAllocationResult)
def allocate_fifo(request: FIFOAllocationRequest, db: Session = Depends(get_db)):
    return FIFOAllocationService.allocate_fifo(db, request)


@router.post("/allocate-preempt", response_model=FIFOAllocationResult)
def allocate_preempt(
    request: FIFOAllocationRequest,
    low_priority_order_ids: List[int],
    db: Session = Depends(get_db),
):
    return FIFOAllocationService.preempt_allocation(db, request, low_priority_order_ids)


@router.post("/release-allocation")
def release_allocation(unit_ids: List[int], db: Session = Depends(get_db)):
    count = FIFOAllocationService.release_allocation(db, unit_ids)
    return {"message": f"释放了{count}个血液单元的分配", "count": count}


@router.get("/summary", response_model=List[InventorySummary])
def get_inventory_summary(
    component_type: Optional[str] = None,
    abo_type: Optional[str] = None,
    rh_type: Optional[str] = None,
    db: Session = Depends(get_db),
):
    return InventorySummaryService.get_inventory_summary(
        db, component_type=component_type, abo_type=abo_type, rh_type=rh_type
    )


@router.get("/expiry-alerts", response_model=List[ExpiryAlert])
def get_expiry_alerts(
    days_threshold: Optional[int] = None,
    db: Session = Depends(get_db),
):
    return InventorySummaryService.get_expiry_alerts(db, days_threshold)


@router.post("/checkpoints", response_model=InventoryCheckpointResponse, status_code=status.HTTP_201_CREATED)
def create_checkpoint(checkpoint_in: InventoryCheckpointCreate, db: Session = Depends(get_db)):
    return InventorySummaryService.create_checkpoint(db, checkpoint_in)


@router.get("/checkpoints", response_model=List[InventoryCheckpointResponse])
def get_checkpoints(
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    component_type: Optional[str] = None,
    db: Session = Depends(get_db),
):
    from datetime import datetime
    start = datetime.fromisoformat(start_date) if start_date else None
    end = datetime.fromisoformat(end_date) if end_date else None
    return InventorySummaryService.get_checkpoints(
        db, start_date=start, end_date=end, component_type=component_type
    )

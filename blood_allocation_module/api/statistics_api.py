from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from datetime import datetime, timedelta

from common.models import get_db
from blood_allocation_module.services import (
    StatisticsService,
    AdverseEventService,
)

router = APIRouter(prefix="/statistics", tags=["统计分析"])


@router.get("/summary")
def get_real_time_summary(db: Session = Depends(get_db)):
    return StatisticsService.get_real_time_summary(db)


@router.post("/inventory-turnover/calculate")
def calculate_inventory_turnover(
    period_type: str = Query(..., description="统计周期: DAILY, WEEKLY, MONTHLY"),
    start_date: datetime = Query(..., description="开始日期"),
    end_date: datetime = Query(..., description="结束日期"),
    component_type: Optional[str] = Query(None, description="成分类型"),
    db: Session = Depends(get_db),
):
    if period_type not in ["DAILY", "WEEKLY", "MONTHLY", "QUARTERLY", "YEARLY"]:
        raise HTTPException(status_code=400, detail="无效的统计周期类型")
    return StatisticsService.calculate_inventory_turnover(db, period_type, start_date, end_date, component_type)


@router.get("/inventory-turnover")
def get_inventory_turnover(
    period_type: Optional[str] = Query(None),
    component_type: Optional[str] = Query(None),
    limit: int = Query(100, ge=1, le=500),
    db: Session = Depends(get_db),
):
    return StatisticsService.get_inventory_turnover(db, period_type, component_type, limit)


@router.post("/expiry-discard/calculate")
def calculate_expiry_discard(
    period_type: str = Query(..., description="统计周期: DAILY, WEEKLY, MONTHLY"),
    start_date: datetime = Query(..., description="开始日期"),
    end_date: datetime = Query(..., description="结束日期"),
    db: Session = Depends(get_db),
):
    if period_type not in ["DAILY", "WEEKLY", "MONTHLY", "QUARTERLY", "YEARLY"]:
        raise HTTPException(status_code=400, detail="无效的统计周期类型")
    return StatisticsService.calculate_expiry_discard(db, period_type, start_date, end_date)


@router.get("/expiry-discard")
def get_expiry_discard(
    period_type: Optional[str] = Query(None),
    limit: int = Query(100, ge=1, le=500),
    db: Session = Depends(get_db),
):
    return StatisticsService.get_expiry_discard(db, period_type, limit)


@router.post("/usage-ranking/calculate")
def calculate_usage_ranking(
    period_type: str = Query(..., description="统计周期: DAILY, WEEKLY, MONTHLY"),
    start_date: datetime = Query(..., description="开始日期"),
    end_date: datetime = Query(..., description="结束日期"),
    group_by: str = Query("department", description="分组维度: department, doctor, diagnosis"),
    db: Session = Depends(get_db),
):
    if period_type not in ["DAILY", "WEEKLY", "MONTHLY", "QUARTERLY", "YEARLY"]:
        raise HTTPException(status_code=400, detail="无效的统计周期类型")
    if group_by not in ["department", "doctor", "diagnosis"]:
        raise HTTPException(status_code=400, detail="无效的分组维度")
    return StatisticsService.calculate_usage_ranking(db, period_type, start_date, end_date, group_by)


@router.get("/usage-ranking")
def get_usage_ranking(
    period_type: Optional[str] = Query(None),
    department: Optional[str] = Query(None),
    limit: int = Query(100, ge=1, le=500),
    db: Session = Depends(get_db),
):
    return StatisticsService.get_usage_ranking(db, period_type, department, limit)


@router.post("/blood-type-distribution/calculate")
def calculate_blood_type_distribution(
    period_type: str = Query(..., description="统计周期: MONTHLY, QUARTERLY, YEARLY"),
    start_date: datetime = Query(..., description="开始日期"),
    end_date: datetime = Query(..., description="结束日期"),
    db: Session = Depends(get_db),
):
    if period_type not in ["MONTHLY", "QUARTERLY", "YEARLY"]:
        raise HTTPException(status_code=400, detail="无效的统计周期类型")
    return StatisticsService.calculate_blood_type_distribution(db, period_type, start_date, end_date)


@router.get("/adverse-events")
def get_adverse_event_statistics(db: Session = Depends(get_db)):
    return AdverseEventService.get_statistics(db)

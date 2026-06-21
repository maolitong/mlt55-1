from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from pydantic import BaseModel
from datetime import datetime

from common.models import get_db
from blood_allocation_module.models.adverse_event import (
    AdverseEventReport,
    AdverseEventType,
    SeverityLevel,
    ReportStatus,
    Causality,
)
from blood_allocation_module.services import AdverseEventService

router = APIRouter(prefix="/adverse-events", tags=["不良反应上报"])


class AdverseEventReportCreate(BaseModel):
    report_number: str
    patient_id: int
    order_id: Optional[int] = None
    dispatch_id: Optional[int] = None
    blood_unit_id: Optional[int] = None
    event_type: str
    severity: str
    is_serious: bool = False
    is_immediate: bool = True
    onset_datetime: datetime
    transfusion_started_datetime: Optional[datetime] = None
    symptoms: str
    signs: Optional[str] = None
    clinical_course: Optional[str] = None
    treatment_given: Optional[str] = None
    patient_outcome: Optional[str] = None
    reported_by: str
    reporting_department: Optional[str] = None
    reporter_phone: Optional[str] = None
    notes: Optional[str] = None


class InvestigationUpdate(BaseModel):
    investigated_by: str


class ConfirmReport(BaseModel):
    causality: str


class ResolveReport(BaseModel):
    corrective_actions: str
    preventive_actions: str


@router.post("", response_model_exclude_none=True)
def create_report(report_in: AdverseEventReportCreate, db: Session = Depends(get_db)):
    report = AdverseEventService.create_report(db, report_in.model_dump())
    return report


@router.get("")
def get_reports(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    status: Optional[str] = Query(None),
    event_type: Optional[str] = Query(None),
    severity: Optional[str] = Query(None),
    patient_id: Optional[int] = Query(None),
    db: Session = Depends(get_db),
):
    return AdverseEventService.get_reports(db, skip, limit, status, event_type, severity, patient_id)


@router.get("/{report_id}")
def get_report(report_id: int, db: Session = Depends(get_db)):
    report = AdverseEventService.get_report(db, report_id)
    if not report:
        raise HTTPException(status_code=404, detail="不良反应报告不存在")
    return report


@router.post("/{report_id}/submit")
def submit_report(report_id: int, db: Session = Depends(get_db)):
    report = AdverseEventService.submit_report(db, report_id)
    if not report:
        raise HTTPException(status_code=400, detail="提交失败，只有草稿可以提交")
    return report


@router.post("/{report_id}/investigate")
def start_investigation(report_id: int, req: InvestigationUpdate, db: Session = Depends(get_db)):
    report = AdverseEventService.start_investigation(db, report_id, req.investigated_by)
    if not report:
        raise HTTPException(status_code=400, detail="启动调查失败，只有已提交的报告可以调查")
    return report


@router.post("/{report_id}/confirm")
def confirm_report(report_id: int, req: ConfirmReport, db: Session = Depends(get_db)):
    report = AdverseEventService.confirm_report(db, report_id, req.causality)
    if not report:
        raise HTTPException(status_code=400, detail="确认失败，只有调查中的报告可以确认")
    return report


@router.post("/{report_id}/resolve")
def resolve_report(report_id: int, req: ResolveReport, db: Session = Depends(get_db)):
    report = AdverseEventService.resolve_report(db, report_id, req.corrective_actions, req.preventive_actions)
    if not report:
        raise HTTPException(status_code=400, detail="解决失败，只有已确认的报告可以解决")
    return report


@router.post("/{report_id}/close")
def close_report(report_id: int, db: Session = Depends(get_db)):
    report = AdverseEventService.close_report(db, report_id)
    if not report:
        raise HTTPException(status_code=400, detail="关闭失败，只有已解决的报告可以关闭")
    return report


@router.get("/enums/event-types")
def get_event_types():
    return [{"code": e.value, "name": e.name} for e in AdverseEventType]


@router.get("/enums/severity-levels")
def get_severity_levels():
    return [{"code": e.value, "name": e.name} for e in SeverityLevel]


@router.get("/enums/causality")
def get_causality_types():
    return [{"code": e.value, "name": e.name} for e in Causality]


@router.get("/enums/report-status")
def get_report_statuses():
    return [{"code": e.value, "name": e.name} for e in ReportStatus]

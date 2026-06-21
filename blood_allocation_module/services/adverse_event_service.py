from typing import List, Optional, Dict
from datetime import datetime
from sqlalchemy.orm import Session
from sqlalchemy import and_, func

from blood_allocation_module.models.adverse_event import (
    AdverseEventReport,
    ReportStatus,
)


class AdverseEventService:
    @staticmethod
    def create_report(db: Session, report_data: dict) -> AdverseEventReport:
        report = AdverseEventReport(**report_data)
        db.add(report)
        db.commit()
        db.refresh(report)
        return report

    @staticmethod
    def get_report(db: Session, report_id: int) -> Optional[AdverseEventReport]:
        return db.query(AdverseEventReport).filter(AdverseEventReport.id == report_id).first()

    @staticmethod
    def get_reports(
        db: Session,
        skip: int = 0,
        limit: int = 100,
        status: Optional[str] = None,
        event_type: Optional[str] = None,
        severity: Optional[str] = None,
        patient_id: Optional[int] = None,
    ) -> List[AdverseEventReport]:
        query = db.query(AdverseEventReport)
        if status:
            query = query.filter(AdverseEventReport.status == status)
        if event_type:
            query = query.filter(AdverseEventReport.event_type == event_type)
        if severity:
            query = query.filter(AdverseEventReport.severity == severity)
        if patient_id:
            query = query.filter(AdverseEventReport.patient_id == patient_id)
        return query.order_by(AdverseEventReport.reported_datetime.desc()).offset(skip).limit(limit).all()

    @staticmethod
    def submit_report(db: Session, report_id: int) -> Optional[AdverseEventReport]:
        report = AdverseEventService.get_report(db, report_id)
        if not report or report.status != ReportStatus.DRAFT.value:
            return None
        report.submit()
        db.commit()
        db.refresh(report)
        return report

    @staticmethod
    def start_investigation(
        db: Session,
        report_id: int,
        investigated_by: str,
    ) -> Optional[AdverseEventReport]:
        report = AdverseEventService.get_report(db, report_id)
        if not report or report.status != ReportStatus.SUBMITTED.value:
            return None
        report.start_investigation(investigated_by)
        db.commit()
        db.refresh(report)
        return report

    @staticmethod
    def confirm_report(
        db: Session,
        report_id: int,
        causality: str,
    ) -> Optional[AdverseEventReport]:
        report = AdverseEventService.get_report(db, report_id)
        if not report or report.status != ReportStatus.UNDER_INVESTIGATION.value:
            return None
        report.confirm(causality)
        db.commit()
        db.refresh(report)
        return report

    @staticmethod
    def resolve_report(
        db: Session,
        report_id: int,
        corrective_actions: str,
        preventive_actions: str,
    ) -> Optional[AdverseEventReport]:
        report = AdverseEventService.get_report(db, report_id)
        if not report or report.status != ReportStatus.CONFIRMED.value:
            return None
        report.resolve(corrective_actions, preventive_actions)
        db.commit()
        db.refresh(report)
        return report

    @staticmethod
    def close_report(db: Session, report_id: int) -> Optional[AdverseEventReport]:
        report = AdverseEventService.get_report(db, report_id)
        if not report or report.status != ReportStatus.RESOLVED.value:
            return None
        report.close()
        db.commit()
        db.refresh(report)
        return report

    @staticmethod
    def get_statistics(db: Session) -> Dict:
        total = db.query(func.count(AdverseEventReport.id)).scalar() or 0

        by_status = db.query(
            AdverseEventReport.status,
            func.count(AdverseEventReport.id).label("count")
        ).group_by(AdverseEventReport.status).all()

        by_type = db.query(
            AdverseEventReport.event_type,
            func.count(AdverseEventReport.id).label("count")
        ).group_by(AdverseEventReport.event_type).all()

        by_severity = db.query(
            AdverseEventReport.severity,
            func.count(AdverseEventReport.id).label("count")
        ).group_by(AdverseEventReport.severity).all()

        serious = db.query(func.count(AdverseEventReport.id)).filter(
            AdverseEventReport.is_serious == True
        ).scalar() or 0

        this_month = datetime.utcnow().replace(day=1, hour=0, minute=0, second=0)
        this_month_count = db.query(func.count(AdverseEventReport.id)).filter(
            AdverseEventReport.reported_datetime >= this_month
        ).scalar() or 0

        return {
            "total_reports": total,
            "serious_reports": serious,
            "this_month_reports": this_month_count,
            "by_status": {row[0]: row[1] for row in by_status},
            "by_event_type": {row[0]: row[1] for row in by_type},
            "by_severity": {row[0]: row[1] for row in by_severity},
        }

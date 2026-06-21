from enum import Enum
from datetime import datetime
from sqlalchemy import Column, Integer, String, Boolean, DateTime, ForeignKey, Float, Text
from sqlalchemy.orm import relationship
from common.models import BaseModel


class AdverseEventType(str, Enum):
    FEBT = "FEBT"
    ALLERGIC = "ALLERGIC"
    HEMOLYTIC_IMMEDIATE = "HEMOLYTIC_IMMEDIATE"
    HEMOLYTIC_DELAYED = "HEMOLYTIC_DELAYED"
    TACO = "TACO"
    TRALI = "TRALI"
    SEPTIC = "SEPTIC"
    HYPOTENSIVE = "HYPOTENSIVE"
    TRANSFUSION_ASSOCIATED_DYSPNEA = "TRANSFUSION_ASSOCIATED_DYSPNEA"
    POST_TRANSFUSION_PURPURA = "POST_TRANSFUSION_PURPURA"
    IRON_OVERLOAD = "IRON_OVERLOAD"
    OTHER = "OTHER"


class SeverityLevel(str, Enum):
    MILD = "MILD"
    MODERATE = "MODERATE"
    SEVERE = "SEVERE"
    LIFE_THREATENING = "LIFE_THREATENING"
    FATAL = "FATAL"


class ReportStatus(str, Enum):
    DRAFT = "DRAFT"
    SUBMITTED = "SUBMITTED"
    UNDER_INVESTIGATION = "UNDER_INVESTIGATION"
    CONFIRMED = "CONFIRMED"
    RESOLVED = "RESOLVED"
    CLOSED = "CLOSED"


class Causality(str, Enum):
    DEFINITE = "DEFINITE"
    PROBABLE = "PROBABLE"
    POSSIBLE = "POSSIBLE"
    UNLIKELY = "UNLIKELY"
    UNRELATED = "UNRELATED"
    UNDETERMINED = "UNDETERMINED"


class AdverseEventReport(BaseModel):
    __tablename__ = "adverse_event_reports"

    report_number = Column(String(50), unique=True, index=True, nullable=False)
    patient_id = Column(Integer, ForeignKey("patients.id"), nullable=False, index=True)
    order_id = Column(Integer, ForeignKey("blood_orders.id"), nullable=True, index=True)
    dispatch_id = Column(Integer, ForeignKey("blood_dispatches.id"), nullable=True, index=True)
    blood_unit_id = Column(Integer, ForeignKey("blood_units.id"), nullable=True, index=True)

    event_type = Column(String(50), nullable=False, index=True)
    severity = Column(String(30), nullable=False, index=True)
    causality = Column(String(30), nullable=True)
    is_serious = Column(Boolean, default=False, index=True)
    is_immediate = Column(Boolean, default=True)

    onset_datetime = Column(DateTime, nullable=False)
    transfusion_started_datetime = Column(DateTime, nullable=True)
    transfusion_stopped_datetime = Column(DateTime, nullable=True)
    volume_transfused_before_reaction_ml = Column(Float, nullable=True)
    total_volume_transfused_ml = Column(Float, nullable=True)

    symptoms = Column(String(1000), nullable=False)
    signs = Column(String(1000), nullable=True)
    clinical_course = Column(String(2000), nullable=True)
    treatment_given = Column(String(1000), nullable=True)
    patient_outcome = Column(String(500), nullable=True)

    pre_transfusion_vitals = Column(String(500), nullable=True)
    post_transfusion_vitals = Column(String(500), nullable=True)
    lab_findings = Column(String(2000), nullable=True)
    direct_antiglobulin_test = Column(String(20), nullable=True)
    dat_result = Column(String(200), nullable=True)

    reported_by = Column(String(50), nullable=False)
    reported_datetime = Column(DateTime, default=datetime.utcnow, nullable=False)
    reporting_department = Column(String(100), nullable=True)
    reporter_phone = Column(String(20), nullable=True)

    investigated_by = Column(String(50), nullable=True)
    investigation_started = Column(DateTime, nullable=True)
    investigation_completed = Column(DateTime, nullable=True)
    investigation_findings = Column(String(2000), nullable=True)
    root_cause = Column(String(500), nullable=True)

    corrective_actions = Column(String(1000), nullable=True)
    preventive_actions = Column(String(1000), nullable=True)
    follow_up_required = Column(Boolean, default=False)
    follow_up_completed = Column(Boolean, default=False)
    follow_up_notes = Column(String(1000), nullable=True)

    status = Column(String(30), default="DRAFT", index=True)
    status_updated_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    notes = Column(String(2000), nullable=True)

    patient = relationship("Patient")
    order = relationship("BloodOrder")
    dispatch = relationship("BloodDispatch")
    blood_unit = relationship("BloodUnit")

    def submit(self):
        self.status = ReportStatus.SUBMITTED.value
        self.status_updated_at = datetime.utcnow()

    def start_investigation(self, investigated_by: str):
        self.status = ReportStatus.UNDER_INVESTIGATION.value
        self.investigated_by = investigated_by
        self.investigation_started = datetime.utcnow()
        self.status_updated_at = datetime.utcnow()

    def confirm(self, causality: str):
        self.status = ReportStatus.CONFIRMED.value
        self.causality = causality
        self.status_updated_at = datetime.utcnow()

    def resolve(self, corrective_actions: str, preventive_actions: str):
        self.status = ReportStatus.RESOLVED.value
        self.corrective_actions = corrective_actions
        self.preventive_actions = preventive_actions
        self.investigation_completed = datetime.utcnow()
        self.status_updated_at = datetime.utcnow()

    def close(self):
        self.status = ReportStatus.CLOSED.value
        self.follow_up_completed = True
        self.status_updated_at = datetime.utcnow()

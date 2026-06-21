from enum import Enum
from datetime import datetime, timedelta
from sqlalchemy import Column, Integer, String, Boolean, DateTime, ForeignKey, Float, Text
from sqlalchemy.orm import relationship
from common.models import BaseModel


class DispatchStatus(str, Enum):
    PENDING = "PENDING"
    SCANNING = "SCANNING"
    VERIFIED = "VERIFIED"
    ISSUED = "ISSUED"
    IN_TRANSIT = "IN_TRANSIT"
    DELIVERED = "DELIVERED"
    BEDSIDE_CHECKED = "BEDSIDE_CHECKED"
    TRANSFUSION_STARTED = "TRANSFUSION_STARTED"
    TRANSFUSION_COMPLETED = "TRANSFUSION_COMPLETED"
    PARTIAL_RETURN = "PARTIAL_RETURN"
    FULL_RETURN = "FULL_RETURN"
    CANCELLED = "CANCELLED"


class ReturnReason(str, Enum):
    UNUSED = "UNUSED"
    WRONG_PATIENT = "WRONG_PATIENT"
    WRONG_BLOOD_TYPE = "WRONG_BLOOD_TYPE"
    EXPIRED = "EXPIRED"
    TEMPERATURE_ABNORMAL = "TEMPERATURE_ABNORMAL"
    BAG_DAMAGED = "BAG_DAMAGED"
    PATIENT_REFUSED = "PATIENT_REFUSED"
    TRANSFUSION_REACTION = "TRANSFUSION_REACTION"
    OTHER = "OTHER"


class BedsideCheckStatus(str, Enum):
    PENDING = "PENDING"
    IN_PROGRESS = "IN_PROGRESS"
    VERIFIED = "VERIFIED"
    FAILED = "FAILED"
    TIMEOUT = "TIMEOUT"


class BloodDispatch(BaseModel):
    __tablename__ = "blood_dispatches"

    dispatch_number = Column(String(50), unique=True, index=True, nullable=False)
    order_id = Column(Integer, ForeignKey("blood_orders.id"), nullable=False, index=True)
    blood_unit_id = Column(Integer, ForeignKey("blood_units.id"), nullable=False, index=True)
    crossmatch_result_id = Column(Integer, ForeignKey("crossmatch_results.id"), nullable=False)
    status = Column(String(30), default="PENDING", index=True)
    issued_quantity_ml = Column(Float, nullable=False)
    scanned_by = Column(String(50), nullable=True)
    scanned_at = Column(DateTime, nullable=True)
    verified_by = Column(String(50), nullable=True)
    verified_at = Column(DateTime, nullable=True)
    issued_by = Column(String(50), nullable=True)
    issued_at = Column(DateTime, nullable=True)
    courier = Column(String(50), nullable=True)
    dispatched_at = Column(DateTime, nullable=True)
    delivered_to = Column(String(100), nullable=True)
    delivered_at = Column(DateTime, nullable=True)
    received_by = Column(String(50), nullable=True)
    bedside_checked_by = Column(String(50), nullable=True)
    bedside_checked_at = Column(DateTime, nullable=True)
    transfusion_started_by = Column(String(50), nullable=True)
    transfusion_started_at = Column(DateTime, nullable=True)
    transfusion_completed_by = Column(String(50), nullable=True)
    transfusion_completed_at = Column(DateTime, nullable=True)
    transfusion_duration_minutes = Column(Integer, nullable=True)
    volume_transfused_ml = Column(Float, nullable=True)
    notes = Column(String(500), nullable=True)

    order = relationship("BloodOrder", back_populates="dispatches")
    blood_unit = relationship("BloodUnit")
    crossmatch_result = relationship("CrossmatchResult")
    returns = relationship("BloodReturn", back_populates="dispatch")
    bedside_checks = relationship("BedsideCheck", back_populates="dispatch")

    @property
    def is_scanned(self) -> bool:
        return self.scanned_at is not None

    @property
    def is_issued(self) -> bool:
        return self.status in [
            DispatchStatus.ISSUED.value,
            DispatchStatus.IN_TRANSIT.value,
            DispatchStatus.DELIVERED.value,
            DispatchStatus.BEDSIDE_CHECKED.value,
            DispatchStatus.TRANSFUSION_STARTED.value,
            DispatchStatus.TRANSFUSION_COMPLETED.value,
        ]

    @property
    def can_issue(self) -> bool:
        return self.status == DispatchStatus.VERIFIED.value

    def scan(self, scanned_by: str):
        self.status = DispatchStatus.SCANNING.value
        self.scanned_by = scanned_by
        self.scanned_at = datetime.utcnow()

    def verify(self, verified_by: str):
        self.status = DispatchStatus.VERIFIED.value
        self.verified_by = verified_by
        self.verified_at = datetime.utcnow()

    def issue(self, issued_by: str):
        self.status = DispatchStatus.ISSUED.value
        self.issued_by = issued_by
        self.issued_at = datetime.utcnow()

    def deliver(self, delivered_to: str, received_by: str, courier: str = None):
        self.status = DispatchStatus.DELIVERED.value
        self.delivered_to = delivered_to
        self.received_by = received_by
        self.delivered_at = datetime.utcnow()
        if courier:
            self.courier = courier

    def start_transfusion(self, started_by: str):
        self.status = DispatchStatus.TRANSFUSION_STARTED.value
        self.transfusion_started_by = started_by
        self.transfusion_started_at = datetime.utcnow()

    def complete_transfusion(self, completed_by: str, volume_transfused_ml: float):
        self.status = DispatchStatus.TRANSFUSION_COMPLETED.value
        self.transfusion_completed_by = completed_by
        self.transfusion_completed_at = datetime.utcnow()
        self.volume_transfused_ml = volume_transfused_ml
        if self.transfusion_started_at:
            duration = (self.transfusion_completed_at - self.transfusion_started_at).total_seconds() / 60
            self.transfusion_duration_minutes = int(duration)


class BedsideCheck(BaseModel):
    __tablename__ = "bedside_checks"

    dispatch_id = Column(Integer, ForeignKey("blood_dispatches.id"), nullable=False, index=True)
    check_number = Column(String(50), unique=True, index=True, nullable=False)
    status = Column(String(20), default="PENDING", index=True)
    patient_id_verified = Column(Boolean, default=False)
    patient_name_verified = Column(Boolean, default=False)
    blood_unit_number_verified = Column(Boolean, default=False)
    abo_type_verified = Column(Boolean, default=False)
    rh_type_verified = Column(Boolean, default=False)
    component_type_verified = Column(Boolean, default=False)
    expiry_date_verified = Column(Boolean, default=False)
    crossmatch_result_verified = Column(Boolean, default=False)
    all_verified = Column(Boolean, default=False)
    checked_by = Column(String(50), nullable=True)
    second_checker = Column(String(50), nullable=True)
    started_at = Column(DateTime, nullable=True)
    completed_at = Column(DateTime, nullable=True)
    verification_method = Column(String(50), nullable=True)
    failure_reason = Column(String(500), nullable=True)
    is_hold = Column(Boolean, default=False)
    hold_reason = Column(String(500), nullable=True)
    hold_expires_at = Column(DateTime, nullable=True)
    notes = Column(String(500), nullable=True)

    dispatch = relationship("BloodDispatch", back_populates="bedside_checks")

    @property
    def is_timeout(self) -> bool:
        if self.started_at and not self.completed_at:
            elapsed = (datetime.utcnow() - self.started_at).total_seconds() / 60
            return elapsed > 30
        return False

    def start_check(self, checked_by: str, verification_method: str = "SCAN"):
        self.status = BedsideCheckStatus.IN_PROGRESS.value
        self.checked_by = checked_by
        self.verification_method = verification_method
        self.started_at = datetime.utcnow()

    def complete_check(self, second_checker: str = None):
        self.all_verified = all([
            self.patient_id_verified,
            self.patient_name_verified,
            self.blood_unit_number_verified,
            self.abo_type_verified,
            self.rh_type_verified,
            self.component_type_verified,
            self.expiry_date_verified,
            self.crossmatch_result_verified,
        ])
        if self.all_verified:
            self.status = BedsideCheckStatus.VERIFIED.value
        else:
            self.status = BedsideCheckStatus.FAILED.value
            self.failure_reason = "未完成全部核对项"
        self.second_checker = second_checker
        self.completed_at = datetime.utcnow()

    def hold_check(self, reason: str):
        self.is_hold = True
        self.hold_reason = reason
        self.hold_expires_at = datetime.utcnow() + timedelta(minutes=15)

    def release_hold(self):
        self.is_hold = False
        self.hold_reason = None
        self.hold_expires_at = None


class BloodReturn(BaseModel):
    __tablename__ = "blood_returns"

    return_number = Column(String(50), unique=True, index=True, nullable=False)
    dispatch_id = Column(Integer, ForeignKey("blood_dispatches.id"), nullable=False, index=True)
    blood_unit_id = Column(Integer, ForeignKey("blood_units.id"), nullable=False, index=True)
    return_reason = Column(String(50), nullable=False)
    return_reason_details = Column(String(500), nullable=True)
    returned_quantity_ml = Column(Float, nullable=False)
    condition_on_return = Column(String(200), nullable=False)
    temperature_on_return = Column(Float, nullable=True)
    returned_by = Column(String(50), nullable=False)
    returned_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    received_by = Column(String(50), nullable=False)
    received_at = Column(DateTime, nullable=True)
    is_eligible_for_restock = Column(Boolean, default=False)
    restock_decision = Column(String(50), nullable=True)
    restock_decision_by = Column(String(50), nullable=True)
    restock_decision_at = Column(DateTime, nullable=True)
    disposal_reason = Column(String(500), nullable=True)
    status = Column(String(20), default="PENDING", index=True)
    notes = Column(String(500), nullable=True)

    dispatch = relationship("BloodDispatch", back_populates="returns")
    blood_unit = relationship("BloodUnit")

    @property
    def can_restock(self) -> bool:
        if self.return_reason in [
            ReturnReason.WRONG_PATIENT.value,
            ReturnReason.WRONG_BLOOD_TYPE.value,
            ReturnReason.TEMPERATURE_ABNORMAL.value,
            ReturnReason.BAG_DAMAGED.value,
            ReturnReason.TRANSFUSION_REACTION.value,
        ]:
            return False

        if self.returned_quantity_ml < 50:
            return False

        if self.temperature_on_return is not None:
            temp_req = {
                "WHOLE_BLOOD": {"min": 2, "max": 10},
                "RED_CELLS": {"min": 2, "max": 10},
                "PLASMA": {"min": -25, "max": -15},
                "PLATELETS": {"min": 20, "max": 24},
            }
            component_type = self.dispatch.blood_unit.component_type
            req = temp_req.get(component_type, {"min": 2, "max": 10})
            if not (req["min"] <= self.temperature_on_return <= req["max"]):
                return False

        if self.returned_at - self.dispatch.issued_at > timedelta(hours=8):
            return False

        return True

    def decide_restock(self, decision: str, decided_by: str, disposal_reason: str = None):
        self.restock_decision = decision
        self.restock_decision_by = decided_by
        self.restock_decision_at = datetime.utcnow()
        self.is_eligible_for_restock = (decision == "RESTOCK")
        if not self.is_eligible_for_restock and disposal_reason:
            self.disposal_reason = disposal_reason
        self.status = "PROCESSED"


class DispatchAuditLog(BaseModel):
    __tablename__ = "dispatch_audit_logs"

    dispatch_id = Column(Integer, ForeignKey("blood_dispatches.id"), nullable=False)
    old_status = Column(String(30), nullable=True)
    new_status = Column(String(30), nullable=False)
    action = Column(String(100), nullable=False)
    performed_by = Column(String(50), nullable=False)
    performed_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    notes = Column(String(500), nullable=True)
    ip_address = Column(String(50), nullable=True)

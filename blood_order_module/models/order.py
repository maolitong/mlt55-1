from enum import Enum
from datetime import datetime
from sqlalchemy import Column, Integer, String, Boolean, DateTime, ForeignKey, Float, Date, Text
from sqlalchemy.orm import relationship
from common.models import BaseModel
from config.settings import settings


class Patient(BaseModel):
    __tablename__ = "patients"

    patient_id = Column(String(50), unique=True, index=True, nullable=False)
    name = Column(String(100), nullable=False)
    gender = Column(String(10), nullable=True)
    birth_date = Column(Date, nullable=True)
    id_card = Column(String(20), index=True, nullable=True)
    department = Column(String(100), nullable=False, index=True)
    ward = Column(String(100), nullable=True)
    bed_number = Column(String(20), nullable=True)
    diagnosis = Column(String(500), nullable=True)
    blood_type_info = relationship("BloodTypeInfo", back_populates="patient", uselist=False)
    blood_orders = relationship("BloodOrder", back_populates="patient")
    crossmatch_samples = relationship("CrossmatchSample", back_populates="patient")


class UrgencyLevel(str, Enum):
    EMERGENCY = "EMERGENCY"
    URGENT = "URGENT"
    SCHEDULED = "SCHEDULED"
    NORMAL = "NORMAL"


class OrderStatus(str, Enum):
    DRAFT = "DRAFT"
    PENDING = "PENDING"
    APPROVED = "APPROVED"
    ALLOCATED = "ALLOCATED"
    CROSSMATCHING = "CROSSMATCHING"
    CROSSMATCH_COMPLETED = "CROSSMATCH_COMPLETED"
    READY_TO_ISSUE = "READY_TO_ISSUE"
    ISSUED = "ISSUED"
    PARTIALLY_ISSUED = "PARTIALLY_ISSUED"
    COMPLETED = "COMPLETED"
    CANCELLED = "CANCELLED"
    REJECTED = "REJECTED"


class BloodOrder(BaseModel):
    __tablename__ = "blood_orders"

    order_number = Column(String(50), unique=True, index=True, nullable=False)
    patient_id = Column(Integer, ForeignKey("patients.id"), nullable=False, index=True)
    department = Column(String(100), nullable=False, index=True)
    ward = Column(String(100), nullable=True)
    requesting_doctor = Column(String(100), nullable=False)
    urgency_level = Column(String(20), nullable=False, index=True)
    priority_score = Column(Integer, default=4, index=True)
    scheduled_transfusion_date = Column(DateTime, nullable=True)
    clinical_indication = Column(String(500), nullable=False)
    component_type = Column(String(20), nullable=False)
    abo_type = Column(String(2), nullable=False)
    rh_type = Column(String(10), nullable=False)
    quantity_ml = Column(Float, nullable=False)
    issued_quantity_ml = Column(Float, default=0)
    status = Column(String(30), default="DRAFT", index=True)
    allow_substitution = Column(Boolean, default=False)
    special_requirements = Column(String(500), nullable=True)
    previous_transfusion_history = Column(Text, nullable=True)
    pregnancy_history = Column(String(500), nullable=True)
    is_irregular_antibody_positive = Column(Boolean, default=False)
    antibody_details = Column(String(500), nullable=True)
    approved_by = Column(String(50), nullable=True)
    approved_at = Column(DateTime, nullable=True)
    rejection_reason = Column(String(500), nullable=True)
    rejection_by = Column(String(50), nullable=True)
    rejection_at = Column(DateTime, nullable=True)
    cancellation_reason = Column(String(500), nullable=True)
    cancelled_by = Column(String(50), nullable=True)
    cancelled_at = Column(DateTime, nullable=True)
    pre_allocated = Column(Boolean, default=False)
    pre_allocation_expires_at = Column(DateTime, nullable=True)
    notes = Column(String(500), nullable=True)

    patient = relationship("Patient", back_populates="blood_orders")
    reserved_units = relationship("BloodUnit", back_populates="reservation", foreign_keys="BloodUnit.reserved_by_order_id")
    crossmatch_results = relationship("CrossmatchResult", back_populates="order")
    dispatches = relationship("BloodDispatch", back_populates="order")

    @property
    def remaining_quantity_ml(self) -> float:
        return self.quantity_ml - self.issued_quantity_ml

    @property
    def is_preemptable(self) -> bool:
        return self.priority_score > 1 and self.status in [
            OrderStatus.PENDING.value,
            OrderStatus.APPROVED.value,
            OrderStatus.ALLOCATED.value,
        ]

    @property
    def can_preempt_other(self) -> bool:
        return self.priority_score == 1 and self.status in [
            OrderStatus.PENDING.value,
            OrderStatus.APPROVED.value,
        ]

    def calculate_priority_score(self) -> int:
        urgency_map = settings.URGENCY_PRIORITY
        base_score = urgency_map.get(self.urgency_level, 4)
        if self.urgency_level == UrgencyLevel.EMERGENCY.value:
            return 1
        if self.urgency_level == UrgencyLevel.URGENT.value:
            return 2
        if self.is_irregular_antibody_positive:
            base_score = max(1, base_score - 1)
        return base_score

    def approve(self, approved_by: str):
        self.status = OrderStatus.APPROVED.value
        self.approved_by = approved_by
        self.approved_at = datetime.utcnow()
        self.priority_score = self.calculate_priority_score()

    def reject(self, reason: str, rejected_by: str):
        self.status = OrderStatus.REJECTED.value
        self.rejection_reason = reason
        self.rejection_by = rejected_by
        self.rejection_at = datetime.utcnow()

    def cancel(self, reason: str, cancelled_by: str):
        self.status = OrderStatus.CANCELLED.value
        self.cancellation_reason = reason
        self.cancelled_by = cancelled_by
        self.cancelled_at = datetime.utcnow()


class OrderAuditLog(BaseModel):
    __tablename__ = "order_audit_logs"

    order_id = Column(Integer, ForeignKey("blood_orders.id"), nullable=False)
    old_status = Column(String(30), nullable=True)
    new_status = Column(String(30), nullable=False)
    action = Column(String(100), nullable=False)
    performed_by = Column(String(50), nullable=False)
    notes = Column(String(500), nullable=True)
    ip_address = Column(String(50), nullable=True)

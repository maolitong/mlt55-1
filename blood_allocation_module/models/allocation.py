from enum import Enum
from datetime import datetime, timedelta
from sqlalchemy import Column, Integer, String, Boolean, DateTime, ForeignKey, Float, Text
from sqlalchemy.orm import relationship
from common.models import BaseModel


class RareBloodType(str, Enum):
    RH_NULL = "RH_NULL"
    RH_D_NEGATIVE_WITH_ANTIBODY = "RH_D_NEGATIVE_WITH_ANTIBODY"
    RH_CDE_COMPLEX = "RH_CDE_COMPLEX"
    DUFFY_NULL = "DUFFY_NULL"
    KELL_NULL = "KELL_NULL"
    KIDD_NULL = "KIDD_NULL"
    MNS_NULL = "MNS_NULL"
    P_ANTIGEN_NEGATIVE = "P_ANTIGEN_NEGATIVE"
    I_ANTIGEN_NEGATIVE = "I_ANTIGEN_NEGATIVE"
    BOMBAY = "BOMBAY"
    PARA_BOMBAY = "PARA_BOMBAY"
    OTHER = "OTHER"


class AllocationStatus(str, Enum):
    PENDING = "PENDING"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    IN_TRANSIT = "IN_TRANSIT"
    DELIVERED = "DELIVERED"
    CANCELLED = "CANCELLED"


class RareBloodDonor(BaseModel):
    __tablename__ = "rare_blood_donors"

    donor_name = Column(String(100), nullable=False)
    donor_gender = Column(String(10), nullable=True)
    donor_age = Column(Integer, nullable=True)
    donor_phone = Column(String(20), nullable=True)
    donor_id_card = Column(String(20), nullable=True)
    abo_type = Column(String(10), nullable=False)
    rh_type = Column(String(10), nullable=False)
    rare_blood_type = Column(String(50), nullable=False)
    antibody_screening_result = Column(String(20), nullable=True)
    specific_antibodies = Column(String(200), nullable=True)
    blood_typing_notes = Column(String(500), nullable=True)
    last_donation_date = Column(DateTime, nullable=True)
    total_donation_count = Column(Integer, default=0)
    total_donation_volume_ml = Column(Float, default=0)
    is_available = Column(Boolean, default=True)
    is_active = Column(Boolean, default=True)
    contact_preference = Column(String(50), nullable=True)
    health_status = Column(String(200), nullable=True)
    deferral_reason = Column(String(200), nullable=True)
    deferral_expiry_date = Column(DateTime, nullable=True)
    notes = Column(String(500), nullable=True)

    registrations = relationship("RareBloodRegistration", back_populates="donor")

    @property
    def is_deferred(self) -> bool:
        if self.deferral_expiry_date:
            return datetime.utcnow() < self.deferral_expiry_date
        return False

    def defer(self, reason: str, days: int = 180):
        self.deferral_reason = reason
        self.deferral_expiry_date = datetime.utcnow() + timedelta(days=days)
        self.is_available = False

    def record_donation(self, volume_ml: float):
        self.last_donation_date = datetime.utcnow()
        self.total_donation_count += 1
        self.total_donation_volume_ml += volume_ml
        self.defer("刚献血", 180)


class RareBloodRegistration(BaseModel):
    __tablename__ = "rare_blood_registrations"

    registration_number = Column(String(50), unique=True, index=True, nullable=False)
    donor_id = Column(Integer, ForeignKey("rare_blood_donors.id"), nullable=False, index=True)
    blood_unit_id = Column(Integer, ForeignKey("blood_units.id"), nullable=True, index=True)
    abo_type = Column(String(10), nullable=False)
    rh_type = Column(String(10), nullable=False)
    rare_blood_type = Column(String(50), nullable=False)
    antibody_screening_result = Column(String(20), nullable=True)
    specific_antibodies = Column(String(200), nullable=True)
    genotyping_result = Column(String(500), nullable=True)
    phenotyping_result = Column(String(500), nullable=True)
    registration_date = Column(DateTime, default=datetime.utcnow, nullable=False)
    registered_by = Column(String(50), nullable=False)
    verified_by = Column(String(50), nullable=True)
    verified_at = Column(DateTime, nullable=True)
    is_verified = Column(Boolean, default=False)
    is_active = Column(Boolean, default=True)
    notes = Column(String(500), nullable=True)

    donor = relationship("RareBloodDonor", back_populates="registrations")
    blood_unit = relationship("BloodUnit")

    def verify(self, verified_by: str):
        self.is_verified = True
        self.verified_by = verified_by
        self.verified_at = datetime.utcnow()


class BloodAllocationRequest(BaseModel):
    __tablename__ = "blood_allocation_requests"

    request_number = Column(String(50), unique=True, index=True, nullable=False)
    requesting_hospital = Column(String(200), nullable=False)
    requesting_department = Column(String(100), nullable=True)
    requesting_doctor = Column(String(50), nullable=True)
    contact_phone = Column(String(20), nullable=False)
    patient_name = Column(String(100), nullable=False)
    patient_gender = Column(String(10), nullable=True)
    patient_age = Column(Integer, nullable=True)
    patient_diagnosis = Column(String(200), nullable=True)
    abo_type = Column(String(10), nullable=False)
    rh_type = Column(String(10), nullable=False)
    rare_blood_type = Column(String(50), nullable=True)
    antibody_screening_result = Column(String(20), nullable=True)
    specific_antibodies = Column(String(200), nullable=True)
    component_type = Column(String(30), nullable=False)
    requested_quantity_ml = Column(Float, nullable=False)
    required_quantity_ml = Column(Float, nullable=False)
    urgency = Column(String(20), nullable=False)
    scheduled_use_date = Column(DateTime, nullable=False)
    clinical_indication = Column(String(500), nullable=True)
    reason_for_allocation = Column(String(500), nullable=False)
    transfusion_history = Column(String(500), nullable=True)
    pregnancy_history = Column(String(500), nullable=True)
    status = Column(String(20), default="PENDING", index=True)
    requested_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    approved_by = Column(String(50), nullable=True)
    approved_at = Column(DateTime, nullable=True)
    approval_notes = Column(String(500), nullable=True)
    priority_score = Column(Float, nullable=True)
    estimated_delivery_time = Column(DateTime, nullable=True)
    notes = Column(String(500), nullable=True)

    allocations = relationship("BloodAllocation", back_populates="request")

    def approve(self, approved_by: str, notes: str = None):
        self.status = AllocationStatus.APPROVED.value
        self.approved_by = approved_by
        self.approved_at = datetime.utcnow()
        self.approval_notes = notes

    def reject(self, approved_by: str, reason: str):
        self.status = AllocationStatus.REJECTED.value
        self.approved_by = approved_by
        self.approval_at = datetime.utcnow()
        self.approval_notes = reason

    def calculate_priority(self):
        urgency_weights = {
            "EMERGENCY": 100,
            "URGENT": 50,
            "SCHEDULED": 20,
            "NORMAL": 10,
        }
        score = urgency_weights.get(self.urgency, 10)
        if self.rare_blood_type:
            score += 30
        if self.requested_quantity_ml >= 2000:
            score += 20
        days_until_use = (self.scheduled_use_date - datetime.utcnow()).total_seconds() / 86400
        if days_until_use < 1:
            score += 40
        elif days_until_use < 3:
            score += 20
        self.priority_score = score


class BloodAllocation(BaseModel):
    __tablename__ = "blood_allocations"

    allocation_number = Column(String(50), unique=True, index=True, nullable=False)
    request_id = Column(Integer, ForeignKey("blood_allocation_requests.id"), nullable=False, index=True)
    from_hospital = Column(String(200), nullable=False)
    to_hospital = Column(String(200), nullable=False)
    blood_unit_id = Column(Integer, ForeignKey("blood_units.id"), nullable=False, index=True)
    allocated_quantity_ml = Column(Float, nullable=False)
    unit_number = Column(String(50), nullable=False)
    abo_type = Column(String(10), nullable=False)
    rh_type = Column(String(10), nullable=False)
    component_type = Column(String(30), nullable=False)
    expiry_date = Column(DateTime, nullable=False)
    status = Column(String(20), default="PENDING", index=True)
    transport_method = Column(String(50), nullable=True)
    courier = Column(String(50), nullable=True)
    tracking_number = Column(String(50), nullable=True)
    temperature_control = Column(String(100), nullable=True)
    dispatched_at = Column(DateTime, nullable=True)
    estimated_arrival = Column(DateTime, nullable=True)
    received_at = Column(DateTime, nullable=True)
    received_by = Column(String(50), nullable=True)
    temperature_on_arrival = Column(Float, nullable=True)
    is_accepted = Column(Boolean, default=True)
    rejection_reason = Column(String(500), nullable=True)
    notes = Column(String(500), nullable=True)

    request = relationship("BloodAllocationRequest", back_populates="allocations")
    blood_unit = relationship("BloodUnit")

    def dispatch(self, transport_method: str, courier: str, tracking_number: str = None):
        self.status = AllocationStatus.IN_TRANSIT.value
        self.transport_method = transport_method
        self.courier = courier
        self.tracking_number = tracking_number
        self.dispatched_at = datetime.utcnow()
        self.estimated_arrival = datetime.utcnow() + timedelta(hours=4)

    def deliver(self, received_by: str, temperature_on_arrival: float, is_accepted: bool = True, rejection_reason: str = None):
        self.status = AllocationStatus.DELIVERED.value
        self.received_at = datetime.utcnow()
        self.received_by = received_by
        self.temperature_on_arrival = temperature_on_arrival
        self.is_accepted = is_accepted
        if not is_accepted:
            self.rejection_reason = rejection_reason

from enum import Enum
from datetime import datetime, timedelta
from sqlalchemy import Column, Integer, String, Boolean, DateTime, ForeignKey, Float, Text
from sqlalchemy.orm import relationship
from common.models import BaseModel


class SampleStatus(str, Enum):
    PENDING = "PENDING"
    RECEIVED = "RECEIVED"
    ACCEPTED = "ACCEPTED"
    REJECTED = "REJECTED"
    TESTING = "TESTING"
    COMPLETED = "COMPLETED"
    EXPIRED = "EXPIRED"


class CrossmatchMethod(str, Enum):
    SALINE = "SALINE"
    ENZYME = "ENZYME"
    AHG = "AHG"
    POLYBRENE = "POLYBRENE"
    GEL = "GEL"
    MICROCOLUMN = "MICROCOLUMN"


class CrossmatchResultStatus(str, Enum):
    PENDING = "PENDING"
    COMPATIBLE = "COMPATIBLE"
    INCOMPATIBLE = "INCOMPATIBLE"
    INCONCLUSIVE = "INCONCLUSIVE"
    AUTO_CONTROL_POSITIVE = "AUTO_CONTROL_POSITIVE"


class AntibodySpecificity(str, Enum):
    ANTI_A = "ANTI_A"
    ANTI_B = "ANTI_B"
    ANTI_AB = "ANTI_AB"
    ANTI_D = "ANTI_D"
    ANTI_C = "ANTI_C"
    ANTI_c = "ANTI_c"
    ANTI_E = "ANTI_E"
    ANTI_e = "ANTI_e"
    ANTI_K = "ANTI_K"
    ANTI_k = "ANTI_k"
    ANTI_Fya = "ANTI_Fya"
    ANTI_Fyb = "ANTI_Fyb"
    ANTI_Jka = "ANTI_Jka"
    ANTI_Jkb = "ANTI_Jkb"
    ANTI_M = "ANTI_M"
    ANTI_N = "ANTI_N"
    ANTI_S = "ANTI_S"
    ANTI_s = "ANTI_s"
    ANTI_P1 = "ANTI_P1"
    ANTI_Lea = "ANTI_Lea"
    ANTI_Leb = "ANTI_Leb"
    COLD_AGGLUTININ = "COLD_AGGLUTININ"
    WARM_AUTOANTIBODY = "WARM_AUTOANTIBODY"
    UNIDENTIFIED = "UNIDENTIFIED"


class CrossmatchSample(BaseModel):
    __tablename__ = "crossmatch_samples"

    sample_number = Column(String(50), unique=True, index=True, nullable=False)
    patient_id = Column(Integer, ForeignKey("patients.id"), nullable=False, index=True)
    order_id = Column(Integer, ForeignKey("blood_orders.id"), nullable=True, index=True)
    sample_type = Column(String(20), default="SERUM")
    collection_date = Column(DateTime, nullable=False)
    received_date = Column(DateTime, nullable=True)
    expiration_date = Column(DateTime, nullable=False)
    collector = Column(String(50), nullable=False)
    receiver = Column(String(50), nullable=True)
    status = Column(String(20), default="PENDING", index=True)
    volume_ml = Column(Float, nullable=True)
    anticoagulant = Column(String(50), nullable=True)
    condition = Column(String(100), nullable=True)
    rejection_reason = Column(String(500), nullable=True)
    has_hemolysis = Column(Boolean, default=False)
    has_clotting = Column(Boolean, default=False)
    is_post_transfusion = Column(Boolean, default=False)
    transfusion_within_3_months = Column(Boolean, default=False)
    notes = Column(String(500), nullable=True)

    patient = relationship("Patient", back_populates="crossmatch_samples")
    order = relationship("BloodOrder", foreign_keys=[order_id])
    crossmatch_results = relationship("CrossmatchResult", back_populates="patient_sample")

    @property
    def is_expired(self) -> bool:
        return datetime.utcnow() > self.expiration_date

    @property
    def days_until_expiry(self) -> int:
        return (self.expiration_date - datetime.utcnow()).days

    @staticmethod
    def calculate_expiration(collection_date: datetime) -> datetime:
        return collection_date + timedelta(days=7)

    def accept(self, receiver: str):
        self.status = SampleStatus.ACCEPTED.value
        self.received_date = datetime.utcnow()
        self.receiver = receiver

    def reject(self, reason: str, receiver: str):
        self.status = SampleStatus.REJECTED.value
        self.rejection_reason = reason
        self.received_date = datetime.utcnow()
        self.receiver = receiver


class IrregularAntibodyRecord(BaseModel):
    __tablename__ = "irregular_antibody_records"

    patient_id = Column(Integer, ForeignKey("patients.id"), nullable=False, index=True)
    sample_id = Column(Integer, ForeignKey("crossmatch_samples.id"), nullable=True)
    antibody_specificity = Column(String(50), nullable=False)
    titer = Column(String(20), nullable=True)
    reaction_grade = Column(String(20), nullable=True)
    test_method = Column(String(50), nullable=True)
    test_date = Column(DateTime, default=datetime.utcnow)
    tested_by = Column(String(50), nullable=False)
    is_clinically_significant = Column(Boolean, default=True)
    notes = Column(String(500), nullable=True)
    is_active = Column(Boolean, default=True)

    patient = relationship("Patient")
    sample = relationship("CrossmatchSample")


class CrossmatchResult(BaseModel):
    __tablename__ = "crossmatch_results"

    result_number = Column(String(50), unique=True, index=True, nullable=False)
    order_id = Column(Integer, ForeignKey("blood_orders.id"), nullable=False, index=True)
    patient_sample_id = Column(Integer, ForeignKey("crossmatch_samples.id"), nullable=False)
    blood_unit_id = Column(Integer, ForeignKey("blood_units.id"), nullable=False, unique=True)
    method = Column(String(20), nullable=False)
    phase = Column(String(20), default="AHG")
    patient_cell_reaction = Column(String(20), nullable=True)
    donor_cell_reaction = Column(String(20), nullable=True)
    auto_control_reaction = Column(String(20), nullable=True)
    result_status = Column(String(30), default="PENDING", index=True)
    is_compatible = Column(Boolean, default=False)
    incompatibility_reason = Column(String(500), nullable=True)
    antibody_identified = Column(String(500), nullable=True)
    test_date = Column(DateTime, default=datetime.utcnow)
    tested_by = Column(String(50), nullable=False)
    reviewed_by = Column(String(50), nullable=True)
    reviewed_at = Column(DateTime, nullable=True)
    is_hold = Column(Boolean, default=False)
    hold_reason = Column(String(500), nullable=True)
    notes = Column(String(500), nullable=True)
    expires_at = Column(DateTime, nullable=False)

    order = relationship("BloodOrder", back_populates="crossmatch_results")
    patient_sample = relationship("CrossmatchSample", back_populates="crossmatch_results")
    blood_unit = relationship("BloodUnit")

    @property
    def is_expired(self) -> bool:
        return datetime.utcnow() > self.expires_at

    @staticmethod
    def calculate_expiration() -> datetime:
        return datetime.utcnow() + timedelta(hours=72)

    def complete(self, status: str, is_compatible: bool, reviewed_by: str):
        self.result_status = status
        self.is_compatible = is_compatible
        self.reviewed_by = reviewed_by
        self.reviewed_at = datetime.utcnow()

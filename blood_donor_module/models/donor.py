from enum import Enum
from datetime import datetime, timedelta
from sqlalchemy import Column, Integer, String, Boolean, DateTime, ForeignKey, Date, Float
from sqlalchemy.orm import relationship
from common.models import BaseModel
from config.settings import settings


class DonorStatus(str, Enum):
    ACTIVE = "ACTIVE"
    DEFERRED = "DEFERRED"
    REJECTED = "REJECTED"
    PERMANENTLY_DEFERRAL = "PERMANENTLY_DEFERRAL"


class CollectionStatus(str, Enum):
    PENDING = "PENDING"
    COLLECTED = "COLLECTED"
    IN_QUARANTINE = "IN_QUARANTINE"
    TESTING = "TESTING"
    QUALIFIED = "QUALIFIED"
    UNQUALIFIED = "UNQUALIFIED"
    ISOLATED = "ISOLATED"
    DISCARDED = "DISCARDED"


class TestResult(str, Enum):
    PENDING = "PENDING"
    PASS = "PASS"
    FAIL = "FAIL"
    INCONCLUSIVE = "INCONCLUSIVE"


class BloodDonor(BaseModel):
    __tablename__ = "blood_donors"

    donor_number = Column(String(50), unique=True, index=True, nullable=False)
    name = Column(String(100), nullable=False)
    gender = Column(String(10), nullable=True)
    birth_date = Column(Date, nullable=True)
    id_card = Column(String(20), unique=True, index=True, nullable=False)
    phone = Column(String(20), nullable=True)
    address = Column(String(200), nullable=True)
    status = Column(String(20), default="ACTIVE")
    deferral_reason = Column(String(500), nullable=True)
    deferral_end_date = Column(Date, nullable=True)
    total_donation_count = Column(Integer, default=0)
    last_donation_date = Column(Date, nullable=True)
    medical_history = Column(String(1000), nullable=True)

    blood_type_info = relationship("BloodTypeInfo", back_populates="donor", uselist=False)
    blood_collections = relationship("BloodCollection", back_populates="donor")
    test_records = relationship("DonorTestRecord", back_populates="donor")

    @property
    def is_eligible_for_donation(self) -> bool:
        if self.status != "ACTIVE":
            return False
        if self.deferral_end_date and self.deferral_end_date > datetime.utcnow().date():
            return False
        if self.last_donation_date:
            days_since_last = (datetime.utcnow().date() - self.last_donation_date).days
            if days_since_last < 180:
                return False
        return True


class BloodCollection(BaseModel):
    __tablename__ = "blood_collections"

    collection_number = Column(String(50), unique=True, index=True, nullable=False)
    batch_number = Column(String(50), index=True, nullable=False)
    donor_id = Column(Integer, ForeignKey("blood_donors.id"), nullable=False)
    collection_date = Column(DateTime, default=datetime.utcnow, nullable=False)
    collection_site = Column(String(100), nullable=False)
    collector = Column(String(50), nullable=False)
    volume_ml = Column(Float, nullable=False)
    collection_type = Column(String(20), default="WHOLE_BLOOD")
    status = Column(String(20), default="PENDING")
    quarantine_start_date = Column(DateTime, nullable=True)
    quarantine_end_date = Column(DateTime, nullable=True)
    isolation_reason = Column(String(500), nullable=True)
    notes = Column(String(500), nullable=True)

    donor = relationship("BloodDonor", back_populates="blood_collections")
    test_records = relationship("CollectionTestRecord", back_populates="collection")
    blood_unit = relationship("BloodUnit", back_populates="collection", uselist=False)

    @property
    def is_in_quarantine(self) -> bool:
        if self.status != "IN_QUARANTINE":
            return False
        if self.quarantine_end_date:
            return datetime.utcnow() < self.quarantine_end_date
        return True

    @property
    def can_release_from_quarantine(self) -> bool:
        if self.status != "IN_QUARANTINE":
            return False
        if self.quarantine_end_date and datetime.utcnow() >= self.quarantine_end_date:
            return True
        return False

    def start_quarantine(self):
        self.status = "IN_QUARANTINE"
        self.quarantine_start_date = datetime.utcnow()
        self.quarantine_end_date = datetime.utcnow() + timedelta(days=settings.QUARANTINE_DAYS)

    def isolate(self, reason: str):
        self.status = "ISOLATED"
        self.isolation_reason = reason


class DonorTestRecord(BaseModel):
    __tablename__ = "donor_test_records"

    test_name = Column(String(100), nullable=False)
    test_date = Column(DateTime, default=datetime.utcnow, nullable=False)
    result = Column(String(20), default="PENDING")
    result_value = Column(String(100), nullable=True)
    test_method = Column(String(100), nullable=True)
    tester = Column(String(50), nullable=False)
    notes = Column(String(500), nullable=True)
    donor_id = Column(Integer, ForeignKey("blood_donors.id"), nullable=False)

    donor = relationship("BloodDonor", back_populates="test_records")


class CollectionTestRecord(BaseModel):
    __tablename__ = "collection_test_records"

    test_name = Column(String(100), nullable=False)
    test_date = Column(DateTime, default=datetime.utcnow, nullable=False)
    result = Column(String(20), default="PENDING")
    result_value = Column(String(100), nullable=True)
    test_method = Column(String(100), nullable=True)
    tester = Column(String(50), nullable=False)
    is_mandatory = Column(Boolean, default=True)
    notes = Column(String(500), nullable=True)
    collection_id = Column(Integer, ForeignKey("blood_collections.id"), nullable=False)

    collection = relationship("BloodCollection", back_populates="test_records")

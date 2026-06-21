from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime, date


class BloodDonorBase(BaseModel):
    donor_number: str
    name: str
    gender: Optional[str] = None
    birth_date: Optional[date] = None
    id_card: str
    phone: Optional[str] = None
    address: Optional[str] = None
    medical_history: Optional[str] = None


class BloodDonorCreate(BloodDonorBase):
    pass


class BloodDonorUpdate(BaseModel):
    name: Optional[str] = None
    phone: Optional[str] = None
    address: Optional[str] = None
    status: Optional[str] = None
    deferral_reason: Optional[str] = None
    deferral_end_date: Optional[date] = None
    medical_history: Optional[str] = None


class BloodDonorResponse(BloodDonorBase):
    id: int
    status: str
    is_eligible_for_donation: bool
    total_donation_count: int
    last_donation_date: Optional[date] = None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class BloodCollectionBase(BaseModel):
    collection_number: str
    batch_number: str
    donor_id: int
    collection_site: str
    collector: str
    volume_ml: float
    collection_type: str = "WHOLE_BLOOD"
    notes: Optional[str] = None


class BloodCollectionCreate(BloodCollectionBase):
    pass


class BloodCollectionUpdate(BaseModel):
    status: Optional[str] = None
    notes: Optional[str] = None
    isolation_reason: Optional[str] = None


class BloodCollectionResponse(BloodCollectionBase):
    id: int
    status: str
    collection_date: datetime
    quarantine_start_date: Optional[datetime] = None
    quarantine_end_date: Optional[datetime] = None
    is_in_quarantine: bool
    can_release_from_quarantine: bool
    isolation_reason: Optional[str] = None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class DonorTestRecordBase(BaseModel):
    test_name: str
    test_method: Optional[str] = None
    tester: str
    notes: Optional[str] = None
    donor_id: int


class DonorTestRecordCreate(DonorTestRecordBase):
    pass


class DonorTestRecordUpdate(BaseModel):
    result: Optional[str] = None
    result_value: Optional[str] = None
    notes: Optional[str] = None


class DonorTestRecordResponse(DonorTestRecordBase):
    id: int
    test_date: datetime
    result: str
    result_value: Optional[str] = None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class CollectionTestRecordBase(BaseModel):
    test_name: str
    test_method: Optional[str] = None
    tester: str
    is_mandatory: bool = True
    notes: Optional[str] = None
    collection_id: int


class CollectionTestRecordCreate(CollectionTestRecordBase):
    pass


class CollectionTestRecordUpdate(BaseModel):
    result: Optional[str] = None
    result_value: Optional[str] = None
    notes: Optional[str] = None


class CollectionTestRecordResponse(CollectionTestRecordBase):
    id: int
    test_date: datetime
    result: str
    result_value: Optional[str] = None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class CollectionWithTestsResponse(BloodCollectionResponse):
    test_records: List[CollectionTestRecordResponse] = []

    class Config:
        from_attributes = True


class QuarantineReleaseRequest(BaseModel):
    released_by: str
    notes: Optional[str] = None


class IsolationRequest(BaseModel):
    reason: str
    isolated_by: str
    notes: Optional[str] = None

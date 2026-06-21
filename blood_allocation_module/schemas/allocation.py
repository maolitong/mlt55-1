from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime


class RareBloodDonorBase(BaseModel):
    donor_name: str
    donor_gender: Optional[str] = None
    donor_age: Optional[int] = None
    donor_phone: Optional[str] = None
    abo_type: str
    rh_type: str
    rare_blood_type: str
    antibody_screening_result: Optional[str] = None
    specific_antibodies: Optional[str] = None
    notes: Optional[str] = None


class RareBloodDonorCreate(RareBloodDonorBase):
    pass


class RareBloodDonorUpdate(BaseModel):
    donor_phone: Optional[str] = None
    is_available: Optional[bool] = None
    is_active: Optional[bool] = None
    health_status: Optional[str] = None
    notes: Optional[str] = None


class RareBloodDonorResponse(RareBloodDonorBase):
    id: int
    blood_typing_notes: Optional[str] = None
    last_donation_date: Optional[datetime] = None
    total_donation_count: int
    total_donation_volume_ml: float
    is_available: bool
    is_active: bool
    is_deferred: bool
    deferral_reason: Optional[str] = None
    deferral_expiry_date: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class RareBloodRegistrationBase(BaseModel):
    registration_number: str
    donor_id: int
    blood_unit_id: Optional[int] = None
    abo_type: str
    rh_type: str
    rare_blood_type: str
    antibody_screening_result: Optional[str] = None
    specific_antibodies: Optional[str] = None
    registered_by: str
    notes: Optional[str] = None


class RareBloodRegistrationCreate(RareBloodRegistrationBase):
    pass


class RareBloodRegistrationResponse(RareBloodRegistrationBase):
    id: int
    genotyping_result: Optional[str] = None
    phenotyping_result: Optional[str] = None
    registration_date: datetime
    verified_by: Optional[str] = None
    verified_at: Optional[datetime] = None
    is_verified: bool
    is_active: bool
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class BloodAllocationRequestBase(BaseModel):
    request_number: str
    requesting_hospital: str
    requesting_department: Optional[str] = None
    requesting_doctor: Optional[str] = None
    contact_phone: str
    patient_name: str
    patient_gender: Optional[str] = None
    patient_age: Optional[int] = None
    patient_diagnosis: Optional[str] = None
    abo_type: str
    rh_type: str
    rare_blood_type: Optional[str] = None
    antibody_screening_result: Optional[str] = None
    specific_antibodies: Optional[str] = None
    component_type: str
    requested_quantity_ml: float
    required_quantity_ml: float
    urgency: str
    scheduled_use_date: datetime
    clinical_indication: Optional[str] = None
    reason_for_allocation: str
    transfusion_history: Optional[str] = None
    pregnancy_history: Optional[str] = None
    notes: Optional[str] = None


class BloodAllocationRequestCreate(BloodAllocationRequestBase):
    pass


class BloodAllocationRequestUpdate(BaseModel):
    notes: Optional[str] = None


class BloodAllocationRequestResponse(BloodAllocationRequestBase):
    id: int
    status: str
    requested_at: datetime
    approved_by: Optional[str] = None
    approved_at: Optional[datetime] = None
    approval_notes: Optional[str] = None
    priority_score: Optional[float] = None
    estimated_delivery_time: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class BloodAllocationBase(BaseModel):
    allocation_number: str
    request_id: int
    from_hospital: str
    to_hospital: str
    blood_unit_id: int
    allocated_quantity_ml: float
    unit_number: str
    abo_type: str
    rh_type: str
    component_type: str
    expiry_date: datetime
    transport_method: Optional[str] = None
    courier: Optional[str] = None
    tracking_number: Optional[str] = None
    temperature_control: Optional[str] = None
    notes: Optional[str] = None


class BloodAllocationCreate(BloodAllocationBase):
    pass


class BloodAllocationResponse(BloodAllocationBase):
    id: int
    status: str
    dispatched_at: Optional[datetime] = None
    estimated_arrival: Optional[datetime] = None
    received_at: Optional[datetime] = None
    received_by: Optional[str] = None
    temperature_on_arrival: Optional[float] = None
    is_accepted: bool
    rejection_reason: Optional[str] = None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class DispatchAllocationRequest(BaseModel):
    transport_method: str
    courier: str
    tracking_number: Optional[str] = None


class DeliverAllocationRequest(BaseModel):
    received_by: str
    temperature_on_arrival: float
    is_accepted: bool = True
    rejection_reason: Optional[str] = None


class ApproveAllocationRequest(BaseModel):
    approved_by: str
    notes: Optional[str] = None


class RejectAllocationRequest(BaseModel):
    approved_by: str
    reason: str


class RareBloodTypeMatch(BaseModel):
    donor_id: int
    donor_name: str
    abo_type: str
    rh_type: str
    rare_blood_type: str
    is_available: bool
    is_deferred: bool
    match_score: int

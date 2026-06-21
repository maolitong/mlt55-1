from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime, date


class PatientBase(BaseModel):
    patient_id: str
    name: str
    gender: Optional[str] = None
    birth_date: Optional[date] = None
    id_card: Optional[str] = None
    department: str
    ward: Optional[str] = None
    bed_number: Optional[str] = None
    diagnosis: Optional[str] = None


class PatientCreate(PatientBase):
    pass


class PatientUpdate(BaseModel):
    name: Optional[str] = None
    department: Optional[str] = None
    ward: Optional[str] = None
    bed_number: Optional[str] = None
    diagnosis: Optional[str] = None


class PatientResponse(PatientBase):
    id: int
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class BloodOrderBase(BaseModel):
    order_number: str
    patient_id: int
    department: str
    ward: Optional[str] = None
    requesting_doctor: str
    urgency_level: str
    scheduled_transfusion_date: Optional[datetime] = None
    clinical_indication: str
    component_type: str
    abo_type: str
    rh_type: str
    quantity_ml: float
    allow_substitution: bool = False
    special_requirements: Optional[str] = None
    previous_transfusion_history: Optional[str] = None
    pregnancy_history: Optional[str] = None
    is_irregular_antibody_positive: bool = False
    antibody_details: Optional[str] = None
    notes: Optional[str] = None


class BloodOrderCreate(BloodOrderBase):
    pass


class BloodOrderUpdate(BaseModel):
    urgency_level: Optional[str] = None
    scheduled_transfusion_date: Optional[datetime] = None
    quantity_ml: Optional[float] = None
    allow_substitution: Optional[bool] = None
    special_requirements: Optional[str] = None
    is_irregular_antibody_positive: Optional[bool] = None
    antibody_details: Optional[str] = None
    notes: Optional[str] = None


class BloodOrderResponse(BloodOrderBase):
    id: int
    status: str
    priority_score: int
    issued_quantity_ml: float
    remaining_quantity_ml: float
    is_preemptable: bool
    can_preempt_other: bool
    approved_by: Optional[str] = None
    approved_at: Optional[datetime] = None
    rejection_reason: Optional[str] = None
    cancellation_reason: Optional[str] = None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class OrderApprovalRequest(BaseModel):
    approved_by: str
    notes: Optional[str] = None


class OrderRejectionRequest(BaseModel):
    reason: str
    rejected_by: str
    notes: Optional[str] = None


class OrderCancellationRequest(BaseModel):
    reason: str
    cancelled_by: str
    notes: Optional[str] = None


class PreemptionRequest(BaseModel):
    urgent_order_id: int
    target_order_ids: List[int]
    performed_by: str


class PreemptionResult(BaseModel):
    success: bool
    preempted_order_count: int
    released_unit_ids: List[int]
    message: Optional[str] = None


class OrderWithDetailsResponse(BloodOrderResponse):
    patient: Optional[PatientResponse] = None
    reserved_units: List = []
    crossmatch_results: List = []

    class Config:
        from_attributes = True

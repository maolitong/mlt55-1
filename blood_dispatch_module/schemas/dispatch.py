from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime


class BloodDispatchBase(BaseModel):
    dispatch_number: str
    order_id: int
    blood_unit_id: int
    crossmatch_result_id: int
    issued_quantity_ml: float
    notes: Optional[str] = None


class BloodDispatchCreate(BloodDispatchBase):
    pass


class BloodDispatchUpdate(BaseModel):
    notes: Optional[str] = None


class BloodDispatchResponse(BloodDispatchBase):
    id: int
    status: str
    is_scanned: bool
    is_issued: bool
    can_issue: bool
    scanned_by: Optional[str] = None
    scanned_at: Optional[datetime] = None
    verified_by: Optional[str] = None
    verified_at: Optional[datetime] = None
    issued_by: Optional[str] = None
    issued_at: Optional[datetime] = None
    courier: Optional[str] = None
    dispatched_at: Optional[datetime] = None
    delivered_to: Optional[str] = None
    delivered_at: Optional[datetime] = None
    received_by: Optional[str] = None
    bedside_checked_by: Optional[str] = None
    bedside_checked_at: Optional[datetime] = None
    transfusion_started_by: Optional[str] = None
    transfusion_started_at: Optional[datetime] = None
    transfusion_completed_by: Optional[str] = None
    transfusion_completed_at: Optional[datetime] = None
    transfusion_duration_minutes: Optional[int] = None
    volume_transfused_ml: Optional[float] = None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class ScanDispatchRequest(BaseModel):
    scanned_by: str
    unit_number: str


class VerifyDispatchRequest(BaseModel):
    verified_by: str


class IssueDispatchRequest(BaseModel):
    issued_by: str
    courier: Optional[str] = None


class DeliverDispatchRequest(BaseModel):
    delivered_to: str
    received_by: str
    courier: Optional[str] = None


class StartTransfusionRequest(BaseModel):
    started_by: str


class CompleteTransfusionRequest(BaseModel):
    completed_by: str
    volume_transfused_ml: float


class BedsideCheckBase(BaseModel):
    dispatch_id: int
    check_number: str
    verification_method: str = "SCAN"


class BedsideCheckCreate(BedsideCheckBase):
    pass


class BedsideCheckUpdate(BaseModel):
    patient_id_verified: Optional[bool] = None
    patient_name_verified: Optional[bool] = None
    blood_unit_number_verified: Optional[bool] = None
    abo_type_verified: Optional[bool] = None
    rh_type_verified: Optional[bool] = None
    component_type_verified: Optional[bool] = None
    expiry_date_verified: Optional[bool] = None
    crossmatch_result_verified: Optional[bool] = None
    notes: Optional[str] = None


class BedsideCheckResponse(BedsideCheckBase):
    id: int
    status: str
    patient_id_verified: bool
    patient_name_verified: bool
    blood_unit_number_verified: bool
    abo_type_verified: bool
    rh_type_verified: bool
    component_type_verified: bool
    expiry_date_verified: bool
    crossmatch_result_verified: bool
    all_verified: bool
    checked_by: Optional[str] = None
    second_checker: Optional[str] = None
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    failure_reason: Optional[str] = None
    is_hold: bool
    hold_reason: Optional[str] = None
    hold_expires_at: Optional[datetime] = None
    is_timeout: bool
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class StartBedsideCheckRequest(BaseModel):
    checked_by: str
    verification_method: str = "SCAN"


class CompleteBedsideCheckRequest(BaseModel):
    second_checker: Optional[str] = None


class HoldBedsideCheckRequest(BaseModel):
    reason: str


class BloodReturnBase(BaseModel):
    return_number: str
    dispatch_id: int
    blood_unit_id: int
    return_reason: str
    return_reason_details: Optional[str] = None
    returned_quantity_ml: float
    condition_on_return: str
    temperature_on_return: Optional[float] = None
    returned_by: str
    received_by: str
    notes: Optional[str] = None


class BloodReturnCreate(BloodReturnBase):
    pass


class BloodReturnUpdate(BaseModel):
    return_reason_details: Optional[str] = None
    condition_on_return: Optional[str] = None
    temperature_on_return: Optional[float] = None
    notes: Optional[str] = None


class BloodReturnResponse(BloodReturnBase):
    id: int
    status: str
    returned_at: datetime
    received_at: Optional[datetime] = None
    can_restock: bool
    is_eligible_for_restock: bool
    restock_decision: Optional[str] = None
    restock_decision_by: Optional[str] = None
    restock_decision_at: Optional[datetime] = None
    disposal_reason: Optional[str] = None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class RestockDecisionRequest(BaseModel):
    decision: str
    decided_by: str
    disposal_reason: Optional[str] = None


class DispatchIssueValidation(BaseModel):
    can_issue: bool
    reason: Optional[str] = None
    validations: dict

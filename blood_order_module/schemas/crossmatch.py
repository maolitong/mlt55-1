from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime


class CrossmatchSampleBase(BaseModel):
    sample_number: str
    patient_id: int
    order_id: Optional[int] = None
    sample_type: str = "SERUM"
    collection_date: datetime
    collector: str
    volume_ml: Optional[float] = None
    anticoagulant: Optional[str] = None
    has_hemolysis: bool = False
    has_clotting: bool = False
    is_post_transfusion: bool = False
    transfusion_within_3_months: bool = False
    notes: Optional[str] = None


class CrossmatchSampleCreate(CrossmatchSampleBase):
    pass


class CrossmatchSampleUpdate(BaseModel):
    status: Optional[str] = None
    rejection_reason: Optional[str] = None
    notes: Optional[str] = None


class CrossmatchSampleResponse(CrossmatchSampleBase):
    id: int
    status: str
    received_date: Optional[datetime] = None
    receiver: Optional[str] = None
    expiration_date: datetime
    is_expired: bool
    days_until_expiry: int
    condition: Optional[str] = None
    rejection_reason: Optional[str] = None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class SampleAcceptanceRequest(BaseModel):
    receiver: str
    condition: Optional[str] = None
    notes: Optional[str] = None


class SampleRejectionRequest(BaseModel):
    reason: str
    receiver: str
    notes: Optional[str] = None


class IrregularAntibodyRecordBase(BaseModel):
    patient_id: int
    sample_id: Optional[int] = None
    antibody_specificity: str
    titer: Optional[str] = None
    reaction_grade: Optional[str] = None
    test_method: Optional[str] = None
    tested_by: str
    is_clinically_significant: bool = True
    notes: Optional[str] = None
    is_active: bool = True


class IrregularAntibodyRecordCreate(IrregularAntibodyRecordBase):
    pass


class IrregularAntibodyRecordUpdate(BaseModel):
    antibody_specificity: Optional[str] = None
    titer: Optional[str] = None
    reaction_grade: Optional[str] = None
    is_clinically_significant: Optional[bool] = None
    notes: Optional[str] = None
    is_active: Optional[bool] = None


class IrregularAntibodyRecordResponse(IrregularAntibodyRecordBase):
    id: int
    test_date: datetime
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class CrossmatchResultBase(BaseModel):
    result_number: str
    order_id: int
    patient_sample_id: int
    blood_unit_id: int
    method: str
    phase: str = "AHG"
    patient_cell_reaction: Optional[str] = None
    donor_cell_reaction: Optional[str] = None
    auto_control_reaction: Optional[str] = None
    tested_by: str
    notes: Optional[str] = None


class CrossmatchResultCreate(CrossmatchResultBase):
    pass


class CrossmatchResultUpdate(BaseModel):
    patient_cell_reaction: Optional[str] = None
    donor_cell_reaction: Optional[str] = None
    auto_control_reaction: Optional[str] = None
    result_status: Optional[str] = None
    is_compatible: Optional[bool] = None
    incompatibility_reason: Optional[str] = None
    antibody_identified: Optional[str] = None
    is_hold: Optional[bool] = None
    hold_reason: Optional[str] = None
    notes: Optional[str] = None


class CrossmatchResultResponse(CrossmatchResultBase):
    id: int
    result_status: str
    is_compatible: bool
    incompatibility_reason: Optional[str] = None
    antibody_identified: Optional[str] = None
    test_date: datetime
    reviewed_by: Optional[str] = None
    reviewed_at: Optional[datetime] = None
    is_hold: bool
    hold_reason: Optional[str] = None
    expires_at: datetime
    is_expired: bool
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class CrossmatchCompleteRequest(BaseModel):
    result_status: str
    is_compatible: bool
    reviewed_by: str
    incompatibility_reason: Optional[str] = None
    antibody_identified: Optional[str] = None
    notes: Optional[str] = None


class CrossmatchSummary(BaseModel):
    order_id: int
    total_units: int
    compatible_units: int
    incompatible_units: int
    pending_units: int
    all_compatible: bool
    can_issue: bool

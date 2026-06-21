from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime


class BloodTypeBase(BaseModel):
    abo_type: str = Field(..., pattern="^(A|B|AB|O)$")
    rh_type: str = Field(..., pattern="^(POSITIVE|NEGATIVE|WEAK)$")
    antibody_screen_result: Optional[str] = "PENDING"
    antibody_details: Optional[str] = None
    is_rare_blood_type: bool = False
    rare_blood_notes: Optional[str] = None


class BloodTypeInfoCreate(BloodTypeBase):
    donor_id: Optional[int] = None
    patient_id: Optional[int] = None


class BloodTypeInfoUpdate(BaseModel):
    antibody_screen_result: Optional[str] = None
    antibody_details: Optional[str] = None
    is_rare_blood_type: Optional[bool] = None
    rare_blood_notes: Optional[str] = None


class BloodTypeInfoResponse(BloodTypeBase):
    id: int
    full_blood_type: str
    can_donate_to: list
    can_receive_from: list
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class BloodCompatibilityCheck(BaseModel):
    donor_blood_type: str
    recipient_blood_type: str
    is_compatible: bool
    notes: Optional[str] = None

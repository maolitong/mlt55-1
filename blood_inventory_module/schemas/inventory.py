from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime, date


class BloodUnitBase(BaseModel):
    unit_number: str
    collection_id: int
    component_type: str
    abo_type: str
    rh_type: str
    volume_ml: float
    production_date: date
    storage_location: str
    storage_temperature: Optional[float] = None
    is_rare_blood: bool = False
    special_requirements: Optional[str] = None
    notes: Optional[str] = None


class BloodUnitCreate(BloodUnitBase):
    pass


class BloodUnitUpdate(BaseModel):
    storage_location: Optional[str] = None
    storage_temperature: Optional[float] = None
    status: Optional[str] = None
    special_requirements: Optional[str] = None
    notes: Optional[str] = None


class BloodUnitResponse(BloodUnitBase):
    id: int
    expiry_date: date
    status: str
    days_until_expiry: int
    is_expired: bool
    is_near_expiry: bool
    is_temperature_normal: bool
    temperature_alert_level: str
    reserved_by_order_id: Optional[int] = None
    crossmatch_result_id: Optional[int] = None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class BloodUnitWithLogsResponse(BloodUnitResponse):
    temperature_logs: List["TemperatureLogResponse"] = []

    class Config:
        from_attributes = True


class TemperatureLogBase(BaseModel):
    blood_unit_id: int
    temperature: float
    location: Optional[str] = None
    recorded_by: Optional[str] = None
    notes: Optional[str] = None


class TemperatureLogCreate(TemperatureLogBase):
    pass


class TemperatureLogResponse(TemperatureLogBase):
    id: int
    log_time: datetime
    alert_level: str
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class InventoryCheckpointBase(BaseModel):
    checkpoint_date: date
    component_type: str
    abo_type: str
    rh_type: str
    checked_by: Optional[str] = None
    notes: Optional[str] = None


class InventoryCheckpointCreate(InventoryCheckpointBase):
    pass


class InventoryCheckpointResponse(InventoryCheckpointBase):
    id: int
    total_units: int
    available_units: int
    reserved_units: int
    allocated_units: int
    near_expiry_units: int
    expired_units: int
    total_volume_ml: float
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class InventorySummary(BaseModel):
    component_type: str
    abo_type: str
    rh_type: str
    total_units: int
    available_units: int
    reserved_units: int
    allocated_units: int
    near_expiry_units: int
    expired_units: int
    total_volume_ml: float


class FIFOAllocationRequest(BaseModel):
    component_type: str
    abo_type: str
    rh_type: str
    quantity_ml: float
    allow_substitution: bool = False
    is_urgent: bool = False
    order_id: Optional[int] = None


class FIFOAllocationResult(BaseModel):
    success: bool
    allocated_units: List[BloodUnitResponse] = []
    total_allocated_ml: float = 0
    deficit_ml: float = 0
    message: Optional[str] = None


class TemperatureAlert(BaseModel):
    blood_unit_id: int
    unit_number: str
    component_type: str
    current_temperature: float
    alert_level: str
    required_min: float
    required_max: float
    duration_minutes: Optional[float] = None


class ExpiryAlert(BaseModel):
    blood_unit_id: int
    unit_number: str
    component_type: str
    abo_type: str
    rh_type: str
    expiry_date: date
    days_until_expiry: int
    volume_ml: float


class DiscardRequest(BaseModel):
    reason: str
    discarded_by: str
    notes: Optional[str] = None


BloodUnitWithLogsResponse.model_rebuild()

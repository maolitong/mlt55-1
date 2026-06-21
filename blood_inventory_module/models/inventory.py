from enum import Enum
from datetime import datetime, timedelta
from sqlalchemy import Column, Integer, String, Boolean, DateTime, ForeignKey, Float, Date
from sqlalchemy.orm import relationship
from common.models import BaseModel
from config.settings import settings


class BloodComponentType(str, Enum):
    WHOLE_BLOOD = "WHOLE_BLOOD"
    RED_CELLS = "RED_CELLS"
    PLASMA = "PLASMA"
    PLATELETS = "PLATELETS"
    CRYOPRECIPITATE = "CRYOPRECIPITATE"
    GRANULOCYTES = "GRANULOCYTES"


class InventoryStatus(str, Enum):
    AVAILABLE = "AVAILABLE"
    RESERVED = "RESERVED"
    ALLOCATED = "ALLOCATED"
    ISSUED = "ISSUED"
    EXPIRED = "EXPIRED"
    DISCARDED = "DISCARDED"
    TRANSFERRED = "TRANSFERRED"


class TemperatureAlertLevel(str, Enum):
    NORMAL = "NORMAL"
    WARNING = "WARNING"
    CRITICAL = "CRITICAL"


class BloodUnit(BaseModel):
    __tablename__ = "blood_units"

    unit_number = Column(String(50), unique=True, index=True, nullable=False)
    collection_id = Column(Integer, ForeignKey("blood_collections.id"), nullable=False)
    component_type = Column(String(20), nullable=False, index=True)
    abo_type = Column(String(2), nullable=False, index=True)
    rh_type = Column(String(10), nullable=False, index=True)
    volume_ml = Column(Float, nullable=False)
    production_date = Column(Date, nullable=False)
    expiry_date = Column(Date, nullable=False, index=True)
    storage_location = Column(String(100), nullable=False)
    storage_temperature = Column(Float, nullable=True)
    status = Column(String(20), default="AVAILABLE", index=True)
    is_rare_blood = Column(Boolean, default=False)
    special_requirements = Column(String(500), nullable=True)
    reserved_by_order_id = Column(Integer, ForeignKey("blood_orders.id"), nullable=True)
    crossmatch_result_id = Column(Integer, ForeignKey("crossmatch_results.id"), nullable=True)
    notes = Column(String(500), nullable=True)

    collection = relationship("BloodCollection", back_populates="blood_unit")
    temperature_logs = relationship("TemperatureLog", back_populates="blood_unit", order_by="TemperatureLog.log_time.desc()")
    reservation = relationship("BloodOrder", foreign_keys=[reserved_by_order_id], back_populates="reserved_units")

    @property
    def days_until_expiry(self) -> int:
        return (self.expiry_date - datetime.utcnow().date()).days

    @property
    def is_expired(self) -> bool:
        return datetime.utcnow().date() > self.expiry_date

    @property
    def is_near_expiry(self) -> bool:
        days = self.days_until_expiry
        if self.component_type == BloodComponentType.PLATELETS.value:
            return days <= 1
        elif self.component_type == BloodComponentType.PLASMA.value:
            return days <= 30
        else:
            return days <= 7

    @property
    def is_temperature_normal(self) -> bool:
        if not self.storage_temperature:
            return False
        temp_req = settings.TEMPERATURE_REQUIREMENTS.get(self.component_type)
        if not temp_req:
            return True
        return temp_req["min"] <= self.storage_temperature <= temp_req["max"]

    @property
    def temperature_alert_level(self) -> str:
        if not self.storage_temperature:
            return TemperatureAlertLevel.WARNING.value
        temp_req = settings.TEMPERATURE_REQUIREMENTS.get(self.component_type)
        if not temp_req:
            return TemperatureAlertLevel.NORMAL.value
        if temp_req["min"] <= self.storage_temperature <= temp_req["max"]:
            return TemperatureAlertLevel.NORMAL.value
        deviation = min(
            abs(self.storage_temperature - temp_req["min"]),
            abs(self.storage_temperature - temp_req["max"])
        )
        if deviation <= 2:
            return TemperatureAlertLevel.WARNING.value
        return TemperatureAlertLevel.CRITICAL.value

    @staticmethod
    def calculate_expiry_date(component_type: str, production_date: datetime) -> datetime:
        validity = settings.BLOOD_VALIDITY_PERIODS.get(component_type, timedelta(days=35))
        return production_date + validity

    def reserve(self, order_id: int):
        self.status = InventoryStatus.RESERVED.value
        self.reserved_by_order_id = order_id

    def release_reservation(self):
        self.status = InventoryStatus.AVAILABLE.value
        self.reserved_by_order_id = None

    def allocate(self):
        self.status = InventoryStatus.ALLOCATED.value

    def issue(self):
        self.status = InventoryStatus.ISSUED.value

    def discard(self, reason: str):
        self.status = InventoryStatus.DISCARDED.value
        self.notes = (self.notes or "") + f"\n报废原因: {reason}"

    def mark_expired(self):
        self.status = InventoryStatus.EXPIRED.value


class TemperatureLog(BaseModel):
    __tablename__ = "temperature_logs"

    blood_unit_id = Column(Integer, ForeignKey("blood_units.id"), nullable=False)
    temperature = Column(Float, nullable=False)
    log_time = Column(DateTime, default=datetime.utcnow, nullable=False)
    location = Column(String(100), nullable=True)
    recorded_by = Column(String(50), nullable=True)
    alert_level = Column(String(20), default="NORMAL")
    notes = Column(String(500), nullable=True)

    blood_unit = relationship("BloodUnit", back_populates="temperature_logs")

    @staticmethod
    def determine_alert_level(component_type: str, temperature: float) -> str:
        temp_req = settings.TEMPERATURE_REQUIREMENTS.get(component_type)
        if not temp_req:
            return TemperatureAlertLevel.NORMAL.value
        if temp_req["min"] <= temperature <= temp_req["max"]:
            return TemperatureAlertLevel.NORMAL.value
        deviation = min(
            abs(temperature - temp_req["min"]),
            abs(temperature - temp_req["max"])
        )
        if deviation <= 2:
            return TemperatureAlertLevel.WARNING.value
        return TemperatureAlertLevel.CRITICAL.value


class InventoryCheckpoint(BaseModel):
    __tablename__ = "inventory_checkpoints"

    checkpoint_date = Column(Date, default=datetime.utcnow, nullable=False, index=True)
    component_type = Column(String(20), nullable=False, index=True)
    abo_type = Column(String(2), nullable=False, index=True)
    rh_type = Column(String(10), nullable=False, index=True)
    total_units = Column(Integer, default=0)
    available_units = Column(Integer, default=0)
    reserved_units = Column(Integer, default=0)
    allocated_units = Column(Integer, default=0)
    near_expiry_units = Column(Integer, default=0)
    expired_units = Column(Integer, default=0)
    total_volume_ml = Column(Float, default=0)
    checked_by = Column(String(50), nullable=True)
    notes = Column(String(500), nullable=True)

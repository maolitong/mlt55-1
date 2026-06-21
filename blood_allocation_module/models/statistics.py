from datetime import datetime
from sqlalchemy import Column, Integer, String, Boolean, DateTime, ForeignKey, Float
from sqlalchemy.orm import relationship
from common.models import BaseModel


class InventoryTurnover(BaseModel):
    __tablename__ = "inventory_turnover_stats"

    period_type = Column(String(20), nullable=False, index=True)
    period_start = Column(DateTime, nullable=False, index=True)
    period_end = Column(DateTime, nullable=False, index=True)
    component_type = Column(String(30), nullable=True, index=True)
    abo_type = Column(String(10), nullable=True, index=True)
    rh_type = Column(String(10), nullable=True, index=True)

    beginning_inventory_units = Column(Integer, default=0)
    beginning_inventory_ml = Column(Float, default=0)
    received_units = Column(Integer, default=0)
    received_ml = Column(Float, default=0)
    issued_units = Column(Integer, default=0)
    issued_ml = Column(Float, default=0)
    transferred_out_units = Column(Integer, default=0)
    transferred_out_ml = Column(Float, default=0)
    discarded_expired_units = Column(Integer, default=0)
    discarded_expired_ml = Column(Float, default=0)
    discarded_other_units = Column(Integer, default=0)
    discarded_other_ml = Column(Float, default=0)
    returned_units = Column(Integer, default=0)
    returned_ml = Column(Float, default=0)
    ending_inventory_units = Column(Integer, default=0)
    ending_inventory_ml = Column(Float, default=0)

    turnover_rate = Column(Float, nullable=True)
    average_daily_usage_ml = Column(Float, nullable=True)
    days_of_inventory = Column(Float, nullable=True)

    total_received_value = Column(Float, nullable=True)
    total_issued_value = Column(Float, nullable=True)
    total_discarded_value = Column(Float, nullable=True)

    notes = Column(String(500), nullable=True)
    calculated_at = Column(DateTime, default=datetime.utcnow, nullable=False)


class ExpiryDiscardStat(BaseModel):
    __tablename__ = "expiry_discard_stats"

    period_type = Column(String(20), nullable=False, index=True)
    period_start = Column(DateTime, nullable=False, index=True)
    period_end = Column(DateTime, nullable=False, index=True)
    component_type = Column(String(30), nullable=True, index=True)
    abo_type = Column(String(10), nullable=True, index=True)
    rh_type = Column(String(10), nullable=True, index=True)

    total_expired_units = Column(Integer, default=0)
    total_expired_ml = Column(Float, default=0)
    total_discarded_units = Column(Integer, default=0)
    total_discarded_ml = Column(Float, default=0)

    expired_value = Column(Float, default=0)
    discarded_value = Column(Float, default=0)
    total_loss_value = Column(Float, default=0)

    discard_reasons = Column(String(1000), nullable=True)

    units_discarded_within_24h = Column(Integer, default=0)
    units_discarded_1_to_7_days = Column(Integer, default=0)
    units_discarded_over_7_days = Column(Integer, default=0)

    loss_rate_percentage = Column(Float, nullable=True)
    notes = Column(String(500), nullable=True)
    calculated_at = Column(DateTime, default=datetime.utcnow, nullable=False)


class BloodUsageRanking(BaseModel):
    __tablename__ = "blood_usage_rankings"

    period_type = Column(String(20), nullable=False, index=True)
    period_start = Column(DateTime, nullable=False, index=True)
    period_end = Column(DateTime, nullable=False, index=True)
    department = Column(String(100), nullable=True, index=True)
    doctor = Column(String(50), nullable=True, index=True)
    diagnosis = Column(String(200), nullable=True, index=True)

    total_orders = Column(Integer, default=0)
    total_units_requested = Column(Integer, default=0)
    total_ml_requested = Column(Float, default=0)
    total_units_issued = Column(Integer, default=0)
    total_ml_issued = Column(Float, default=0)
    total_units_transfused = Column(Integer, default=0)
    total_ml_transfused = Column(Float, default=0)

    order_fulfillment_rate = Column(Float, nullable=True)
    transfusion_rate = Column(Float, nullable=True)
    average_ml_per_transfusion = Column(Float, nullable=True)

    total_cost = Column(Float, nullable=True)
    ranking_score = Column(Float, nullable=True)

    crossmatch_incompatible_count = Column(Integer, default=0)
    adverse_event_count = Column(Integer, default=0)
    return_count = Column(Integer, default=0)

    notes = Column(String(500), nullable=True)
    calculated_at = Column(DateTime, default=datetime.utcnow, nullable=False)


class BloodTypeDistribution(BaseModel):
    __tablename__ = "blood_type_distributions"

    period_type = Column(String(20), nullable=False, index=True)
    period_start = Column(DateTime, nullable=False, index=True)
    period_end = Column(DateTime, nullable=False, index=True)
    component_type = Column(String(30), nullable=True, index=True)

    abo_type = Column(String(10), nullable=False, index=True)
    rh_type = Column(String(10), nullable=False, index=True)

    donor_count = Column(Integer, default=0)
    donation_count = Column(Integer, default=0)
    total_units_collected = Column(Integer, default=0)
    total_ml_collected = Column(Float, default=0)

    inventory_units = Column(Integer, default=0)
    inventory_ml = Column(Float, default=0)
    inventory_value = Column(Float, default=0)

    issued_units = Column(Integer, default=0)
    issued_ml = Column(Float, default=0)

    percentage_of_total = Column(Float, nullable=True)
    supply_demand_ratio = Column(Float, nullable=True)

    notes = Column(String(500), nullable=True)
    calculated_at = Column(DateTime, default=datetime.utcnow, nullable=False)


class AlertStat(BaseModel):
    __tablename__ = "alert_stats"

    alert_type = Column(String(50), nullable=False, index=True)
    severity = Column(String(20), nullable=False, index=True)
    component_type = Column(String(30), nullable=True, index=True)
    abo_type = Column(String(10), nullable=True, index=True)
    rh_type = Column(String(10), nullable=True, index=True)

    alert_count = Column(Integer, default=0)
    acknowledged_count = Column(Integer, default=0)
    resolved_count = Column(Integer, default=0)
    average_response_time_minutes = Column(Float, nullable=True)
    average_resolution_time_minutes = Column(Float, nullable=True)

    period_start = Column(DateTime, nullable=False, index=True)
    period_end = Column(DateTime, nullable=False, index=True)

    notes = Column(String(500), nullable=True)
    calculated_at = Column(DateTime, default=datetime.utcnow, nullable=False)

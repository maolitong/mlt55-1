from typing import List, Optional, Dict
from datetime import datetime, timedelta
from sqlalchemy.orm import Session
from sqlalchemy import and_, or_, func

from blood_donor_module.models import BloodCollection, CollectionStatus
from blood_inventory_module.models import (
    BloodUnit,
    TemperatureLog,
    InventoryCheckpoint,
    InventoryStatus,
    TemperatureAlertLevel,
)
from blood_inventory_module.schemas import (
    BloodUnitCreate,
    BloodUnitUpdate,
    TemperatureLogCreate,
    InventoryCheckpointCreate,
    FIFOAllocationRequest,
    FIFOAllocationResult,
    InventorySummary,
    TemperatureAlert,
    ExpiryAlert,
)
from config.settings import settings


class BloodUnitService:
    @staticmethod
    def create_blood_unit(db: Session, unit_in: BloodUnitCreate) -> Optional[BloodUnit]:
        collection = db.query(BloodCollection).filter(
            BloodCollection.id == unit_in.collection_id
        ).first()

        if not collection:
            return None
        if collection.status != CollectionStatus.QUALIFIED.value:
            return None

        blood_unit = BloodUnit(**unit_in.model_dump())
        blood_unit.expiry_date = BloodUnit.calculate_expiry_date(
            unit_in.component_type,
            datetime.combine(unit_in.production_date, datetime.min.time())
        ).date()
        blood_unit.status = InventoryStatus.AVAILABLE.value

        db.add(blood_unit)
        db.commit()
        db.refresh(blood_unit)
        return blood_unit

    @staticmethod
    def get_blood_unit(db: Session, unit_id: int) -> Optional[BloodUnit]:
        return db.query(BloodUnit).filter(BloodUnit.id == unit_id).first()

    @staticmethod
    def get_blood_unit_by_number(db: Session, unit_number: str) -> Optional[BloodUnit]:
        return db.query(BloodUnit).filter(BloodUnit.unit_number == unit_number).first()

    @staticmethod
    def get_blood_units(
        db: Session,
        skip: int = 0,
        limit: int = 100,
        component_type: Optional[str] = None,
        abo_type: Optional[str] = None,
        rh_type: Optional[str] = None,
        status: Optional[str] = None,
        is_rare_blood: Optional[bool] = None,
        storage_location: Optional[str] = None,
    ) -> List[BloodUnit]:
        query = db.query(BloodUnit)
        if component_type:
            query = query.filter(BloodUnit.component_type == component_type)
        if abo_type:
            query = query.filter(BloodUnit.abo_type == abo_type)
        if rh_type:
            query = query.filter(BloodUnit.rh_type == rh_type)
        if status:
            query = query.filter(BloodUnit.status == status)
        if is_rare_blood is not None:
            query = query.filter(BloodUnit.is_rare_blood == is_rare_blood)
        if storage_location:
            query = query.filter(BloodUnit.storage_location == storage_location)
        return query.order_by(BloodUnit.expiry_date.asc()).offset(skip).limit(limit).all()

    @staticmethod
    def update_blood_unit(db: Session, unit_id: int, unit_in: BloodUnitUpdate) -> Optional[BloodUnit]:
        unit = BloodUnitService.get_blood_unit(db, unit_id)
        if not unit:
            return None
        update_data = unit_in.model_dump(exclude_unset=True)
        for field, value in update_data.items():
            setattr(unit, field, value)
        db.commit()
        db.refresh(unit)
        return unit

    @staticmethod
    def discard_blood_unit(db: Session, unit_id: int, reason: str, discarded_by: str, notes: Optional[str] = None) -> Optional[BloodUnit]:
        unit = BloodUnitService.get_blood_unit(db, unit_id)
        if not unit:
            return None
        unit.discard(reason)
        if notes:
            unit.notes = (unit.notes or "") + f"\n操作人: {discarded_by}, 备注: {notes}"
        db.commit()
        db.refresh(unit)
        return unit

    @staticmethod
    def process_expired_units(db: Session) -> int:
        today = datetime.utcnow().date()
        expired_units = db.query(BloodUnit).filter(
            and_(
                BloodUnit.expiry_date < today,
                BloodUnit.status.in_([
                    InventoryStatus.AVAILABLE.value,
                    InventoryStatus.RESERVED.value,
                ])
            )
        ).all()
        for unit in expired_units:
            unit.mark_expired()
        db.commit()
        return len(expired_units)


class TemperatureService:
    @staticmethod
    def log_temperature(db: Session, log_in: TemperatureLogCreate) -> Optional[TemperatureLog]:
        unit = BloodUnitService.get_blood_unit(db, log_in.blood_unit_id)
        if not unit:
            return None

        alert_level = TemperatureLog.determine_alert_level(
            unit.component_type, log_in.temperature
        )

        temp_log = TemperatureLog(**log_in.model_dump())
        temp_log.alert_level = alert_level
        db.add(temp_log)

        unit.storage_temperature = log_in.temperature
        if log_in.location:
            unit.storage_location = log_in.location

        db.commit()
        db.refresh(temp_log)
        return temp_log

    @staticmethod
    def get_temperature_logs(db: Session, blood_unit_id: int, limit: int = 100) -> List[TemperatureLog]:
        return db.query(TemperatureLog).filter(
            TemperatureLog.blood_unit_id == blood_unit_id
        ).order_by(TemperatureLog.log_time.desc()).limit(limit).all()

    @staticmethod
    def get_temperature_alerts(db: Session, alert_level: Optional[str] = None) -> List[TemperatureAlert]:
        alerts = []
        query = db.query(BloodUnit).filter(
            BloodUnit.status.in_([
                InventoryStatus.AVAILABLE.value,
                InventoryStatus.RESERVED.value,
                InventoryStatus.ALLOCATED.value,
            ]),
            BloodUnit.storage_temperature.isnot(None),
        )

        if alert_level == TemperatureAlertLevel.WARNING.value:
            query = query.filter(BloodUnit.storage_temperature.isnot(None))
        elif alert_level == TemperatureAlertLevel.CRITICAL.value:
            query = query.filter(BloodUnit.storage_temperature.isnot(None))

        units = query.all()

        for unit in units:
            unit_alert_level = unit.temperature_alert_level
            if alert_level and unit_alert_level != alert_level:
                continue
            if unit_alert_level == TemperatureAlertLevel.NORMAL.value:
                continue

            temp_req = settings.TEMPERATURE_REQUIREMENTS.get(unit.component_type, {"min": 2, "max": 6})
            alerts.append(TemperatureAlert(
                blood_unit_id=unit.id,
                unit_number=unit.unit_number,
                component_type=unit.component_type,
                current_temperature=unit.storage_temperature,
                alert_level=unit_alert_level,
                required_min=temp_req["min"],
                required_max=temp_req["max"],
            ))

        return alerts


class FIFOAllocationService:
    @staticmethod
    def get_available_units_for_allocation(
        db: Session,
        component_type: str,
        abo_type: str,
        rh_type: str,
        exclude_order_ids: Optional[List[int]] = None,
    ) -> List[BloodUnit]:
        query = db.query(BloodUnit).filter(
            BloodUnit.component_type == component_type,
            BloodUnit.abo_type == abo_type,
            BloodUnit.rh_type == rh_type,
            BloodUnit.status == InventoryStatus.AVAILABLE.value,
            BloodUnit.is_expired == False,
        )

        if exclude_order_ids:
            query = query.filter(~BloodUnit.reserved_by_order_id.in_(exclude_order_ids))

        return query.order_by(
            BloodUnit.expiry_date.asc(),
            BloodUnit.production_date.asc(),
            BloodUnit.created_at.asc()
        ).all()

    @staticmethod
    def allocate_fifo(
        db: Session,
        request: FIFOAllocationRequest,
    ) -> FIFOAllocationResult:
        available_units = FIFOAllocationService.get_available_units_for_allocation(
            db,
            request.component_type,
            request.abo_type,
            request.rh_type,
        )

        if not available_units and request.allow_substitution:
            available_units = FIFOAllocationService._find_substitute_units(
                db, request.component_type, request.abo_type, request.rh_type
            )

        allocated = []
        total_allocated = 0.0
        remaining = request.quantity_ml

        for unit in available_units:
            if remaining <= 0:
                break
            if unit.volume_ml <= remaining + 50:
                if request.order_id:
                    unit.reserve(request.order_id)
                else:
                    unit.allocate()
                allocated.append(unit)
                total_allocated += unit.volume_ml
                remaining -= unit.volume_ml

        db.commit()

        success = total_allocated >= request.quantity_ml or (
            request.is_urgent and total_allocated > 0
        )

        message = None
        if not success:
            if not available_units:
                message = "无匹配血型的可用库存"
            elif remaining > 0:
                message = f"库存不足，缺{remaining:.0f}ml"

        return FIFOAllocationResult(
            success=success,
            allocated_units=allocated,
            total_allocated_ml=total_allocated,
            deficit_ml=max(0, remaining),
            message=message,
        )

    @staticmethod
    def _find_substitute_units(
        db: Session,
        component_type: str,
        abo_type: str,
        rh_type: str,
    ) -> List[BloodUnit]:
        compatible_abo = {
            "A": ["A", "O"],
            "B": ["B", "O"],
            "AB": ["AB", "A", "B", "O"],
            "O": ["O"],
        }

        compatible_rh = []
        if rh_type == "NEGATIVE":
            compatible_rh = ["NEGATIVE"]
        else:
            compatible_rh = ["NEGATIVE", "POSITIVE", "WEAK"]

        allowed_abo = compatible_abo.get(abo_type, [abo_type])

        units = db.query(BloodUnit).filter(
            BloodUnit.component_type == component_type,
            BloodUnit.abo_type.in_(allowed_abo),
            BloodUnit.rh_type.in_(compatible_rh),
            BloodUnit.status == InventoryStatus.AVAILABLE.value,
            BloodUnit.is_expired == False,
        ).order_by(
            func.field(BloodUnit.abo_type, abo_type),
            func.field(BloodUnit.rh_type, rh_type),
            BloodUnit.expiry_date.asc(),
        ).all()

        return units

    @staticmethod
    def release_allocation(db: Session, unit_ids: List[int]) -> int:
        units = db.query(BloodUnit).filter(BloodUnit.id.in_(unit_ids)).all()
        count = 0
        for unit in units:
            if unit.status in [InventoryStatus.RESERVED.value, InventoryStatus.ALLOCATED.value]:
                unit.release_reservation()
                count += 1
        db.commit()
        return count

    @staticmethod
    def preempt_allocation(
        db: Session,
        request: FIFOAllocationRequest,
        low_priority_order_ids: List[int],
    ) -> FIFOAllocationResult:
        available_units = FIFOAllocationService.get_available_units_for_allocation(
            db, request.component_type, request.abo_type, request.rh_type
        )

        low_priority_units = db.query(BloodUnit).filter(
            BloodUnit.component_type == request.component_type,
            BloodUnit.abo_type == request.abo_type,
            BloodUnit.rh_type == request.rh_type,
            BloodUnit.status == InventoryStatus.RESERVED.value,
            BloodUnit.reserved_by_order_id.in_(low_priority_order_ids),
        ).order_by(BloodUnit.expiry_date.asc()).all()

        all_candidates = available_units + low_priority_units
        all_candidates.sort(key=lambda u: u.expiry_date)

        allocated = []
        total_allocated = 0.0
        remaining = request.quantity_ml
        preempted_count = 0

        for unit in all_candidates:
            if remaining <= 0:
                break
            if unit.status == InventoryStatus.RESERVED.value:
                unit.release_reservation()
                preempted_count += 1
            if request.order_id:
                unit.reserve(request.order_id)
            else:
                unit.allocate()
            allocated.append(unit)
            total_allocated += unit.volume_ml
            remaining -= unit.volume_ml

        db.commit()

        success = total_allocated >= request.quantity_ml
        message = f"抢占{preempted_count}个低优先级预订" if preempted_count > 0 else None

        return FIFOAllocationResult(
            success=success,
            allocated_units=allocated,
            total_allocated_ml=total_allocated,
            deficit_ml=max(0, remaining),
            message=message,
        )


class InventorySummaryService:
    @staticmethod
    def get_inventory_summary(
        db: Session,
        component_type: Optional[str] = None,
        abo_type: Optional[str] = None,
        rh_type: Optional[str] = None,
    ) -> List[InventorySummary]:
        query = db.query(
            BloodUnit.component_type,
            BloodUnit.abo_type,
            BloodUnit.rh_type,
            func.count(BloodUnit.id).label("total_units"),
            func.sum(func.if_(BloodUnit.status == InventoryStatus.AVAILABLE.value, 1, 0)).label("available_units"),
            func.sum(func.if_(BloodUnit.status == InventoryStatus.RESERVED.value, 1, 0)).label("reserved_units"),
            func.sum(func.if_(BloodUnit.status == InventoryStatus.ALLOCATED.value, 1, 0)).label("allocated_units"),
            func.sum(func.if_(BloodUnit.is_near_expiry == True, 1, 0)).label("near_expiry_units"),
            func.sum(func.if_(BloodUnit.status == InventoryStatus.EXPIRED.value, 1, 0)).label("expired_units"),
            func.sum(BloodUnit.volume_ml).label("total_volume_ml"),
        )

        if component_type:
            query = query.filter(BloodUnit.component_type == component_type)
        if abo_type:
            query = query.filter(BloodUnit.abo_type == abo_type)
        if rh_type:
            query = query.filter(BloodUnit.rh_type == rh_type)

        results = query.group_by(
            BloodUnit.component_type,
            BloodUnit.abo_type,
            BloodUnit.rh_type,
        ).all()

        summaries = []
        for row in results:
            summaries.append(InventorySummary(
                component_type=row.component_type,
                abo_type=row.abo_type,
                rh_type=row.rh_type,
                total_units=row.total_units,
                available_units=row.available_units,
                reserved_units=row.reserved_units,
                allocated_units=row.allocated_units,
                near_expiry_units=row.near_expiry_units,
                expired_units=row.expired_units,
                total_volume_ml=row.total_volume_ml or 0,
            ))

        return summaries

    @staticmethod
    def get_expiry_alerts(db: Session, days_threshold: Optional[int] = None) -> List[ExpiryAlert]:
        alerts = []
        query = db.query(BloodUnit).filter(
            BloodUnit.status.in_([
                InventoryStatus.AVAILABLE.value,
                InventoryStatus.RESERVED.value,
            ]),
            BloodUnit.is_expired == False,
        )

        units = query.all()

        for unit in units:
            if days_threshold and unit.days_until_expiry > days_threshold:
                continue
            if unit.is_near_expiry or unit.days_until_expiry <= 14:
                alerts.append(ExpiryAlert(
                    blood_unit_id=unit.id,
                    unit_number=unit.unit_number,
                    component_type=unit.component_type,
                    abo_type=unit.abo_type,
                    rh_type=unit.rh_type,
                    expiry_date=unit.expiry_date,
                    days_until_expiry=unit.days_until_expiry,
                    volume_ml=unit.volume_ml,
                ))

        alerts.sort(key=lambda x: x.days_until_expiry)
        return alerts

    @staticmethod
    def create_checkpoint(db: Session, checkpoint_in: InventoryCheckpointCreate) -> InventoryCheckpoint:
        summary = InventorySummaryService.get_inventory_summary(
            db,
            component_type=checkpoint_in.component_type,
            abo_type=checkpoint_in.abo_type,
            rh_type=checkpoint_in.rh_type,
        )

        checkpoint = InventoryCheckpoint(**checkpoint_in.model_dump())
        if summary:
            s = summary[0]
            checkpoint.total_units = s.total_units
            checkpoint.available_units = s.available_units
            checkpoint.reserved_units = s.reserved_units
            checkpoint.allocated_units = s.allocated_units
            checkpoint.near_expiry_units = s.near_expiry_units
            checkpoint.expired_units = s.expired_units
            checkpoint.total_volume_ml = s.total_volume_ml

        db.add(checkpoint)
        db.commit()
        db.refresh(checkpoint)
        return checkpoint

    @staticmethod
    def get_checkpoints(
        db: Session,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
        component_type: Optional[str] = None,
    ) -> List[InventoryCheckpoint]:
        query = db.query(InventoryCheckpoint)
        if start_date:
            query = query.filter(InventoryCheckpoint.checkpoint_date >= start_date)
        if end_date:
            query = query.filter(InventoryCheckpoint.checkpoint_date <= end_date)
        if component_type:
            query = query.filter(InventoryCheckpoint.component_type == component_type)
        return query.order_by(InventoryCheckpoint.checkpoint_date.desc()).all()

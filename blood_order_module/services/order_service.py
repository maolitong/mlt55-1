from typing import List, Optional
from datetime import datetime
from sqlalchemy.orm import Session
from sqlalchemy import and_, or_

from blood_order_module.models import (
    Patient,
    BloodOrder,
    OrderAuditLog,
    UrgencyLevel,
    OrderStatus,
)
from blood_order_module.schemas import (
    PatientCreate,
    PatientUpdate,
    BloodOrderCreate,
    BloodOrderUpdate,
    PreemptionResult,
)
from blood_inventory_module.services import (
    FIFOAllocationService,
)
from blood_inventory_module.schemas import (
    FIFOAllocationRequest,
)
from config.settings import settings


class PatientService:
    @staticmethod
    def create_patient(db: Session, patient_in: PatientCreate) -> Patient:
        patient = Patient(**patient_in.model_dump())
        db.add(patient)
        db.commit()
        db.refresh(patient)
        return patient

    @staticmethod
    def get_patient(db: Session, patient_id: int) -> Optional[Patient]:
        return db.query(Patient).filter(Patient.id == patient_id).first()

    @staticmethod
    def get_patient_by_patient_id(db: Session, patient_id_str: str) -> Optional[Patient]:
        return db.query(Patient).filter(Patient.patient_id == patient_id_str).first()

    @staticmethod
    def get_patients(
        db: Session,
        skip: int = 0,
        limit: int = 100,
        department: Optional[str] = None,
    ) -> List[Patient]:
        query = db.query(Patient)
        if department:
            query = query.filter(Patient.department == department)
        return query.offset(skip).limit(limit).all()

    @staticmethod
    def update_patient(db: Session, patient_id: int, patient_in: PatientUpdate) -> Optional[Patient]:
        patient = PatientService.get_patient(db, patient_id)
        if not patient:
            return None
        update_data = patient_in.model_dump(exclude_unset=True)
        for field, value in update_data.items():
            setattr(patient, field, value)
        db.commit()
        db.refresh(patient)
        return patient


class OrderService:
    @staticmethod
    def create_order(db: Session, order_in: BloodOrderCreate) -> BloodOrder:
        order = BloodOrder(**order_in.model_dump())
        order.status = OrderStatus.PENDING.value
        order.priority_score = order.calculate_priority_score()
        db.add(order)

        audit_log = OrderAuditLog(
            order_id=order.id,
            old_status=None,
            new_status=OrderStatus.PENDING.value,
            action="创建订血单",
            performed_by="SYSTEM",
        )
        db.add(audit_log)

        db.commit()
        db.refresh(order)
        return order

    @staticmethod
    def get_order(db: Session, order_id: int) -> Optional[BloodOrder]:
        return db.query(BloodOrder).filter(BloodOrder.id == order_id).first()

    @staticmethod
    def get_orders(
        db: Session,
        skip: int = 0,
        limit: int = 100,
        status: Optional[str] = None,
        urgency_level: Optional[str] = None,
        department: Optional[str] = None,
        patient_id: Optional[int] = None,
    ) -> List[BloodOrder]:
        query = db.query(BloodOrder)
        if status:
            query = query.filter(BloodOrder.status == status)
        if urgency_level:
            query = query.filter(BloodOrder.urgency_level == urgency_level)
        if department:
            query = query.filter(BloodOrder.department == department)
        if patient_id:
            query = query.filter(BloodOrder.patient_id == patient_id)
        return query.order_by(
            BloodOrder.priority_score.asc(),
            BloodOrder.created_at.asc(),
        ).offset(skip).limit(limit).all()

    @staticmethod
    def update_order(db: Session, order_id: int, order_in: BloodOrderUpdate) -> Optional[BloodOrder]:
        order = OrderService.get_order(db, order_id)
        if not order:
            return None
        if order.status not in [OrderStatus.DRAFT.value, OrderStatus.PENDING.value]:
            return None
        old_status = order.status
        update_data = order_in.model_dump(exclude_unset=True)
        for field, value in update_data.items():
            setattr(order, field, value)
        order.priority_score = order.calculate_priority_score()

        audit_log = OrderAuditLog(
            order_id=order.id,
            old_status=old_status,
            new_status=order.status,
            action="更新订血单",
            performed_by="SYSTEM",
        )
        db.add(audit_log)

        db.commit()
        db.refresh(order)
        return order

    @staticmethod
    def approve_order(db: Session, order_id: int, approved_by: str, notes: Optional[str] = None) -> Optional[BloodOrder]:
        order = OrderService.get_order(db, order_id)
        if not order or order.status != OrderStatus.PENDING.value:
            return None
        old_status = order.status
        order.approve(approved_by)

        audit_log = OrderAuditLog(
            order_id=order.id,
            old_status=old_status,
            new_status=OrderStatus.APPROVED.value,
            action="审核通过",
            performed_by=approved_by,
            notes=notes,
        )
        db.add(audit_log)

        db.commit()
        db.refresh(order)

        OrderService._allocate_inventory(db, order)

        return order

    @staticmethod
    def reject_order(db: Session, order_id: int, reason: str, rejected_by: str, notes: Optional[str] = None) -> Optional[BloodOrder]:
        order = OrderService.get_order(db, order_id)
        if not order or order.status != OrderStatus.PENDING.value:
            return None
        old_status = order.status
        order.reject(reason, rejected_by)

        audit_log = OrderAuditLog(
            order_id=order.id,
            old_status=old_status,
            new_status=OrderStatus.REJECTED.value,
            action="审核拒绝",
            performed_by=rejected_by,
            notes=notes,
        )
        db.add(audit_log)

        db.commit()
        db.refresh(order)
        return order

    @staticmethod
    def cancel_order(db: Session, order_id: int, reason: str, cancelled_by: str, notes: Optional[str] = None) -> Optional[BloodOrder]:
        order = OrderService.get_order(db, order_id)
        if not order or order.status in [
            OrderStatus.COMPLETED.value,
            OrderStatus.CANCELLED.value,
            OrderStatus.REJECTED.value,
        ]:
            return None
        old_status = order.status

        reserved_unit_ids = [u.id for u in order.reserved_units]
        if reserved_unit_ids:
            FIFOAllocationService.release_allocation(db, reserved_unit_ids)

        order.cancel(reason, cancelled_by)

        audit_log = OrderAuditLog(
            order_id=order.id,
            old_status=old_status,
            new_status=OrderStatus.CANCELLED.value,
            action="取消订血单",
            performed_by=cancelled_by,
            notes=notes,
        )
        db.add(audit_log)

        db.commit()
        db.refresh(order)
        return order

    @staticmethod
    def _allocate_inventory(db: Session, order: BloodOrder):
        request = FIFOAllocationRequest(
            component_type=order.component_type,
            abo_type=order.abo_type,
            rh_type=order.rh_type,
            quantity_ml=order.quantity_ml,
            allow_substitution=order.allow_substitution,
            is_urgent=(order.urgency_level == UrgencyLevel.EMERGENCY.value),
            order_id=order.id,
        )

        result = FIFOAllocationService.allocate_fifo(db, request)

        if result.success:
            order.status = OrderStatus.ALLOCATED.value
            audit_log = OrderAuditLog(
                order_id=order.id,
                old_status=OrderStatus.APPROVED.value,
                new_status=OrderStatus.ALLOCATED.value,
                action="库存分配完成",
                performed_by="SYSTEM",
                notes=f"分配{len(result.allocated_units)}袋，共{result.total_allocated_ml:.0f}ml",
            )
            db.add(audit_log)
            db.commit()
        elif order.urgency_level == UrgencyLevel.EMERGENCY.value:
            OrderService._emergency_preempt(db, order)

    @staticmethod
    def _emergency_preempt(db: Session, urgent_order: BloodOrder):
        if not urgent_order.can_preempt_other:
            return

        preemptable_orders = db.query(BloodOrder).filter(
            BloodOrder.id != urgent_order.id,
            BloodOrder.priority_score > urgent_order.priority_score,
            BloodOrder.status.in_([
                OrderStatus.PENDING.value,
                OrderStatus.APPROVED.value,
                OrderStatus.ALLOCATED.value,
            ]),
            BloodOrder.component_type == urgent_order.component_type,
            BloodOrder.abo_type == urgent_order.abo_type,
            BloodOrder.rh_type == urgent_order.rh_type,
        ).order_by(BloodOrder.priority_score.desc()).all()

        preempt_target_ids = [o.id for o in preemptable_orders if o.is_preemptable]

        if not preempt_target_ids:
            return

        request = FIFOAllocationRequest(
            component_type=urgent_order.component_type,
            abo_type=urgent_order.abo_type,
            rh_type=urgent_order.rh_type,
            quantity_ml=urgent_order.quantity_ml,
            allow_substitution=urgent_order.allow_substitution,
            is_urgent=True,
            order_id=urgent_order.id,
        )

        result = FIFOAllocationService.preempt_allocation(db, request, preempt_target_ids)

        if result.success:
            urgent_order.status = OrderStatus.ALLOCATED.value

            for preempted_order in preemptable_orders:
                if preempted_order.id in preempt_target_ids and not preempted_order.reserved_units:
                    preempted_order.status = OrderStatus.PENDING.value
                    preempted_order.notes = (preempted_order.notes or "") + \
                        f"\n被紧急订单{urgent_order.order_number}抢占，已退回待处理"

                    audit_log = OrderAuditLog(
                        order_id=preempted_order.id,
                        old_status=OrderStatus.ALLOCATED.value,
                        new_status=OrderStatus.PENDING.value,
                        action="被紧急订单抢占",
                        performed_by="SYSTEM",
                        notes=f"被订单{urgent_order.order_number}抢占",
                    )
                    db.add(audit_log)

            audit_log = OrderAuditLog(
                order_id=urgent_order.id,
                old_status=OrderStatus.APPROVED.value,
                new_status=OrderStatus.ALLOCATED.value,
                action="紧急抢占库存成功",
                performed_by="SYSTEM",
                notes=result.message,
            )
            db.add(audit_log)
            db.commit()

    @staticmethod
    def process_preemption(
        db: Session,
        urgent_order_id: int,
        target_order_ids: List[int],
        performed_by: str,
    ) -> PreemptionResult:
        urgent_order = OrderService.get_order(db, urgent_order_id)
        if not urgent_order or not urgent_order.can_preempt_other:
            return PreemptionResult(
                success=False,
                preempted_order_count=0,
                released_unit_ids=[],
                message="紧急订单不符合抢占条件",
            )

        request = FIFOAllocationRequest(
            component_type=urgent_order.component_type,
            abo_type=urgent_order.abo_type,
            rh_type=urgent_order.rh_type,
            quantity_ml=urgent_order.quantity_ml,
            allow_substitution=urgent_order.allow_substitution,
            is_urgent=True,
            order_id=urgent_order.id,
        )

        result = FIFOAllocationService.preempt_allocation(db, request, target_order_ids)

        preempted_count = 0
        for order_id in target_order_ids:
            order = OrderService.get_order(db, order_id)
            if order and not order.reserved_units:
                old_status = order.status
                order.status = OrderStatus.PENDING.value
                order.notes = (order.notes or "") + \
                    f"\n被紧急订单{urgent_order.order_number}抢占"
                preempted_count += 1

                audit_log = OrderAuditLog(
                    order_id=order_id,
                    old_status=old_status,
                    new_status=OrderStatus.PENDING.value,
                    action="库存被紧急订单抢占",
                    performed_by=performed_by,
                    notes=f"被订单{urgent_order.order_number}抢占",
                )
                db.add(audit_log)

        if result.success:
            urgent_order.status = OrderStatus.ALLOCATED.value
            audit_log = OrderAuditLog(
                order_id=urgent_order_id,
                old_status=OrderStatus.APPROVED.value,
                new_status=OrderStatus.ALLOCATED.value,
                action="紧急抢占库存",
                performed_by=performed_by,
                notes=result.message,
            )
            db.add(audit_log)

        db.commit()

        return PreemptionResult(
            success=result.success,
            preempted_order_count=preempted_count,
            released_unit_ids=[u.id for u in result.allocated_units],
            message=result.message,
        )

    @staticmethod
    def get_pending_orders_by_priority(db: Session) -> List[BloodOrder]:
        return db.query(BloodOrder).filter(
            BloodOrder.status.in_([
                OrderStatus.PENDING.value,
                OrderStatus.APPROVED.value,
            ])
        ).order_by(
            BloodOrder.priority_score.asc(),
            BloodOrder.created_at.asc(),
        ).all()

    @staticmethod
    def update_order_status(db: Session, order_id: int, new_status: str, performed_by: str, notes: Optional[str] = None) -> Optional[BloodOrder]:
        order = OrderService.get_order(db, order_id)
        if not order:
            return None
        old_status = order.status
        order.status = new_status

        audit_log = OrderAuditLog(
            order_id=order.id,
            old_status=old_status,
            new_status=new_status,
            action=f"状态变更: {old_status} -> {new_status}",
            performed_by=performed_by,
            notes=notes,
        )
        db.add(audit_log)

        db.commit()
        db.refresh(order)
        return order

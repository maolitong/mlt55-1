from typing import List, Optional
from datetime import datetime
from sqlalchemy.orm import Session
from sqlalchemy import and_

from blood_order_module.models import (
    CrossmatchSample,
    CrossmatchResult,
    IrregularAntibodyRecord,
    SampleStatus,
    CrossmatchResultStatus,
    OrderStatus,
)
from blood_order_module.schemas import (
    CrossmatchSampleCreate,
    CrossmatchSampleUpdate,
    IrregularAntibodyRecordCreate,
    IrregularAntibodyRecordUpdate,
    CrossmatchResultCreate,
    CrossmatchResultUpdate,
    CrossmatchCompleteRequest,
    CrossmatchSummary,
)
from blood_order_module.services import OrderService
from blood_inventory_module.models import InventoryStatus


class CrossmatchSampleService:
    @staticmethod
    def create_sample(db: Session, sample_in: CrossmatchSampleCreate) -> CrossmatchSample:
        sample = CrossmatchSample(**sample_in.model_dump())
        sample.expiration_date = CrossmatchSample.calculate_expiration(sample_in.collection_date)
        sample.status = SampleStatus.RECEIVED.value
        db.add(sample)
        db.commit()
        db.refresh(sample)
        return sample

    @staticmethod
    def get_sample(db: Session, sample_id: int) -> Optional[CrossmatchSample]:
        return db.query(CrossmatchSample).filter(CrossmatchSample.id == sample_id).first()

    @staticmethod
    def get_sample_by_number(db: Session, sample_number: str) -> Optional[CrossmatchSample]:
        return db.query(CrossmatchSample).filter(CrossmatchSample.sample_number == sample_number).first()

    @staticmethod
    def get_samples(
        db: Session,
        skip: int = 0,
        limit: int = 100,
        status: Optional[str] = None,
        patient_id: Optional[int] = None,
        order_id: Optional[int] = None,
    ) -> List[CrossmatchSample]:
        query = db.query(CrossmatchSample)
        if status:
            query = query.filter(CrossmatchSample.status == status)
        if patient_id:
            query = query.filter(CrossmatchSample.patient_id == patient_id)
        if order_id:
            query = query.filter(CrossmatchSample.order_id == order_id)
        return query.order_by(CrossmatchSample.created_at.desc()).offset(skip).limit(limit).all()

    @staticmethod
    def accept_sample(db: Session, sample_id: int, receiver: str, condition: Optional[str] = None, notes: Optional[str] = None) -> Optional[CrossmatchSample]:
        sample = CrossmatchSampleService.get_sample(db, sample_id)
        if not sample or sample.status != SampleStatus.RECEIVED.value:
            return None
        if sample.is_expired:
            sample.status = SampleStatus.EXPIRED.value
            db.commit()
            return None
        sample.accept(receiver)
        if condition:
            sample.condition = condition
        if notes:
            sample.notes = (sample.notes or "") + f"\n{notes}"
        db.commit()
        db.refresh(sample)
        return sample

    @staticmethod
    def reject_sample(db: Session, sample_id: int, reason: str, receiver: str, notes: Optional[str] = None) -> Optional[CrossmatchSample]:
        sample = CrossmatchSampleService.get_sample(db, sample_id)
        if not sample or sample.status != SampleStatus.RECEIVED.value:
            return None
        sample.reject(reason, receiver)
        if notes:
            sample.notes = (sample.notes or "") + f"\n{notes}"
        db.commit()
        db.refresh(sample)
        return sample

    @staticmethod
    def update_sample(db: Session, sample_id: int, sample_in: CrossmatchSampleUpdate) -> Optional[CrossmatchSample]:
        sample = CrossmatchSampleService.get_sample(db, sample_id)
        if not sample:
            return None
        update_data = sample_in.model_dump(exclude_unset=True)
        for field, value in update_data.items():
            setattr(sample, field, value)
        db.commit()
        db.refresh(sample)
        return sample

    @staticmethod
    def process_expired_samples(db: Session) -> int:
        expired_samples = db.query(CrossmatchSample).filter(
            and_(
                CrossmatchSample.status.in_([
                    SampleStatus.RECEIVED.value,
                    SampleStatus.ACCEPTED.value,
                    SampleStatus.TESTING.value,
                ]),
                CrossmatchSample.expiration_date < datetime.utcnow(),
            )
        ).all()
        for sample in expired_samples:
            sample.status = SampleStatus.EXPIRED.value
        db.commit()
        return len(expired_samples)


class IrregularAntibodyService:
    @staticmethod
    def create_record(db: Session, record_in: IrregularAntibodyRecordCreate) -> IrregularAntibodyRecord:
        record = IrregularAntibodyRecord(**record_in.model_dump())
        db.add(record)
        db.commit()
        db.refresh(record)
        return record

    @staticmethod
    def get_record(db: Session, record_id: int) -> Optional[IrregularAntibodyRecord]:
        return db.query(IrregularAntibodyRecord).filter(IrregularAntibodyRecord.id == record_id).first()

    @staticmethod
    def get_patient_records(db: Session, patient_id: int, active_only: bool = True) -> List[IrregularAntibodyRecord]:
        query = db.query(IrregularAntibodyRecord).filter(
            IrregularAntibodyRecord.patient_id == patient_id
        )
        if active_only:
            query = query.filter(IrregularAntibodyRecord.is_active == True)
        return query.order_by(IrregularAntibodyRecord.test_date.desc()).all()

    @staticmethod
    def update_record(db: Session, record_id: int, record_in: IrregularAntibodyRecordUpdate) -> Optional[IrregularAntibodyRecord]:
        record = IrregularAntibodyService.get_record(db, record_id)
        if not record:
            return None
        update_data = record_in.model_dump(exclude_unset=True)
        for field, value in update_data.items():
            setattr(record, field, value)
        db.commit()
        db.refresh(record)
        return record

    @staticmethod
    def deactivate_record(db: Session, record_id: int, notes: Optional[str] = None) -> Optional[IrregularAntibodyRecord]:
        record = IrregularAntibodyService.get_record(db, record_id)
        if not record:
            return None
        record.is_active = False
        if notes:
            record.notes = (record.notes or "") + f"\n停用原因: {notes}"
        db.commit()
        db.refresh(record)
        return record


class CrossmatchResultService:
    @staticmethod
    def create_result(db: Session, result_in: CrossmatchResultCreate) -> Optional[CrossmatchResult]:
        sample = CrossmatchSampleService.get_sample(db, result_in.patient_sample_id)
        if not sample or sample.status != SampleStatus.ACCEPTED.value:
            return None
        if sample.is_expired:
            return None

        result = CrossmatchResult(**result_in.model_dump())
        result.expires_at = CrossmatchResult.calculate_expiration()
        result.result_status = CrossmatchResultStatus.PENDING.value
        db.add(result)

        order = OrderService.get_order(db, result_in.order_id)
        if order and order.status == OrderStatus.ALLOCATED.value:
            OrderService.update_order_status(
                db, result_in.order_id,
                OrderStatus.CROSSMATCHING.value,
                "SYSTEM",
                "开始交叉配血"
            )

        db.commit()
        db.refresh(result)
        return result

    @staticmethod
    def get_result(db: Session, result_id: int) -> Optional[CrossmatchResult]:
        return db.query(CrossmatchResult).filter(CrossmatchResult.id == result_id).first()

    @staticmethod
    def get_results(
        db: Session,
        skip: int = 0,
        limit: int = 100,
        order_id: Optional[int] = None,
        result_status: Optional[str] = None,
        is_compatible: Optional[bool] = None,
    ) -> List[CrossmatchResult]:
        query = db.query(CrossmatchResult)
        if order_id:
            query = query.filter(CrossmatchResult.order_id == order_id)
        if result_status:
            query = query.filter(CrossmatchResult.result_status == result_status)
        if is_compatible is not None:
            query = query.filter(CrossmatchResult.is_compatible == is_compatible)
        return query.order_by(CrossmatchResult.created_at.desc()).offset(skip).limit(limit).all()

    @staticmethod
    def update_result(db: Session, result_id: int, result_in: CrossmatchResultUpdate) -> Optional[CrossmatchResult]:
        result = CrossmatchResultService.get_result(db, result_id)
        if not result or result.result_status != CrossmatchResultStatus.PENDING.value:
            return None
        update_data = result_in.model_dump(exclude_unset=True)
        for field, value in update_data.items():
            setattr(result, field, value)
        db.commit()
        db.refresh(result)
        return result

    @staticmethod
    def complete_result(db: Session, result_id: int, request: CrossmatchCompleteRequest) -> Optional[CrossmatchResult]:
        result = CrossmatchResultService.get_result(db, result_id)
        if not result or result.result_status != CrossmatchResultStatus.PENDING.value:
            return None

        result.complete(request.result_status, request.is_compatible, request.reviewed_by)
        if request.incompatibility_reason:
            result.incompatibility_reason = request.incompatibility_reason
        if request.antibody_identified:
            result.antibody_identified = request.antibody_identified
        if request.notes:
            result.notes = (result.notes or "") + f"\n{request.notes}"

        db.commit()
        db.refresh(result)

        CrossmatchResultService._check_order_completion(db, result.order_id)

        return result

    @staticmethod
    def _check_order_completion(db: Session, order_id: int):
        order = OrderService.get_order(db, order_id)
        if not order:
            return

        results = CrossmatchResultService.get_results(db, order_id=order_id)
        if not results:
            return

        summary = CrossmatchResultService.get_crossmatch_summary(db, order_id)

        if summary.all_compatible:
            OrderService.update_order_status(
                db, order_id,
                OrderStatus.CROSSMATCH_COMPLETED.value,
                "SYSTEM",
                "所有配血结果相合"
            )
            OrderService.update_order_status(
                db, order_id,
                OrderStatus.READY_TO_ISSUE.value,
                "SYSTEM",
                "可以发血"
            )
        elif summary.incompatible_units > 0 and summary.pending_units == 0:
            OrderService.update_order_status(
                db, order_id,
                OrderStatus.CROSSMATCH_COMPLETED.value,
                "SYSTEM",
                f"存在{summary.incompatible_units}袋不相合，需重新分配"
            )

    @staticmethod
    def get_crossmatch_summary(db: Session, order_id: int) -> CrossmatchSummary:
        results = CrossmatchResultService.get_results(db, order_id=order_id)

        total = len(results)
        compatible = sum(1 for r in results if r.is_compatible and r.result_status == CrossmatchResultStatus.COMPATIBLE.value)
        incompatible = sum(1 for r in results if not r.is_compatible and r.result_status == CrossmatchResultStatus.INCOMPATIBLE.value)
        pending = sum(1 for r in results if r.result_status == CrossmatchResultStatus.PENDING.value)

        order = OrderService.get_order(db, order_id)
        required_units = len(order.reserved_units) if order else total

        all_compatible = (compatible >= required_units) and pending == 0
        can_issue = all_compatible and order.status in [
            OrderStatus.CROSSMATCH_COMPLETED.value,
            OrderStatus.READY_TO_ISSUE.value,
        ]

        return CrossmatchSummary(
            order_id=order_id,
            total_units=total,
            compatible_units=compatible,
            incompatible_units=incompatible,
            pending_units=pending,
            all_compatible=all_compatible,
            can_issue=can_issue,
        )

    @staticmethod
    def check_issue_eligibility(db: Session, order_id: int) -> dict:
        order = OrderService.get_order(db, order_id)
        if not order:
            return {"eligible": False, "reason": "订单不存在"}

        if order.status == OrderStatus.CANCELLED.value:
            return {"eligible": False, "reason": "订单已取消"}
        if order.status == OrderStatus.REJECTED.value:
            return {"eligible": False, "reason": "订单已拒绝"}

        if order.status not in [
            OrderStatus.CROSSMATCH_COMPLETED.value,
            OrderStatus.READY_TO_ISSUE.value,
        ]:
            return {
                "eligible": False,
                "reason": f"配血未完成，当前状态: {order.status}",
                "required_status": ["CROSSMATCH_COMPLETED", "READY_TO_ISSUE"],
            }

        summary = CrossmatchResultService.get_crossmatch_summary(db, order_id)

        if summary.pending_units > 0:
            return {
                "eligible": False,
                "reason": f"还有{summary.pending_units}袋配血未完成",
                "pending_units": summary.pending_units,
            }

        if not summary.all_compatible:
            return {
                "eligible": False,
                "reason": f"存在{summary.incompatible_units}袋配血不相合",
                "incompatible_units": summary.incompatible_units,
            }

        return {"eligible": True, "reason": None, "summary": summary.model_dump()}

    @staticmethod
    def hold_result(db: Session, result_id: int, reason: str, held_by: str) -> Optional[CrossmatchResult]:
        result = CrossmatchResultService.get_result(db, result_id)
        if not result:
            return None
        result.is_hold = True
        result.hold_reason = reason
        result.notes = (result.notes or "") + f"\n占位: {held_by} - {reason}"
        db.commit()
        db.refresh(result)
        return result

    @staticmethod
    def release_hold(db: Session, result_id: int, released_by: str) -> Optional[CrossmatchResult]:
        result = CrossmatchResultService.get_result(db, result_id)
        if not result:
            return None
        result.is_hold = False
        result.notes = (result.notes or "") + f"\n解除占位: {released_by}"
        db.commit()
        db.refresh(result)
        return result

    @staticmethod
    def process_expired_results(db: Session) -> int:
        expired_results = db.query(CrossmatchResult).filter(
            and_(
                CrossmatchResult.result_status.in_([
                    CrossmatchResultStatus.PENDING.value,
                    CrossmatchResultStatus.COMPATIBLE.value,
                ]),
                CrossmatchResult.expires_at < datetime.utcnow(),
            )
        ).all()
        for result in expired_results:
            result.result_status = CrossmatchResultStatus.PENDING.value
            result.expires_at = CrossmatchResult.calculate_expiration()
            result.notes = (result.notes or "") + "\n配血结果过期，需重新配血"
        db.commit()
        return len(expired_results)

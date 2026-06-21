from typing import List, Optional
from datetime import datetime
from sqlalchemy.orm import Session
from sqlalchemy import and_

from blood_dispatch_module.models import (
    BloodDispatch,
    BedsideCheck,
    BloodReturn,
    DispatchAuditLog,
    DispatchStatus,
    BedsideCheckStatus,
)
from blood_dispatch_module.schemas import (
    BloodDispatchCreate,
    BloodDispatchUpdate,
    BedsideCheckCreate,
    BedsideCheckUpdate,
    BloodReturnCreate,
    BloodReturnUpdate,
    DispatchIssueValidation,
)
from blood_order_module.services import CrossmatchResultService
from blood_inventory_module.models import InventoryStatus
from blood_inventory_module.services import BloodUnitService


class DispatchService:
    @staticmethod
    def create_dispatch(db: Session, dispatch_in: BloodDispatchCreate) -> Optional[BloodDispatch]:
        eligibility = CrossmatchResultService.check_issue_eligibility(db, dispatch_in.order_id)
        if not eligibility["eligible"]:
            return None

        dispatch = BloodDispatch(**dispatch_in.model_dump())
        dispatch.status = DispatchStatus.PENDING.value
        db.add(dispatch)

        audit_log = DispatchAuditLog(
            dispatch_id=dispatch.id,
            old_status=None,
            new_status=DispatchStatus.PENDING.value,
            action="创建发血记录",
            performed_by="SYSTEM",
        )
        db.add(audit_log)

        db.commit()
        db.refresh(dispatch)
        return dispatch

    @staticmethod
    def get_dispatch(db: Session, dispatch_id: int) -> Optional[BloodDispatch]:
        return db.query(BloodDispatch).filter(BloodDispatch.id == dispatch_id).first()

    @staticmethod
    def get_dispatches(
        db: Session,
        skip: int = 0,
        limit: int = 100,
        status: Optional[str] = None,
        order_id: Optional[int] = None,
        blood_unit_id: Optional[int] = None,
    ) -> List[BloodDispatch]:
        query = db.query(BloodDispatch)
        if status:
            query = query.filter(BloodDispatch.status == status)
        if order_id:
            query = query.filter(BloodDispatch.order_id == order_id)
        if blood_unit_id:
            query = query.filter(BloodDispatch.blood_unit_id == blood_unit_id)
        return query.order_by(BloodDispatch.created_at.desc()).offset(skip).limit(limit).all()

    @staticmethod
    def validate_dispatch(db: Session, dispatch_id: int) -> DispatchIssueValidation:
        dispatch = DispatchService.get_dispatch(db, dispatch_id)
        if not dispatch:
            return DispatchIssueValidation(
                can_issue=False,
                reason="发血记录不存在",
                validations={}
            )

        validations = {}
        all_passed = True

        eligibility = CrossmatchResultService.check_issue_eligibility(db, dispatch.order_id)
        validations["crossmatch_completed"] = eligibility["eligible"]
        if not eligibility["eligible"]:
            all_passed = False

        if dispatch.crossmatch_result:
            validations["crossmatch_result_valid"] = dispatch.crossmatch_result.is_compatible
            validations["crossmatch_result_not_expired"] = not dispatch.crossmatch_result.is_expired
            if not dispatch.crossmatch_result.is_compatible or dispatch.crossmatch_result.is_expired:
                all_passed = False
        else:
            validations["crossmatch_result_valid"] = False
            all_passed = False

        if dispatch.blood_unit:
            validations["unit_available"] = dispatch.blood_unit.status in [
                InventoryStatus.RESERVED.value,
                InventoryStatus.ALLOCATED.value,
            ]
            validations["unit_not_expired"] = not dispatch.blood_unit.is_expired
            validations["unit_temperature_ok"] = dispatch.blood_unit.is_temperature_normal
            if not validations["unit_available"] or validations["unit_not_expired"] or validations["unit_temperature_ok"]:
                if not (validations["unit_available"] and validations["unit_not_expired"] and validations["unit_temperature_ok"]):
                    all_passed = False
        else:
            validations["unit_available"] = False
            all_passed = False

        return DispatchIssueValidation(
            can_issue=all_passed,
            reason=None if all_passed else "发血校验未通过",
            validations=validations
        )

    @staticmethod
    def scan_dispatch(db: Session, dispatch_id: int, scanned_by: str, unit_number: str) -> Optional[BloodDispatch]:
        dispatch = DispatchService.get_dispatch(db, dispatch_id)
        if not dispatch or dispatch.status != DispatchStatus.PENDING.value:
            return None

        if dispatch.blood_unit.unit_number != unit_number:
            return None

        old_status = dispatch.status
        dispatch.scan(scanned_by)

        audit_log = DispatchAuditLog(
            dispatch_id=dispatch.id,
            old_status=old_status,
            new_status=DispatchStatus.SCANNING.value,
            action="扫码",
            performed_by=scanned_by,
            notes=f"扫码血液单元: {unit_number}",
        )
        db.add(audit_log)

        db.commit()
        db.refresh(dispatch)
        return dispatch

    @staticmethod
    def verify_dispatch(db: Session, dispatch_id: int, verified_by: str) -> Optional[BloodDispatch]:
        dispatch = DispatchService.get_dispatch(db, dispatch_id)
        if not dispatch or dispatch.status != DispatchStatus.SCANNING.value:
            return None

        validation = DispatchService.validate_dispatch(db, dispatch_id)
        if not validation.can_issue:
            return None

        old_status = dispatch.status
        dispatch.verify(verified_by)

        audit_log = DispatchAuditLog(
            dispatch_id=dispatch.id,
            old_status=old_status,
            new_status=DispatchStatus.VERIFIED.value,
            action="发血校验通过",
            performed_by=verified_by,
        )
        db.add(audit_log)

        db.commit()
        db.refresh(dispatch)
        return dispatch

    @staticmethod
    def issue_dispatch(db: Session, dispatch_id: int, issued_by: str, courier: str = None) -> Optional[BloodDispatch]:
        dispatch = DispatchService.get_dispatch(db, dispatch_id)
        if not dispatch or not dispatch.can_issue:
            return None

        old_status = dispatch.status
        dispatch.issue(issued_by)
        dispatch.dispatched_at = datetime.utcnow()
        if courier:
            dispatch.courier = courier

        if dispatch.blood_unit:
            dispatch.blood_unit.issue()
            dispatch.blood_unit.notes = (dispatch.blood_unit.notes or "") + f"\n发血: {dispatch.dispatch_number}"

        order = dispatch.order
        if order:
            order.issued_quantity_ml += dispatch.issued_quantity_ml
            if order.remaining_quantity_ml <= 0:
                order.status = DispatchStatus.ISSUED.value
            else:
                order.status = "PARTIALLY_ISSUED"

        audit_log = DispatchAuditLog(
            dispatch_id=dispatch.id,
            old_status=old_status,
            new_status=DispatchStatus.ISSUED.value,
            action="发血出库",
            performed_by=issued_by,
            notes=f"快递员: {courier}" if courier else None,
        )
        db.add(audit_log)

        db.commit()
        db.refresh(dispatch)
        return dispatch

    @staticmethod
    def deliver_dispatch(
        db: Session,
        dispatch_id: int,
        delivered_to: str,
        received_by: str,
        courier: str = None,
    ) -> Optional[BloodDispatch]:
        dispatch = DispatchService.get_dispatch(db, dispatch_id)
        if not dispatch or dispatch.status not in [
            DispatchStatus.ISSUED.value,
            DispatchStatus.IN_TRANSIT.value,
        ]:
            return None

        old_status = dispatch.status
        dispatch.deliver(delivered_to, received_by, courier)

        audit_log = DispatchAuditLog(
            dispatch_id=dispatch.id,
            old_status=old_status,
            new_status=DispatchStatus.DELIVERED.value,
            action="送达科室",
            performed_by=received_by,
            notes=f"送达: {delivered_to}, 接收人: {received_by}",
        )
        db.add(audit_log)

        db.commit()
        db.refresh(dispatch)
        return dispatch

    @staticmethod
    def start_transfusion(db: Session, dispatch_id: int, started_by: str) -> Optional[BloodDispatch]:
        dispatch = DispatchService.get_dispatch(db, dispatch_id)
        if not dispatch or dispatch.status not in [
            DispatchStatus.DELIVERED.value,
            DispatchStatus.BEDSIDE_CHECKED.value,
        ]:
            return None

        old_status = dispatch.status
        dispatch.start_transfusion(started_by)

        audit_log = DispatchAuditLog(
            dispatch_id=dispatch.id,
            old_status=old_status,
            new_status=DispatchStatus.TRANSFUSION_STARTED.value,
            action="开始输血",
            performed_by=started_by,
        )
        db.add(audit_log)

        db.commit()
        db.refresh(dispatch)
        return dispatch

    @staticmethod
    def complete_transfusion(
        db: Session,
        dispatch_id: int,
        completed_by: str,
        volume_transfused_ml: float,
    ) -> Optional[BloodDispatch]:
        dispatch = DispatchService.get_dispatch(db, dispatch_id)
        if not dispatch or dispatch.status != DispatchStatus.TRANSFUSION_STARTED.value:
            return None

        old_status = dispatch.status
        dispatch.complete_transfusion(completed_by, volume_transfused_ml)

        order = dispatch.order
        if order:
            if order.remaining_quantity_ml <= 0:
                order.status = DispatchStatus.TRANSFUSION_COMPLETED.value

        audit_log = DispatchAuditLog(
            dispatch_id=dispatch.id,
            old_status=old_status,
            new_status=DispatchStatus.TRANSFUSION_COMPLETED.value,
            action="输血完成",
            performed_by=completed_by,
            notes=f"输血量: {volume_transfused_ml}ml",
        )
        db.add(audit_log)

        db.commit()
        db.refresh(dispatch)
        return dispatch


class BedsideCheckService:
    @staticmethod
    def create_check(db: Session, check_in: BedsideCheckCreate) -> BedsideCheck:
        check = BedsideCheck(**check_in.model_dump())
        check.status = BedsideCheckStatus.PENDING.value
        db.add(check)
        db.commit()
        db.refresh(check)
        return check

    @staticmethod
    def get_check(db: Session, check_id: int) -> Optional[BedsideCheck]:
        return db.query(BedsideCheck).filter(BedsideCheck.id == check_id).first()

    @staticmethod
    def get_checks(
        db: Session,
        skip: int = 0,
        limit: int = 100,
        dispatch_id: Optional[int] = None,
        status: Optional[str] = None,
    ) -> List[BedsideCheck]:
        query = db.query(BedsideCheck)
        if dispatch_id:
            query = query.filter(BedsideCheck.dispatch_id == dispatch_id)
        if status:
            query = query.filter(BedsideCheck.status == status)
        return query.order_by(BedsideCheck.created_at.desc()).offset(skip).limit(limit).all()

    @staticmethod
    def start_check(
        db: Session,
        check_id: int,
        checked_by: str,
        verification_method: str = "SCAN",
    ) -> Optional[BedsideCheck]:
        check = BedsideCheckService.get_check(db, check_id)
        if not check or check.status != BedsideCheckStatus.PENDING.value:
            return None
        if check.is_hold:
            return None

        check.start_check(checked_by, verification_method)
        db.commit()
        db.refresh(check)
        return check

    @staticmethod
    def update_check(
        db: Session,
        check_id: int,
        check_in: BedsideCheckUpdate,
    ) -> Optional[BedsideCheck]:
        check = BedsideCheckService.get_check(db, check_id)
        if not check or check.status != BedsideCheckStatus.IN_PROGRESS.value:
            return None

        update_data = check_in.model_dump(exclude_unset=True)
        for field, value in update_data.items():
            setattr(check, field, value)

        db.commit()
        db.refresh(check)
        return check

    @staticmethod
    def complete_check(
        db: Session,
        check_id: int,
        second_checker: str = None,
    ) -> Optional[BedsideCheck]:
        check = BedsideCheckService.get_check(db, check_id)
        if not check or check.status != BedsideCheckStatus.IN_PROGRESS.value:
            return None

        check.complete_check(second_checker)

        if check.all_verified:
            dispatch = check.dispatch
            if dispatch:
                dispatch.status = DispatchStatus.BEDSIDE_CHECKED.value
                dispatch.bedside_checked_by = check.checked_by
                dispatch.bedside_checked_at = datetime.utcnow()

        db.commit()
        db.refresh(check)
        return check

    @staticmethod
    def hold_check(db: Session, check_id: int, reason: str) -> Optional[BedsideCheck]:
        check = BedsideCheckService.get_check(db, check_id)
        if not check:
            return None
        check.hold_check(reason)
        db.commit()
        db.refresh(check)
        return check

    @staticmethod
    def release_hold(db: Session, check_id: int) -> Optional[BedsideCheck]:
        check = BedsideCheckService.get_check(db, check_id)
        if not check:
            return None
        check.release_hold()
        db.commit()
        db.refresh(check)
        return check

    @staticmethod
    def process_timeout_checks(db: Session) -> int:
        checks = db.query(BedsideCheck).filter(
            and_(
                BedsideCheck.status == BedsideCheckStatus.IN_PROGRESS.value,
                BedsideCheck.is_hold == False,
            )
        ).all()

        count = 0
        for check in checks:
            if check.is_timeout:
                check.status = BedsideCheckStatus.TIMEOUT.value
                check.failure_reason = "核对超时（超过30分钟）"
                count += 1

        db.commit()
        return count


class ReturnService:
    @staticmethod
    def create_return(db: Session, return_in: BloodReturnCreate) -> Optional[BloodReturn]:
        dispatch = DispatchService.get_dispatch(db, return_in.dispatch_id)
        if not dispatch or not dispatch.is_issued:
            return None

        blood_return = BloodReturn(**return_in.model_dump())
        blood_return.status = "PENDING"
        blood_return.received_at = datetime.utcnow()
        db.add(blood_return)

        if dispatch.blood_unit:
            dispatch.blood_unit.status = "RETURNED"
            dispatch.blood_unit.notes = (dispatch.blood_unit.notes or "") + \
                f"\n退库: {return_in.return_number}, 原因: {return_in.return_reason}"

        if blood_return.returned_quantity_ml >= dispatch.issued_quantity_ml:
            dispatch.status = DispatchStatus.FULL_RETURN.value
            dispatch.order.status = DispatchStatus.FULL_RETURN.value
        else:
            dispatch.status = DispatchStatus.PARTIAL_RETURN.value

        dispatch.order.issued_quantity_ml -= blood_return.returned_quantity_ml

        db.commit()
        db.refresh(blood_return)
        return blood_return

    @staticmethod
    def get_return(db: Session, return_id: int) -> Optional[BloodReturn]:
        return db.query(BloodReturn).filter(BloodReturn.id == return_id).first()

    @staticmethod
    def get_returns(
        db: Session,
        skip: int = 0,
        limit: int = 100,
        status: Optional[str] = None,
        return_reason: Optional[str] = None,
        dispatch_id: Optional[int] = None,
    ) -> List[BloodReturn]:
        query = db.query(BloodReturn)
        if status:
            query = query.filter(BloodReturn.status == status)
        if return_reason:
            query = query.filter(BloodReturn.return_reason == return_reason)
        if dispatch_id:
            query = query.filter(BloodReturn.dispatch_id == dispatch_id)
        return query.order_by(BloodReturn.created_at.desc()).offset(skip).limit(limit).all()

    @staticmethod
    def process_restock_decision(
        db: Session,
        return_id: int,
        decision: str,
        decided_by: str,
        disposal_reason: str = None,
    ) -> Optional[BloodReturn]:
        blood_return = ReturnService.get_return(db, return_id)
        if not blood_return or blood_return.status != "PENDING":
            return None

        blood_return.decide_restock(decision, decided_by, disposal_reason)

        if decision == "RESTOCK" and blood_return.can_restock:
            if blood_return.blood_unit:
                blood_return.blood_unit.release_reservation()
                blood_return.blood_unit.status = InventoryStatus.AVAILABLE.value
                blood_return.blood_unit.notes = (blood_return.blood_unit.notes or "") + \
                    f"\n重新入库: {decision}"
        elif decision == "DISCARD":
            if blood_return.blood_unit:
                blood_return.blood_unit.status = InventoryStatus.DISCARDED.value
                reason = disposal_reason or f"退库报废: {blood_return.return_reason}"
                blood_return.blood_unit.notes = (blood_return.blood_unit.notes or "") + f"\n{reason}"

        db.commit()
        db.refresh(blood_return)
        return blood_return

    @staticmethod
    def get_pending_returns(db: Session) -> List[BloodReturn]:
        return db.query(BloodReturn).filter(
            BloodReturn.status == "PENDING"
        ).order_by(BloodReturn.returned_at.asc()).all()

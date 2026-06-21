from typing import List, Optional, Dict
from datetime import datetime
from sqlalchemy.orm import Session
from sqlalchemy import and_, or_, func

from blood_allocation_module.models import (
    RareBloodDonor,
    RareBloodRegistration,
    BloodAllocationRequest,
    BloodAllocation,
    AllocationStatus,
)
from blood_allocation_module.schemas import (
    RareBloodDonorCreate,
    RareBloodDonorUpdate,
    RareBloodRegistrationCreate,
    BloodAllocationRequestCreate,
    BloodAllocationRequestUpdate,
    BloodAllocationCreate,
    RareBloodTypeMatch,
)


class RareBloodDonorService:
    @staticmethod
    def create_donor(db: Session, donor_in: RareBloodDonorCreate) -> RareBloodDonor:
        donor = RareBloodDonor(**donor_in.model_dump())
        db.add(donor)
        db.commit()
        db.refresh(donor)
        return donor

    @staticmethod
    def get_donor(db: Session, donor_id: int) -> Optional[RareBloodDonor]:
        return db.query(RareBloodDonor).filter(RareBloodDonor.id == donor_id).first()

    @staticmethod
    def get_donors(
        db: Session,
        skip: int = 0,
        limit: int = 100,
        rare_blood_type: Optional[str] = None,
        abo_type: Optional[str] = None,
        rh_type: Optional[str] = None,
        is_available: Optional[bool] = None,
    ) -> List[RareBloodDonor]:
        query = db.query(RareBloodDonor)
        if rare_blood_type:
            query = query.filter(RareBloodDonor.rare_blood_type == rare_blood_type)
        if abo_type:
            query = query.filter(RareBloodDonor.abo_type == abo_type)
        if rh_type:
            query = query.filter(RareBloodDonor.rh_type == rh_type)
        if is_available is not None:
            query = query.filter(RareBloodDonor.is_available == is_available)
        return query.order_by(RareBloodDonor.created_at.desc()).offset(skip).limit(limit).all()

    @staticmethod
    def update_donor(db: Session, donor_id: int, donor_in: RareBloodDonorUpdate) -> Optional[RareBloodDonor]:
        donor = RareBloodDonorService.get_donor(db, donor_id)
        if not donor:
            return None
        update_data = donor_in.model_dump(exclude_unset=True)
        for field, value in update_data.items():
            setattr(donor, field, value)
        db.commit()
        db.refresh(donor)
        return donor

    @staticmethod
    def record_donation(db: Session, donor_id: int, volume_ml: float) -> Optional[RareBloodDonor]:
        donor = RareBloodDonorService.get_donor(db, donor_id)
        if not donor:
            return None
        donor.record_donation(volume_ml)
        db.commit()
        db.refresh(donor)
        return donor

    @staticmethod
    def find_matching_donors(
        db: Session,
        abo_type: str,
        rh_type: str,
        rare_blood_type: Optional[str] = None,
        specific_antibodies: Optional[str] = None,
    ) -> List[RareBloodTypeMatch]:
        query = db.query(RareBloodDonor).filter(
            and_(
                RareBloodDonor.abo_type == abo_type,
                RareBloodDonor.rh_type == rh_type,
                RareBloodDonor.is_active == True,
            )
        )

        if rare_blood_type:
            query = query.filter(RareBloodDonor.rare_blood_type == rare_blood_type)

        donors = query.all()
        matches = []

        for donor in donors:
            score = 100
            if rare_blood_type and donor.rare_blood_type == rare_blood_type:
                score += 50
            if donor.antibody_screening_result == "NEGATIVE":
                score += 20
            if donor.is_available and not donor.is_deferred:
                score += 30
            elif donor.is_deferred:
                score -= 50

            matches.append(RareBloodTypeMatch(
                donor_id=donor.id,
                donor_name=donor.donor_name,
                abo_type=donor.abo_type,
                rh_type=donor.rh_type,
                rare_blood_type=donor.rare_blood_type,
                is_available=donor.is_available,
                is_deferred=donor.is_deferred,
                match_score=score,
            ))

        matches.sort(key=lambda x: x.match_score, reverse=True)
        return matches

    @staticmethod
    def get_statistics(db: Session) -> Dict:
        total = db.query(func.count(RareBloodDonor.id)).scalar()
        available = db.query(func.count(RareBloodDonor.id)).filter(
            and_(RareBloodDonor.is_available == True, RareBloodDonor.is_active == True)
        ).scalar()

        by_type = db.query(
            RareBloodDonor.rare_blood_type,
            func.count(RareBloodDonor.id).label("count")
        ).group_by(RareBloodDonor.rare_blood_type).all()

        by_abo = db.query(
            RareBloodDonor.abo_type,
            func.count(RareBloodDonor.id).label("count")
        ).group_by(RareBloodDonor.abo_type).all()

        return {
            "total_donors": total,
            "available_donors": available,
            "by_rare_blood_type": {row[0]: row[1] for row in by_type},
            "by_abo_type": {row[0]: row[1] for row in by_abo},
        }


class RareBloodRegistrationService:
    @staticmethod
    def create_registration(db: Session, reg_in: RareBloodRegistrationCreate) -> RareBloodRegistration:
        registration = RareBloodRegistration(**reg_in.model_dump())
        db.add(registration)
        db.commit()
        db.refresh(registration)
        return registration

    @staticmethod
    def get_registration(db: Session, reg_id: int) -> Optional[RareBloodRegistration]:
        return db.query(RareBloodRegistration).filter(RareBloodRegistration.id == reg_id).first()

    @staticmethod
    def get_registrations(
        db: Session,
        skip: int = 0,
        limit: int = 100,
        donor_id: Optional[int] = None,
        rare_blood_type: Optional[str] = None,
        is_verified: Optional[bool] = None,
    ) -> List[RareBloodRegistration]:
        query = db.query(RareBloodRegistration)
        if donor_id:
            query = query.filter(RareBloodRegistration.donor_id == donor_id)
        if rare_blood_type:
            query = query.filter(RareBloodRegistration.rare_blood_type == rare_blood_type)
        if is_verified is not None:
            query = query.filter(RareBloodRegistration.is_verified == is_verified)
        return query.order_by(RareBloodRegistration.registration_date.desc()).offset(skip).limit(limit).all()

    @staticmethod
    def verify_registration(db: Session, reg_id: int, verified_by: str) -> Optional[RareBloodRegistration]:
        registration = RareBloodRegistrationService.get_registration(db, reg_id)
        if not registration:
            return None
        registration.verify(verified_by)
        db.commit()
        db.refresh(registration)
        return registration


class AllocationRequestService:
    @staticmethod
    def create_request(db: Session, request_in: BloodAllocationRequestCreate) -> BloodAllocationRequest:
        request = BloodAllocationRequest(**request_in.model_dump())
        request.status = AllocationStatus.PENDING.value
        request.calculate_priority()
        db.add(request)
        db.commit()
        db.refresh(request)
        return request

    @staticmethod
    def get_request(db: Session, request_id: int) -> Optional[BloodAllocationRequest]:
        return db.query(BloodAllocationRequest).filter(BloodAllocationRequest.id == request_id).first()

    @staticmethod
    def get_requests(
        db: Session,
        skip: int = 0,
        limit: int = 100,
        status: Optional[str] = None,
        urgency: Optional[str] = None,
        rare_blood_type: Optional[str] = None,
    ) -> List[BloodAllocationRequest]:
        query = db.query(BloodAllocationRequest)
        if status:
            query = query.filter(BloodAllocationRequest.status == status)
        if urgency:
            query = query.filter(BloodAllocationRequest.urgency == urgency)
        if rare_blood_type:
            query = query.filter(BloodAllocationRequest.rare_blood_type == rare_blood_type)
        return query.order_by(
            BloodAllocationRequest.priority_score.desc().nullslast(),
            BloodAllocationRequest.requested_at.desc(),
        ).offset(skip).limit(limit).all()

    @staticmethod
    def approve_request(
        db: Session,
        request_id: int,
        approved_by: str,
        notes: Optional[str] = None,
    ) -> Optional[BloodAllocationRequest]:
        request = AllocationRequestService.get_request(db, request_id)
        if not request or request.status != AllocationStatus.PENDING.value:
            return None
        request.approve(approved_by, notes)
        db.commit()
        db.refresh(request)
        return request

    @staticmethod
    def reject_request(
        db: Session,
        request_id: int,
        approved_by: str,
        reason: str,
    ) -> Optional[BloodAllocationRequest]:
        request = AllocationRequestService.get_request(db, request_id)
        if not request or request.status != AllocationStatus.PENDING.value:
            return None
        request.reject(approved_by, reason)
        db.commit()
        db.refresh(request)
        return request

    @staticmethod
    def get_pending_requests(db: Session) -> List[BloodAllocationRequest]:
        return db.query(BloodAllocationRequest).filter(
            BloodAllocationRequest.status == AllocationStatus.PENDING.value
        ).order_by(
            BloodAllocationRequest.priority_score.desc().nullslast(),
            BloodAllocationRequest.requested_at.asc(),
        ).all()


class BloodAllocationService:
    @staticmethod
    def create_allocation(db: Session, alloc_in: BloodAllocationCreate) -> BloodAllocation:
        allocation = BloodAllocation(**alloc_in.model_dump())
        allocation.status = AllocationStatus.PENDING.value
        db.add(allocation)
        db.commit()
        db.refresh(allocation)
        return allocation

    @staticmethod
    def get_allocation(db: Session, alloc_id: int) -> Optional[BloodAllocation]:
        return db.query(BloodAllocation).filter(BloodAllocation.id == alloc_id).first()

    @staticmethod
    def get_allocations(
        db: Session,
        skip: int = 0,
        limit: int = 100,
        status: Optional[str] = None,
        request_id: Optional[int] = None,
        to_hospital: Optional[str] = None,
    ) -> List[BloodAllocation]:
        query = db.query(BloodAllocation)
        if status:
            query = query.filter(BloodAllocation.status == status)
        if request_id:
            query = query.filter(BloodAllocation.request_id == request_id)
        if to_hospital:
            query = query.filter(BloodAllocation.to_hospital == to_hospital)
        return query.order_by(BloodAllocation.created_at.desc()).offset(skip).limit(limit).all()

    @staticmethod
    def dispatch_allocation(
        db: Session,
        alloc_id: int,
        transport_method: str,
        courier: str,
        tracking_number: Optional[str] = None,
    ) -> Optional[BloodAllocation]:
        allocation = BloodAllocationService.get_allocation(db, alloc_id)
        if not allocation or allocation.status != AllocationStatus.APPROVED.value:
            return None
        allocation.dispatch(transport_method, courier, tracking_number)
        db.commit()
        db.refresh(allocation)
        return allocation

    @staticmethod
    def deliver_allocation(
        db: Session,
        alloc_id: int,
        received_by: str,
        temperature_on_arrival: float,
        is_accepted: bool = True,
        rejection_reason: Optional[str] = None,
    ) -> Optional[BloodAllocation]:
        allocation = BloodAllocationService.get_allocation(db, alloc_id)
        if not allocation or allocation.status != AllocationStatus.IN_TRANSIT.value:
            return None
        allocation.deliver(received_by, temperature_on_arrival, is_accepted, rejection_reason)
        db.commit()
        db.refresh(allocation)
        return allocation

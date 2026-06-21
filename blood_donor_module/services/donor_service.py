from typing import List, Optional
from datetime import datetime
from sqlalchemy.orm import Session
from sqlalchemy import and_

from blood_donor_module.models import (
    BloodDonor,
    BloodCollection,
    DonorTestRecord,
    CollectionTestRecord,
    CollectionStatus,
    TestResult,
)
from blood_donor_module.schemas import (
    BloodDonorCreate,
    BloodDonorUpdate,
    BloodCollectionCreate,
    BloodCollectionUpdate,
    DonorTestRecordCreate,
    DonorTestRecordUpdate,
    CollectionTestRecordCreate,
    CollectionTestRecordUpdate,
)


MANDATORY_TESTS = [
    "乙肝表面抗原(HBsAg)",
    "丙肝抗体(Anti-HCV)",
    "艾滋病毒抗体(Anti-HIV)",
    "梅毒螺旋体抗体(Anti-TP)",
    "谷丙转氨酶(ALT)",
]


class DonorService:
    @staticmethod
    def create_donor(db: Session, donor_in: BloodDonorCreate) -> BloodDonor:
        donor = BloodDonor(**donor_in.model_dump())
        db.add(donor)
        db.commit()
        db.refresh(donor)
        return donor

    @staticmethod
    def get_donor(db: Session, donor_id: int) -> Optional[BloodDonor]:
        return db.query(BloodDonor).filter(BloodDonor.id == donor_id).first()

    @staticmethod
    def get_donor_by_id_card(db: Session, id_card: str) -> Optional[BloodDonor]:
        return db.query(BloodDonor).filter(BloodDonor.id_card == id_card).first()

    @staticmethod
    def get_donors(db: Session, skip: int = 0, limit: int = 100, status: Optional[str] = None) -> List[BloodDonor]:
        query = db.query(BloodDonor)
        if status:
            query = query.filter(BloodDonor.status == status)
        return query.offset(skip).limit(limit).all()

    @staticmethod
    def update_donor(db: Session, donor_id: int, donor_in: BloodDonorUpdate) -> Optional[BloodDonor]:
        donor = DonorService.get_donor(db, donor_id)
        if not donor:
            return None
        update_data = donor_in.model_dump(exclude_unset=True)
        for field, value in update_data.items():
            setattr(donor, field, value)
        db.commit()
        db.refresh(donor)
        return donor

    @staticmethod
    def check_donor_eligibility(db: Session, donor_id: int) -> dict:
        donor = DonorService.get_donor(db, donor_id)
        if not donor:
            return {"eligible": False, "reason": "献血者不存在"}
        if not donor.is_eligible_for_donation:
            reason = []
            if donor.status != "ACTIVE":
                reason.append(f"献血者状态: {donor.status}")
            if donor.deferral_end_date and donor.deferral_end_date > datetime.utcnow().date():
                reason.append(f"延期至: {donor.deferral_end_date}")
            if donor.last_donation_date:
                days_since = (datetime.utcnow().date() - donor.last_donation_date).days
                if days_since < 180:
                    reason.append(f"距上次献血仅{days_since}天，未满180天")
            return {"eligible": False, "reason": "; ".join(reason)}
        return {"eligible": True, "reason": None}


class CollectionService:
    @staticmethod
    def create_collection(db: Session, collection_in: BloodCollectionCreate) -> BloodCollection:
        collection = BloodCollection(**collection_in.model_dump())
        collection.status = CollectionStatus.COLLECTED.value
        collection.start_quarantine()
        db.add(collection)

        donor = db.query(BloodDonor).filter(BloodDonor.id == collection_in.donor_id).first()
        if donor:
            donor.last_donation_date = datetime.utcnow().date()
            donor.total_donation_count += 1

        for test_name in MANDATORY_TESTS:
            test_record = CollectionTestRecord(
                test_name=test_name,
                tester="SYSTEM",
                is_mandatory=True,
                collection_id=collection.id,
                result=TestResult.PENDING.value,
            )
            db.add(test_record)

        db.commit()
        db.refresh(collection)
        return collection

    @staticmethod
    def get_collection(db: Session, collection_id: int) -> Optional[BloodCollection]:
        return db.query(BloodCollection).filter(BloodCollection.id == collection_id).first()

    @staticmethod
    def get_collections(
        db: Session,
        skip: int = 0,
        limit: int = 100,
        status: Optional[str] = None,
        batch_number: Optional[str] = None,
        donor_id: Optional[int] = None,
    ) -> List[BloodCollection]:
        query = db.query(BloodCollection)
        if status:
            query = query.filter(BloodCollection.status == status)
        if batch_number:
            query = query.filter(BloodCollection.batch_number == batch_number)
        if donor_id:
            query = query.filter(BloodCollection.donor_id == donor_id)
        return query.order_by(BloodCollection.collection_date.desc()).offset(skip).limit(limit).all()

    @staticmethod
    def update_collection(db: Session, collection_id: int, collection_in: BloodCollectionUpdate) -> Optional[BloodCollection]:
        collection = CollectionService.get_collection(db, collection_id)
        if not collection:
            return None
        update_data = collection_in.model_dump(exclude_unset=True)
        for field, value in update_data.items():
            setattr(collection, field, value)
        db.commit()
        db.refresh(collection)
        return collection

    @staticmethod
    def release_from_quarantine(db: Session, collection_id: int, released_by: str, notes: Optional[str] = None) -> Optional[BloodCollection]:
        collection = CollectionService.get_collection(db, collection_id)
        if not collection:
            return None
        if not collection.can_release_from_quarantine:
            return None
        collection.status = CollectionStatus.TESTING.value
        if notes:
            collection.notes = (collection.notes or "") + f"\n检疫释放: {released_by} - {notes}"
        db.commit()
        db.refresh(collection)
        return collection

    @staticmethod
    def isolate_collection(db: Session, collection_id: int, reason: str, isolated_by: str, notes: Optional[str] = None) -> Optional[BloodCollection]:
        collection = CollectionService.get_collection(db, collection_id)
        if not collection:
            return None
        collection.isolate(reason)
        isolation_note = f"\n隔离操作: {isolated_by} - {reason}"
        if notes:
            isolation_note += f" - {notes}"
        collection.notes = (collection.notes or "") + isolation_note
        db.commit()
        db.refresh(collection)
        return collection

    @staticmethod
    def evaluate_quality(db: Session, collection_id: int) -> dict:
        collection = CollectionService.get_collection(db, collection_id)
        if not collection:
            return {"qualified": False, "reason": "采血记录不存在"}

        if collection.status in [CollectionStatus.UNQUALIFIED.value, CollectionStatus.DISCARDED.value, CollectionStatus.ISOLATED.value]:
            return {"qualified": False, "reason": f"当前状态: {collection.status}"}

        mandatory_tests = db.query(CollectionTestRecord).filter(
            and_(
                CollectionTestRecord.collection_id == collection_id,
                CollectionTestRecord.is_mandatory == True,
            )
        ).all()

        pending_tests = [t for t in mandatory_tests if t.result == TestResult.PENDING.value]
        failed_tests = [t for t in mandatory_tests if t.result == TestResult.FAIL.value]

        if pending_tests:
            return {
                "qualified": False,
                "reason": "存在未完成的必检项目",
                "pending_tests": [t.test_name for t in pending_tests],
            }

        if failed_tests:
            collection.status = CollectionStatus.UNQUALIFIED.value
            db.commit()
            return {
                "qualified": False,
                "reason": "存在不合格的检测项目",
                "failed_tests": [t.test_name for t in failed_tests],
            }

        collection.status = CollectionStatus.QUALIFIED.value
        db.commit()
        db.refresh(collection)

        return {"qualified": True, "reason": None}

    @staticmethod
    def get_quarantine_collections(db: Session) -> List[BloodCollection]:
        return db.query(BloodCollection).filter(
            and_(
                BloodCollection.status == CollectionStatus.IN_QUARANTINE.value,
                BloodCollection.quarantine_end_date <= datetime.utcnow(),
            )
        ).all()


class TestRecordService:
    @staticmethod
    def create_donor_test(db: Session, test_in: DonorTestRecordCreate) -> DonorTestRecord:
        test = DonorTestRecord(**test_in.model_dump())
        db.add(test)
        db.commit()
        db.refresh(test)
        return test

    @staticmethod
    def create_collection_test(db: Session, test_in: CollectionTestRecordCreate) -> CollectionTestRecord:
        test = CollectionTestRecord(**test_in.model_dump())
        db.add(test)
        db.commit()
        db.refresh(test)
        return test

    @staticmethod
    def update_donor_test(db: Session, test_id: int, test_in: DonorTestRecordUpdate) -> Optional[DonorTestRecord]:
        test = db.query(DonorTestRecord).filter(DonorTestRecord.id == test_id).first()
        if not test:
            return None
        update_data = test_in.model_dump(exclude_unset=True)
        for field, value in update_data.items():
            setattr(test, field, value)
        db.commit()
        db.refresh(test)
        return test

    @staticmethod
    def update_collection_test(db: Session, test_id: int, test_in: CollectionTestRecordUpdate) -> Optional[CollectionTestRecord]:
        test = db.query(CollectionTestRecord).filter(CollectionTestRecord.id == test_id).first()
        if not test:
            return None
        update_data = test_in.model_dump(exclude_unset=True)
        for field, value in update_data.items():
            setattr(test, field, value)
        db.commit()
        db.refresh(test)

        if test.result in [TestResult.FAIL.value, TestResult.PASS.value]:
            CollectionService.evaluate_quality(db, test.collection_id)

        return test

    @staticmethod
    def get_collection_tests(db: Session, collection_id: int) -> List[CollectionTestRecord]:
        return db.query(CollectionTestRecord).filter(
            CollectionTestRecord.collection_id == collection_id
        ).all()

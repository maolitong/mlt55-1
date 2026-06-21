from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from common.models import get_db

from blood_donor_module.schemas import (
    BloodDonorCreate,
    BloodDonorUpdate,
    BloodDonorResponse,
    BloodCollectionCreate,
    BloodCollectionUpdate,
    BloodCollectionResponse,
    DonorTestRecordCreate,
    DonorTestRecordUpdate,
    DonorTestRecordResponse,
    CollectionTestRecordCreate,
    CollectionTestRecordUpdate,
    CollectionTestRecordResponse,
    CollectionWithTestsResponse,
    QuarantineReleaseRequest,
    IsolationRequest,
)
from blood_donor_module.services import (
    DonorService,
    CollectionService,
    TestRecordService,
)

router = APIRouter(prefix="/donor", tags=["献血入库管理"])


@router.post("/donors", response_model=BloodDonorResponse, status_code=status.HTTP_201_CREATED)
def create_donor(donor_in: BloodDonorCreate, db: Session = Depends(get_db)):
    existing = DonorService.get_donor_by_id_card(db, donor_in.id_card)
    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="该身份证号已存在献血者记录",
        )
    return DonorService.create_donor(db, donor_in)


@router.get("/donors", response_model=List[BloodDonorResponse])
def get_donors(
    skip: int = 0,
    limit: int = 100,
    status: Optional[str] = None,
    db: Session = Depends(get_db),
):
    return DonorService.get_donors(db, skip=skip, limit=limit, status=status)


@router.get("/donors/{donor_id}", response_model=BloodDonorResponse)
def get_donor(donor_id: int, db: Session = Depends(get_db)):
    donor = DonorService.get_donor(db, donor_id)
    if not donor:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="献血者不存在",
        )
    return donor


@router.put("/donors/{donor_id}", response_model=BloodDonorResponse)
def update_donor(donor_id: int, donor_in: BloodDonorUpdate, db: Session = Depends(get_db)):
    donor = DonorService.update_donor(db, donor_id, donor_in)
    if not donor:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="献血者不存在",
        )
    return donor


@router.get("/donors/{donor_id}/eligibility")
def check_donor_eligibility(donor_id: int, db: Session = Depends(get_db)):
    result = DonorService.check_donor_eligibility(db, donor_id)
    return result


@router.post("/collections", response_model=BloodCollectionResponse, status_code=status.HTTP_201_CREATED)
def create_collection(collection_in: BloodCollectionCreate, db: Session = Depends(get_db)):
    eligibility = DonorService.check_donor_eligibility(db, collection_in.donor_id)
    if not eligibility["eligible"]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"献血者不符合献血条件: {eligibility['reason']}",
        )
    return CollectionService.create_collection(db, collection_in)


@router.get("/collections", response_model=List[BloodCollectionResponse])
def get_collections(
    skip: int = 0,
    limit: int = 100,
    status: Optional[str] = None,
    batch_number: Optional[str] = None,
    donor_id: Optional[int] = None,
    db: Session = Depends(get_db),
):
    return CollectionService.get_collections(
        db, skip=skip, limit=limit, status=status,
        batch_number=batch_number, donor_id=donor_id,
    )


@router.get("/collections/{collection_id}", response_model=CollectionWithTestsResponse)
def get_collection(collection_id: int, db: Session = Depends(get_db)):
    collection = CollectionService.get_collection(db, collection_id)
    if not collection:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="采血记录不存在",
        )
    return collection


@router.put("/collections/{collection_id}", response_model=BloodCollectionResponse)
def update_collection(collection_id: int, collection_in: BloodCollectionUpdate, db: Session = Depends(get_db)):
    collection = CollectionService.update_collection(db, collection_id, collection_in)
    if not collection:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="采血记录不存在",
        )
    return collection


@router.post("/collections/{collection_id}/quarantine-release")
def release_from_quarantine(
    collection_id: int,
    request: QuarantineReleaseRequest,
    db: Session = Depends(get_db),
):
    collection = CollectionService.release_from_quarantine(
        db, collection_id, request.released_by, request.notes
    )
    if not collection:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="无法释放，可能未到检疫期或状态不正确",
        )
    return {"message": "已从检疫期释放", "status": collection.status}


@router.post("/collections/{collection_id}/isolate")
def isolate_collection(
    collection_id: int,
    request: IsolationRequest,
    db: Session = Depends(get_db),
):
    collection = CollectionService.isolate_collection(
        db, collection_id, request.reason, request.isolated_by, request.notes
    )
    if not collection:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="采血记录不存在",
        )
    return {"message": "已隔离", "status": collection.status, "reason": request.reason}


@router.get("/collections/{collection_id}/quality-evaluation")
def evaluate_quality(collection_id: int, db: Session = Depends(get_db)):
    result = CollectionService.evaluate_quality(db, collection_id)
    return result


@router.get("/quarantine/pending-release", response_model=List[BloodCollectionResponse])
def get_quarantine_pending_release(db: Session = Depends(get_db)):
    return CollectionService.get_quarantine_collections(db)


@router.post("/tests/donor", response_model=DonorTestRecordResponse, status_code=status.HTTP_201_CREATED)
def create_donor_test(test_in: DonorTestRecordCreate, db: Session = Depends(get_db)):
    return TestRecordService.create_donor_test(db, test_in)


@router.post("/tests/collection", response_model=CollectionTestRecordResponse, status_code=status.HTTP_201_CREATED)
def create_collection_test(test_in: CollectionTestRecordCreate, db: Session = Depends(get_db)):
    return TestRecordService.create_collection_test(db, test_in)


@router.put("/tests/donor/{test_id}", response_model=DonorTestRecordResponse)
def update_donor_test(test_id: int, test_in: DonorTestRecordUpdate, db: Session = Depends(get_db)):
    test = TestRecordService.update_donor_test(db, test_id, test_in)
    if not test:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="检测记录不存在",
        )
    return test


@router.put("/tests/collection/{test_id}", response_model=CollectionTestRecordResponse)
def update_collection_test(test_id: int, test_in: CollectionTestRecordUpdate, db: Session = Depends(get_db)):
    test = TestRecordService.update_collection_test(db, test_id, test_in)
    if not test:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="检测记录不存在",
        )
    return test


@router.get("/collections/{collection_id}/tests", response_model=List[CollectionTestRecordResponse])
def get_collection_tests(collection_id: int, db: Session = Depends(get_db)):
    return TestRecordService.get_collection_tests(db, collection_id)

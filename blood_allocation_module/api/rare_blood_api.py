from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from common.models import get_db
from blood_allocation_module.schemas import (
    RareBloodDonorCreate,
    RareBloodDonorUpdate,
    RareBloodDonorResponse,
    RareBloodRegistrationCreate,
    RareBloodRegistrationResponse,
    RareBloodTypeMatch,
)
from blood_allocation_module.services import (
    RareBloodDonorService,
    RareBloodRegistrationService,
)

router = APIRouter(prefix="/rare-blood", tags=["稀有血型管理"])


@router.post("/donors", response_model=RareBloodDonorResponse)
def create_donor(donor_in: RareBloodDonorCreate, db: Session = Depends(get_db)):
    return RareBloodDonorService.create_donor(db, donor_in)


@router.get("/donors", response_model=List[RareBloodDonorResponse])
def get_donors(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    rare_blood_type: Optional[str] = Query(None),
    abo_type: Optional[str] = Query(None),
    rh_type: Optional[str] = Query(None),
    is_available: Optional[bool] = Query(None),
    db: Session = Depends(get_db),
):
    return RareBloodDonorService.get_donors(db, skip, limit, rare_blood_type, abo_type, rh_type, is_available)


@router.get("/donors/{donor_id}", response_model=RareBloodDonorResponse)
def get_donor(donor_id: int, db: Session = Depends(get_db)):
    donor = RareBloodDonorService.get_donor(db, donor_id)
    if not donor:
        raise HTTPException(status_code=404, detail="稀有血型献血者不存在")
    return donor


@router.put("/donors/{donor_id}", response_model=RareBloodDonorResponse)
def update_donor(donor_id: int, donor_in: RareBloodDonorUpdate, db: Session = Depends(get_db)):
    donor = RareBloodDonorService.update_donor(db, donor_id, donor_in)
    if not donor:
        raise HTTPException(status_code=404, detail="稀有血型献血者不存在")
    return donor


@router.post("/donors/{donor_id}/record-donation", response_model=RareBloodDonorResponse)
def record_donation(donor_id: int, volume_ml: float = Query(..., gt=0), db: Session = Depends(get_db)):
    donor = RareBloodDonorService.record_donation(db, donor_id, volume_ml)
    if not donor:
        raise HTTPException(status_code=404, detail="稀有血型献血者不存在")
    return donor


@router.get("/donors/match/find", response_model=List[RareBloodTypeMatch])
def find_matching_donors(
    abo_type: str = Query(..., description="ABO血型"),
    rh_type: str = Query(..., description="Rh血型"),
    rare_blood_type: Optional[str] = Query(None, description="稀有血型类型"),
    specific_antibodies: Optional[str] = Query(None, description="特定抗体"),
    db: Session = Depends(get_db),
):
    return RareBloodDonorService.find_matching_donors(db, abo_type, rh_type, rare_blood_type, specific_antibodies)


@router.get("/donors/statistics")
def get_donor_statistics(db: Session = Depends(get_db)):
    return RareBloodDonorService.get_statistics(db)


@router.post("/registrations", response_model=RareBloodRegistrationResponse)
def create_registration(reg_in: RareBloodRegistrationCreate, db: Session = Depends(get_db)):
    return RareBloodRegistrationService.create_registration(db, reg_in)


@router.get("/registrations", response_model=List[RareBloodRegistrationResponse])
def get_registrations(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    donor_id: Optional[int] = Query(None),
    rare_blood_type: Optional[str] = Query(None),
    is_verified: Optional[bool] = Query(None),
    db: Session = Depends(get_db),
):
    return RareBloodRegistrationService.get_registrations(db, skip, limit, donor_id, rare_blood_type, is_verified)


@router.get("/registrations/{reg_id}", response_model=RareBloodRegistrationResponse)
def get_registration(reg_id: int, db: Session = Depends(get_db)):
    registration = RareBloodRegistrationService.get_registration(db, reg_id)
    if not registration:
        raise HTTPException(status_code=404, detail="登记记录不存在")
    return registration


@router.post("/registrations/{reg_id}/verify", response_model=RareBloodRegistrationResponse)
def verify_registration(reg_id: int, verified_by: str, db: Session = Depends(get_db)):
    registration = RareBloodRegistrationService.verify_registration(db, reg_id, verified_by)
    if not registration:
        raise HTTPException(status_code=404, detail="登记记录不存在")
    return registration

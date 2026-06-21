from enum import Enum
from sqlalchemy import Column, Integer, String, Boolean, ForeignKey
from sqlalchemy.orm import relationship
from .base import BaseModel


class ABOBloodType(str, Enum):
    A = "A"
    B = "B"
    AB = "AB"
    O = "O"


class RhType(str, Enum):
    POSITIVE = "POSITIVE"
    NEGATIVE = "NEGATIVE"
    WEAK = "WEAK"


class AntibodyScreenResult(str, Enum):
    NEGATIVE = "NEGATIVE"
    POSITIVE = "POSITIVE"
    PENDING = "PENDING"
    INCONCLUSIVE = "INCONCLUSIVE"


class BloodTypeInfo(BaseModel):
    __tablename__ = "blood_type_info"

    abo_type = Column(String(2), nullable=False, index=True)
    rh_type = Column(String(10), nullable=False, index=True)
    antibody_screen_result = Column(String(20), default="PENDING")
    antibody_details = Column(String(500), nullable=True)
    is_rare_blood_type = Column(Boolean, default=False)
    rare_blood_notes = Column(String(500), nullable=True)

    donor_id = Column(Integer, ForeignKey("blood_donors.id"), nullable=True)
    patient_id = Column(Integer, ForeignKey("patients.id"), nullable=True)

    donor = relationship("BloodDonor", back_populates="blood_type_info")
    patient = relationship("Patient", back_populates="blood_type_info")

    @property
    def full_blood_type(self) -> str:
        rh_display = {"POSITIVE": "+", "NEGATIVE": "-", "WEAK": "weak"}
        return f"{self.abo_type}{rh_display.get(self.rh_type, self.rh_type)}"

    @property
    def can_donate_to(self) -> list:
        recipient_map = {
            "O": ["O", "A", "B", "AB"],
            "A": ["A", "AB"],
            "B": ["B", "AB"],
            "AB": ["AB"]
        }
        return recipient_map.get(self.abo_type, [])

    @property
    def can_receive_from(self) -> list:
        donor_map = {
            "O": ["O"],
            "A": ["O", "A"],
            "B": ["O", "B"],
            "AB": ["O", "A", "B", "AB"]
        }
        return donor_map.get(self.abo_type, [])

from pydantic_settings import BaseSettings
from datetime import timedelta


class Settings(BaseSettings):
    API_V1_STR: str = "/api/v1"
    PROJECT_NAME: str = "血液库存与临床配血发血系统"

    DATABASE_URL: str = "sqlite:///./blood_bank.db"

    QUARANTINE_DAYS: int = 14

    BLOOD_VALIDITY_PERIODS: dict = {
        "WHOLE_BLOOD": timedelta(days=35),
        "RED_CELLS": timedelta(days=35),
        "PLASMA": timedelta(days=365),
        "PLATELETS": timedelta(days=5),
    }

    TEMPERATURE_REQUIREMENTS: dict = {
        "WHOLE_BLOOD": {"min": 2, "max": 6, "unit": "°C"},
        "RED_CELLS": {"min": 2, "max": 6, "unit": "°C"},
        "PLASMA": {"min": -25, "max": -18, "unit": "°C"},
        "PLATELETS": {"min": 20, "max": 24, "unit": "°C"},
    }

    URGENCY_PRIORITY: dict = {
        "EMERGENCY": 1,
        "URGENT": 2,
        "SCHEDULED": 3,
        "NORMAL": 4,
    }

    class Config:
        env_file = ".env"
        case_sensitive = True


settings = Settings()

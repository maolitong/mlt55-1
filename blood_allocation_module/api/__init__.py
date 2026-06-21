from .rare_blood_api import router as rare_blood_router
from .allocation_api import router as allocation_router
from .statistics_api import router as statistics_router
from .adverse_event_api import router as adverse_event_router

__all__ = [
    "rare_blood_router",
    "allocation_router",
    "statistics_router",
    "adverse_event_router",
]

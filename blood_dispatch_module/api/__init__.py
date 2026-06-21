from .dispatch_api import router as dispatch_router
from .bedside_api import router as bedside_router
from .return_api import router as return_router

__all__ = [
    "dispatch_router",
    "bedside_router",
    "return_router",
]

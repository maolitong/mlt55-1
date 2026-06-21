from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager

from config.settings import settings
from common.models import engine, BaseModel

from blood_donor_module.api import donor_router
from blood_inventory_module.api import inventory_router, temperature_router
from blood_order_module.api import order_router, crossmatch_router
from blood_dispatch_module.api import dispatch_router, bedside_router, return_router
from blood_allocation_module.api import (
    rare_blood_router,
    allocation_router,
    statistics_router,
    adverse_event_router,
)


def create_tables():
    BaseModel.metadata.create_all(bind=engine)


@asynccontextmanager
async def lifespan(app: FastAPI):
    create_tables()
    yield


app = FastAPI(
    title=settings.PROJECT_NAME,
    description="血液库存与临床配血发血管理系统后端API",
    version=settings.VERSION,
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.ALLOWED_HOSTS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(donor_router, prefix="/api/v1")
app.include_router(inventory_router, prefix="/api/v1")
app.include_router(temperature_router, prefix="/api/v1")
app.include_router(order_router, prefix="/api/v1")
app.include_router(crossmatch_router, prefix="/api/v1")
app.include_router(dispatch_router, prefix="/api/v1")
app.include_router(bedside_router, prefix="/api/v1")
app.include_router(return_router, prefix="/api/v1")
app.include_router(rare_blood_router, prefix="/api/v1")
app.include_router(allocation_router, prefix="/api/v1")
app.include_router(statistics_router, prefix="/api/v1")
app.include_router(adverse_event_router, prefix="/api/v1")


@app.get("/")
async def root():
    return {
        "name": settings.PROJECT_NAME,
        "version": settings.VERSION,
        "status": "running",
        "modules": [
            "blood_donor_module - 献血入库管理",
            "blood_inventory_module - 库存效期管理",
            "blood_order_module - 订血配血管理",
            "blood_dispatch_module - 发血退血管理",
            "blood_allocation_module - 稀有血型调剂与统计",
        ],
        "docs": "/docs",
    }


@app.get("/health")
async def health_check():
    return {"status": "healthy"}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "main:app",
        host=settings.HOST,
        port=settings.PORT,
        reload=settings.DEBUG,
    )

from fastapi import APIRouter
from app.routers.documents import router as documents_router
from app.routers.ingestions import router as ingestions_router
from app.routers.stats import router as stats_router
from app.routers.health import router as health_router


service_router = APIRouter()
router_v1 = APIRouter(prefix="/api/v1")


# API v1
router_v1.include_router(documents_router)
router_v1.include_router(ingestions_router)
router_v1.include_router(stats_router)


# Service API
service_router.include_router(health_router)
from fastapi import APIRouter, Depends

from app.dependencies import get_stats_service
from app.schemas.stats import StatsResponse
from app.services.stats_service import StatsService


router = APIRouter(prefix="/stats", tags=["stats"])


@router.get("", response_model=StatsResponse)
def retrieve_stats(service: StatsService = Depends(get_stats_service)) -> StatsResponse:
    return service.get_stats()

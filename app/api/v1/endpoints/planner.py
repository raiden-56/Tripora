"""AI trip-planner endpoints."""

from fastapi import APIRouter, Depends

from app.api.dependencies import CurrentUser, DbSession
from app.middleware.rate_limit import RateLimiter
from app.core.config import get_settings
from app.repositories.trip_repository import TripPlanRepository
from app.schemas.trip import PlannerRequest, TripOut, TripPlanOut
from app.schemas.trip_planning import SavePlanAsTrip
from app.services.planner_service import PlannerService
from app.services.trip_planning_service import PlanToTripService
from app.services.trip_service import TripService

settings = get_settings()
router = APIRouter(prefix="/planner", tags=["planner"])


def _service(db: DbSession) -> PlannerService:
    return PlannerService(TripPlanRepository(db))


@router.post(
    "/generate",
    response_model=TripPlanOut,
    dependencies=[Depends(RateLimiter(times=settings.rate_limit_ai_per_minute, seconds=60))],
)
def generate_plan(payload: PlannerRequest, user: CurrentUser, service: PlannerService = Depends(_service)) -> TripPlanOut:
    return TripPlanOut.model_validate(service.generate(user.id, payload))


@router.get("", response_model=list[TripPlanOut])
def list_plans(user: CurrentUser, service: PlannerService = Depends(_service)) -> list[TripPlanOut]:
    return [TripPlanOut.model_validate(p) for p in service.list_for_user(user.id)]


@router.post("/{plan_id}/save-as-trip", response_model=TripOut, status_code=201)
def save_plan_as_trip(plan_id: int, payload: SavePlanAsTrip, user: CurrentUser, db: DbSession) -> TripOut:
    """Turn a generated plan into a real trip: dates from `start_date` + the plan's length,
    the plan's days copied into the trip itinerary, and (optionally) a packing list."""
    trip = PlanToTripService(db).save(user.id, plan_id, payload)
    out = TripOut.model_validate(trip)
    out.destination_ids = TripService.to_destination_ids(trip)
    return out

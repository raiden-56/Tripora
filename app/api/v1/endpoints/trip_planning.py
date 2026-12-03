"""Trip itinerary and packing list endpoints — nested under a trip the caller owns or
collaborates on (viewers read, owner/editors write)."""

from fastapi import APIRouter

from app.api.dependencies import CurrentUser, DbSession
from app.schemas.trip_planning import (
    ItineraryImportPlan,
    ItineraryItemCreate,
    ItineraryItemOut,
    ItineraryItemUpdate,
    ItineraryReorder,
    PackingGenerate,
    PackingItemCreate,
    PackingItemOut,
    PackingItemUpdate,
)
from app.services.trip_planning_service import ItineraryService, PackingService

router = APIRouter(prefix="/trips/{trip_id}", tags=["trip planning"])


def _items(items) -> list[ItineraryItemOut]:
    return [ItineraryItemOut.model_validate(i) for i in items]


def _packing(items) -> list[PackingItemOut]:
    return [PackingItemOut.model_validate(i) for i in items]


# --- Itinerary -------------------------------------------------------------------------

@router.get("/itinerary", response_model=list[ItineraryItemOut])
def list_itinerary(trip_id: int, user: CurrentUser, db: DbSession) -> list[ItineraryItemOut]:
    return _items(ItineraryService(db).list_items(trip_id, user.id))


@router.post("/itinerary", response_model=ItineraryItemOut, status_code=201)
def add_itinerary_item(trip_id: int, payload: ItineraryItemCreate, user: CurrentUser, db: DbSession) -> ItineraryItemOut:
    return ItineraryItemOut.model_validate(ItineraryService(db).create(trip_id, user.id, payload))


@router.patch("/itinerary/{item_id}", response_model=ItineraryItemOut)
def update_itinerary_item(
    trip_id: int, item_id: int, payload: ItineraryItemUpdate, user: CurrentUser, db: DbSession
) -> ItineraryItemOut:
    return ItineraryItemOut.model_validate(ItineraryService(db).update(trip_id, item_id, user.id, payload))


@router.delete("/itinerary/{item_id}", status_code=204)
def delete_itinerary_item(trip_id: int, item_id: int, user: CurrentUser, db: DbSession) -> None:
    ItineraryService(db).delete(trip_id, item_id, user.id)


@router.put("/itinerary/days/{day_number}/order", response_model=list[ItineraryItemOut])
def reorder_itinerary_day(
    trip_id: int, day_number: int, payload: ItineraryReorder, user: CurrentUser, db: DbSession
) -> list[ItineraryItemOut]:
    return _items(ItineraryService(db).reorder_day(trip_id, day_number, user.id, payload.item_ids))


@router.post("/itinerary/import-plan", response_model=list[ItineraryItemOut])
def import_plan_into_itinerary(
    trip_id: int, payload: ItineraryImportPlan, user: CurrentUser, db: DbSession
) -> list[ItineraryItemOut]:
    return _items(ItineraryService(db).import_plan(trip_id, user.id, payload.plan_id, replace=payload.replace))


# --- Packing ---------------------------------------------------------------------------

@router.get("/packing", response_model=list[PackingItemOut])
def list_packing(trip_id: int, user: CurrentUser, db: DbSession) -> list[PackingItemOut]:
    return _packing(PackingService(db).list_items(trip_id, user.id))


@router.post("/packing", response_model=PackingItemOut, status_code=201)
def add_packing_item(trip_id: int, payload: PackingItemCreate, user: CurrentUser, db: DbSession) -> PackingItemOut:
    return PackingItemOut.model_validate(PackingService(db).create(trip_id, user.id, payload))


@router.patch("/packing/{item_id}", response_model=PackingItemOut)
def update_packing_item(
    trip_id: int, item_id: int, payload: PackingItemUpdate, user: CurrentUser, db: DbSession
) -> PackingItemOut:
    return PackingItemOut.model_validate(PackingService(db).update(trip_id, item_id, user.id, payload))


@router.delete("/packing/{item_id}", status_code=204)
def delete_packing_item(trip_id: int, item_id: int, user: CurrentUser, db: DbSession) -> None:
    PackingService(db).delete(trip_id, item_id, user.id)


@router.post("/packing/generate", response_model=list[PackingItemOut])
def generate_packing(trip_id: int, payload: PackingGenerate, user: CurrentUser, db: DbSession) -> list[PackingItemOut]:
    return _packing(PackingService(db).generate(trip_id, user.id, payload))


@router.post("/packing/unpack-all", response_model=list[PackingItemOut])
def unpack_all(trip_id: int, user: CurrentUser, db: DbSession) -> list[PackingItemOut]:
    """Untick every item — handy when reusing a list for the return journey."""
    return _packing(PackingService(db).set_all_packed(trip_id, user.id, packed=False))

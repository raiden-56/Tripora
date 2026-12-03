"""Trip itinerary + packing list schemas."""

from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.models.trip_planning import ItineraryItemKind
from app.schemas.common import PatchModel

# "HH:MM", 24-hour.
_TIME_PATTERN = r"^([01]\d|2[0-3]):[0-5]\d$"


# --- Itinerary -------------------------------------------------------------------------

class ItineraryItemCreate(BaseModel):
    day_number: int = Field(ge=1, le=366)
    kind: ItineraryItemKind = ItineraryItemKind.ACTIVITY
    title: str = Field(min_length=1, max_length=200)
    start_time: str | None = Field(default=None, pattern=_TIME_PATTERN)
    location: str | None = Field(default=None, max_length=200)
    notes: str | None = Field(default=None, max_length=2000)


class ItineraryItemUpdate(PatchModel):
    required_fields = frozenset({"day_number", "kind", "title"})

    day_number: int | None = Field(default=None, ge=1, le=366)
    kind: ItineraryItemKind | None = None
    title: str | None = Field(default=None, min_length=1, max_length=200)
    start_time: str | None = Field(default=None, pattern=_TIME_PATTERN)
    location: str | None = Field(default=None, max_length=200)
    notes: str | None = Field(default=None, max_length=2000)


class ItineraryItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    trip_id: int
    day_number: int
    kind: ItineraryItemKind
    title: str
    start_time: str | None
    location: str | None
    notes: str | None
    order_index: int


class ItineraryReorder(BaseModel):
    """The full, ordered list of item ids for one day."""

    item_ids: list[int] = Field(max_length=200)


class ItineraryImportPlan(BaseModel):
    plan_id: int
    replace: bool = False


# --- Packing ---------------------------------------------------------------------------

class PackingItemCreate(BaseModel):
    category: str = Field(default="Other", min_length=1, max_length=50)
    label: str = Field(min_length=1, max_length=150)
    quantity: int = Field(default=1, ge=1, le=99)


class PackingItemUpdate(PatchModel):
    required_fields = frozenset({"category", "label", "quantity", "packed"})

    category: str | None = Field(default=None, min_length=1, max_length=50)
    label: str | None = Field(default=None, min_length=1, max_length=150)
    quantity: int | None = Field(default=None, ge=1, le=99)
    packed: bool | None = None


class PackingItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    trip_id: int
    category: str
    label: str
    quantity: int
    packed: bool
    order_index: int


TripType = Literal["beach", "mountain", "city", "adventure", "cultural", "business"]


class PackingGenerate(BaseModel):
    """Generate suggestions from the trip's length plus the chosen trip types.

    `trip_types` empty → inferred from the trip's destinations' categories.
    `replace` → wipe the current list first; otherwise only missing items are added.
    """

    trip_types: list[TripType] = Field(default_factory=list, max_length=6)
    replace: bool = False


# --- Planner → trip --------------------------------------------------------------------

class SavePlanAsTrip(BaseModel):
    start_date: date
    title: str | None = Field(default=None, min_length=1, max_length=150)
    generate_packing: bool = True

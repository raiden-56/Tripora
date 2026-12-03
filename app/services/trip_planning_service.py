"""Trip itinerary + packing list business logic, and turning a Planner result into a trip.

Access follows the trip collaborator model: the owner and accepted editors can change
the itinerary and packing list, accepted viewers can read them, anyone else gets 404
(so the response doesn't reveal whether the trip exists).
"""

from datetime import timedelta
from math import ceil
from urllib.parse import quote

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.exceptions import AppError, ConflictError, NotFoundError, PermissionDeniedError
from app.models.destination import Destination
from app.models.trip import Trip, TripPlan
from app.models.trip_collaborator import CollaboratorRole, CollaboratorStatus
from app.models.trip_planning import ItineraryItemKind, TripItineraryItem, TripPackingItem
from app.repositories.trip_collaborator_repository import TripCollaboratorRepository
from app.repositories.trip_planning_repository import ItineraryRepository, PackingRepository
from app.repositories.trip_repository import TripRepository
from app.schemas.trip import TripCreate
from app.schemas.trip_planning import (
    ItineraryItemCreate,
    ItineraryItemUpdate,
    PackingGenerate,
    PackingItemCreate,
    PackingItemUpdate,
    SavePlanAsTrip,
)
from app.services.trip_service import TripService


def trip_length_days(trip: Trip) -> int:
    return (trip.end_date - trip.start_date).days + 1


class TripAccess:
    def __init__(self, db: Session):
        self.trips = TripRepository(db)
        self.collaborators = TripCollaboratorRepository(db)

    def _get(self, trip_id: int, user_id: int) -> tuple[Trip, str]:
        trip = self.trips.get(trip_id)
        if trip is None:
            raise NotFoundError("Trip not found.", code="TRIP_NOT_FOUND")
        if trip.user_id == user_id:
            return trip, "owner"
        collaborator = self.collaborators.get_for_trip_and_user(trip_id, user_id)
        if collaborator is None or collaborator.status != CollaboratorStatus.ACCEPTED:
            raise NotFoundError("Trip not found.", code="TRIP_NOT_FOUND")
        return trip, collaborator.role.value

    def readable(self, trip_id: int, user_id: int) -> Trip:
        return self._get(trip_id, user_id)[0]

    def editable(self, trip_id: int, user_id: int) -> Trip:
        trip, role = self._get(trip_id, user_id)
        if role == CollaboratorRole.VIEWER.value:
            raise PermissionDeniedError("Viewers can't change this trip.")
        return trip


# --- Itinerary -------------------------------------------------------------------------

class ItineraryService:
    def __init__(self, db: Session):
        self.db = db
        self.repo = ItineraryRepository(db)
        self.access = TripAccess(db)

    @staticmethod
    def _check_day(trip: Trip, day_number: int) -> None:
        length = trip_length_days(trip)
        if day_number > length:
            raise AppError(
                f"This trip is {length} day{'s' if length != 1 else ''} long; day {day_number} is outside it.",
                code="DAY_OUT_OF_RANGE",
                status_code=422,
            )

    def _get_item(self, trip_id: int, item_id: int) -> TripItineraryItem:
        item = self.repo.get(item_id)
        if item is None or item.trip_id != trip_id:
            raise NotFoundError("Itinerary item not found.", code="ITINERARY_ITEM_NOT_FOUND")
        return item

    def list_items(self, trip_id: int, user_id: int) -> list[TripItineraryItem]:
        self.access.readable(trip_id, user_id)
        return self.repo.list_for_trip(trip_id)

    def create(self, trip_id: int, user_id: int, payload: ItineraryItemCreate) -> TripItineraryItem:
        trip = self.access.editable(trip_id, user_id)
        self._check_day(trip, payload.day_number)
        item = TripItineraryItem(
            trip_id=trip_id,
            order_index=self.repo.next_order_index(trip_id, payload.day_number),
            **payload.model_dump(),
        )
        return self.repo.add(item)

    def update(self, trip_id: int, item_id: int, user_id: int, payload: ItineraryItemUpdate) -> TripItineraryItem:
        trip = self.access.editable(trip_id, user_id)
        item = self._get_item(trip_id, item_id)
        data = payload.model_dump(exclude_unset=True)
        if "day_number" in data and data["day_number"] != item.day_number:
            self._check_day(trip, data["day_number"])
            # Moving to another day appends it to the end of that day.
            item.order_index = self.repo.next_order_index(trip_id, data["day_number"])
        for field, value in data.items():
            setattr(item, field, value)
        return self.repo.add(item)

    def delete(self, trip_id: int, item_id: int, user_id: int) -> None:
        self.access.editable(trip_id, user_id)
        self.repo.delete(self._get_item(trip_id, item_id))

    def reorder_day(self, trip_id: int, day_number: int, user_id: int, item_ids: list[int]) -> list[TripItineraryItem]:
        self.access.editable(trip_id, user_id)
        day_items = {i.id: i for i in self.repo.list_for_day(trip_id, day_number)}
        if len(item_ids) != len(set(item_ids)) or set(item_ids) != set(day_items):
            raise AppError(
                "Send every item of that day exactly once.", code="INVALID_REORDER", status_code=422
            )
        for index, item_id in enumerate(item_ids):
            day_items[item_id].order_index = index
        self.repo.commit()
        return self.repo.list_for_trip(trip_id)

    def import_plan(self, trip_id: int, user_id: int, plan_id: int, *, replace: bool) -> list[TripItineraryItem]:
        trip = self.access.editable(trip_id, user_id)
        plan = self.db.get(TripPlan, plan_id)
        if plan is None or plan.user_id != user_id:
            raise NotFoundError("Plan not found.", code="PLAN_NOT_FOUND")
        length = trip_length_days(trip)
        if plan.days > length:
            raise AppError(
                f"This plan has {plan.days} days but the trip is only {length} day{'s' if length != 1 else ''} long.",
                code="PLAN_TOO_LONG",
                status_code=422,
            )
        self._copy_plan(trip, plan, replace=replace)
        return self.repo.list_for_trip(trip_id)

    def _copy_plan(self, trip: Trip, plan: TripPlan, *, replace: bool) -> None:
        if replace:
            self.repo.clear_trip(trip.id, commit=False)
            self.db.flush()
        items: list[TripItineraryItem] = []
        for day in sorted(plan.days_detail, key=lambda d: d.day_number):
            start = 0 if replace else self.repo.next_order_index(trip.id, day.day_number)
            for offset, activity in enumerate(sorted(day.activities, key=lambda a: a.order_index)):
                kind = activity.kind if activity.kind in ItineraryItemKind._value2member_map_ else "activity"
                items.append(
                    TripItineraryItem(
                        trip_id=trip.id,
                        day_number=day.day_number,
                        kind=ItineraryItemKind(kind),
                        title=activity.description[:200],
                        notes=day.title if offset == 0 else None,
                        order_index=start + offset,
                    )
                )
        self.repo.add_many(items)


# --- Packing ---------------------------------------------------------------------------

# Keyword → trip type, matched against destination names/categories and planner interests.
_TYPE_KEYWORDS: dict[str, tuple[str, ...]] = {
    "beach": ("beach", "coast", "island", "sea", "goa", "andaman", "gokarna", "varkala", "pondicherry"),
    "mountain": ("mountain", "hill", "himalaya", "snow", "ladakh", "manali", "shimla", "coorg",
                 "ooty", "munnar", "darjeeling", "spiti", "kashmir", "sikkim"),
    "adventure": ("adventure", "trek", "hike", "hiking", "rafting", "camping", "paraglid"),
    "cultural": ("heritage", "temple", "culture", "cultural", "history", "fort", "palace",
                 "hampi", "varanasi", "jaipur", "udaipur", "spiritual"),
    "city": ("city", "urban", "metro", "shopping", "nightlife", "mumbai", "delhi", "bangalore",
             "bengaluru", "kolkata", "chennai", "hyderabad"),
    "business": ("business", "work", "conference"),
}


def infer_trip_types(texts: list[str]) -> list[str]:
    haystack = " ".join(t.lower() for t in texts if t)
    return [kind for kind, words in _TYPE_KEYWORDS.items() if any(w in haystack for w in words)]


def suggest_packing(days: int, trip_types: list[str]) -> list[tuple[str, str, int]]:
    """(category, label, quantity) suggestions for a trip of `days` days."""
    types = set(trip_types)
    nights = max(days, 1)
    items: list[tuple[str, str, int]] = [
        ("Documents", "ID card / passport", 1),
        ("Documents", "Tickets & booking confirmations", 1),
        ("Documents", "Cash & cards", 1),
        ("Clothing", "T-shirts / tops", min(nights, 7)),
        ("Clothing", "Underwear", min(nights + 1, 8)),
        ("Clothing", "Socks", min(nights, 7)),
        ("Clothing", "Trousers / shorts", min(max(1, ceil(nights / 3)), 4)),
        ("Clothing", "Sleepwear", 1),
        ("Toiletries", "Toothbrush & toothpaste", 1),
        ("Toiletries", "Deodorant", 1),
        ("Toiletries", "Personal medication", 1),
        ("Electronics", "Phone charger", 1),
        ("Electronics", "Power bank", 1),
        ("Electronics", "Earphones", 1),
    ]
    if days >= 3 or types & {"mountain", "adventure"}:
        items.append(("Health", "First-aid kit", 1))
    if days >= 7:
        items += [("Other", "Laundry bag", 1), ("Toiletries", "Travel detergent", 1)]
    if types & {"beach", "mountain", "adventure"}:
        items += [("Toiletries", "Sunscreen", 1), ("Accessories", "Sunglasses", 1)]
    if "beach" in types:
        items += [
            ("Clothing", "Swimwear", 2),
            ("Footwear", "Flip-flops", 1),
            ("Accessories", "Sun hat", 1),
            ("Other", "Beach towel", 1),
        ]
    if "mountain" in types:
        items += [
            ("Clothing", "Warm jacket", 1),
            ("Clothing", "Thermal innerwear", 2),
            ("Accessories", "Gloves & beanie", 1),
            ("Toiletries", "Lip balm & moisturiser", 1),
        ]
    if types & {"mountain", "adventure"}:
        items += [("Footwear", "Trekking shoes", 1), ("Clothing", "Rain jacket", 1)]
    if "adventure" in types:
        items += [
            ("Accessories", "Daypack", 1),
            ("Accessories", "Reusable water bottle", 1),
            ("Electronics", "Headlamp / torch", 1),
        ]
    if types & {"city", "cultural"}:
        items += [("Footwear", "Comfortable walking shoes", 1), ("Accessories", "Day bag", 1)]
    if "cultural" in types:
        items += [("Clothing", "Modest outfit (covers shoulders & knees)", 2), ("Accessories", "Scarf / stole", 1)]
    if "city" in types:
        items.append(("Clothing", "Smart outfit for evenings", 1))
    if "business" in types:
        items += [
            ("Clothing", "Formal outfits", min(nights, 5)),
            ("Electronics", "Laptop & charger", 1),
            ("Documents", "Business cards", 1),
        ]

    seen: set[str] = set()
    unique: list[tuple[str, str, int]] = []
    for category, label, qty in items:
        if label.lower() not in seen:
            seen.add(label.lower())
            unique.append((category, label, qty))
    return unique


class PackingService:
    def __init__(self, db: Session):
        self.db = db
        self.repo = PackingRepository(db)
        self.access = TripAccess(db)

    def _get_item(self, trip_id: int, item_id: int) -> TripPackingItem:
        item = self.repo.get(item_id)
        if item is None or item.trip_id != trip_id:
            raise NotFoundError("Packing item not found.", code="PACKING_ITEM_NOT_FOUND")
        return item

    def list_items(self, trip_id: int, user_id: int) -> list[TripPackingItem]:
        self.access.readable(trip_id, user_id)
        return self.repo.list_for_trip(trip_id)

    def create(self, trip_id: int, user_id: int, payload: PackingItemCreate) -> TripPackingItem:
        self.access.editable(trip_id, user_id)
        data = payload.model_dump()
        data["category"] = data["category"].strip()
        data["label"] = data["label"].strip()
        return self.repo.add(TripPackingItem(trip_id=trip_id, order_index=self.repo.next_order_index(trip_id), **data))

    def update(self, trip_id: int, item_id: int, user_id: int, payload: PackingItemUpdate) -> TripPackingItem:
        self.access.editable(trip_id, user_id)
        item = self._get_item(trip_id, item_id)
        for field, value in payload.model_dump(exclude_unset=True).items():
            setattr(item, field, value.strip() if isinstance(value, str) else value)
        return self.repo.add(item)

    def delete(self, trip_id: int, item_id: int, user_id: int) -> None:
        self.access.editable(trip_id, user_id)
        self.repo.delete(self._get_item(trip_id, item_id))

    def set_all_packed(self, trip_id: int, user_id: int, packed: bool) -> list[TripPackingItem]:
        self.access.editable(trip_id, user_id)
        self.repo.set_all_packed(trip_id, packed)
        return self.repo.list_for_trip(trip_id)

    def generate(self, trip_id: int, user_id: int, payload: PackingGenerate) -> list[TripPackingItem]:
        trip = self.access.editable(trip_id, user_id)
        types = list(payload.trip_types) or self._infer_types(trip)
        self._add_suggestions(trip, types, replace=payload.replace)
        return self.repo.list_for_trip(trip_id)

    def _infer_types(self, trip: Trip, extra: list[str] | None = None) -> list[str]:
        texts = [trip.title, *(extra or [])]
        for link in trip.destinations:
            texts += [link.destination.name, link.destination.category or "", link.destination.state or ""]
        plan = self.db.scalar(select(TripPlan).where(TripPlan.trip_id == trip.id).limit(1))
        if plan is not None:
            texts += [plan.destination_name, plan.travel_style, plan.interests or ""]
        return infer_trip_types(texts)

    def _add_suggestions(self, trip: Trip, types: list[str], *, replace: bool) -> None:
        if replace:
            self.repo.clear_trip(trip.id, commit=False)
            self.db.flush()
            existing: set[str] = set()
        else:
            existing = {i.label.lower() for i in self.repo.list_for_trip(trip.id)}
        start = self.repo.next_order_index(trip.id)
        new_items = [
            TripPackingItem(trip_id=trip.id, category=c, label=label, quantity=q, order_index=start + n)
            for n, (c, label, q) in enumerate(suggest_packing(trip_length_days(trip), types))
            if label.lower() not in existing
        ]
        self.repo.add_many(new_items)


# --- Planner → trip --------------------------------------------------------------------

class PlanToTripService:
    def __init__(self, db: Session):
        self.db = db
        self.trips = TripService(TripRepository(db))
        self.itinerary = ItineraryService(db)
        self.packing = PackingService(db)

    def save(self, user_id: int, plan_id: int, payload: SavePlanAsTrip) -> Trip:
        plan = self.db.get(TripPlan, plan_id)
        if plan is None or plan.user_id != user_id:
            raise NotFoundError("Plan not found.", code="PLAN_NOT_FOUND")
        if plan.trip_id is not None and self.db.get(Trip, plan.trip_id) is not None:
            raise ConflictError("This plan has already been saved as a trip.")

        # Link the trip to the user's own destination of the same name, if they have one.
        destination = self.db.scalar(
            select(Destination).where(
                Destination.user_id == user_id,
                func.lower(Destination.name) == plan.destination_name.strip().lower(),
            ).limit(1)
        )
        title = payload.title or f"{plan.destination_name} trip"
        # Same cover rule as the web app's "Add trip" form: the destination's photo,
        # else a stable placeholder seeded by the title.
        cover = (destination.hero_image_url if destination else None) or (
            f"https://picsum.photos/seed/{quote(title)}/900/650"
        )
        trip = self.trips.create(
            user_id,
            TripCreate(
                title=title,
                start_date=payload.start_date,
                end_date=payload.start_date + timedelta(days=plan.days - 1),
                notes=plan.route_description,
                cover_image_url=cover,
                destination_ids=[destination.id] if destination else [],
            ),
        )
        self.itinerary._copy_plan(trip, plan, replace=True)
        plan.trip_id = trip.id
        self.db.commit()
        if payload.generate_packing:
            self.db.refresh(trip)
            types = self.packing._infer_types(trip)
            self.packing._add_suggestions(trip, types, replace=True)
        self.db.refresh(trip)
        return trip

"""Data access for trip itinerary items and packing items."""

from sqlalchemy import delete, func, select

from app.models.trip_planning import TripItineraryItem, TripPackingItem
from app.repositories.base import BaseRepository


class ItineraryRepository(BaseRepository[TripItineraryItem]):
    model = TripItineraryItem

    def list_for_trip(self, trip_id: int) -> list[TripItineraryItem]:
        stmt = (
            select(TripItineraryItem)
            .where(TripItineraryItem.trip_id == trip_id)
            .order_by(TripItineraryItem.day_number, TripItineraryItem.order_index, TripItineraryItem.id)
        )
        return list(self.db.scalars(stmt).all())

    def list_for_day(self, trip_id: int, day_number: int) -> list[TripItineraryItem]:
        return [i for i in self.list_for_trip(trip_id) if i.day_number == day_number]

    def next_order_index(self, trip_id: int, day_number: int) -> int:
        stmt = select(func.max(TripItineraryItem.order_index)).where(
            TripItineraryItem.trip_id == trip_id, TripItineraryItem.day_number == day_number
        )
        current = self.db.scalar(stmt)
        return 0 if current is None else current + 1

    def add_many(self, items: list[TripItineraryItem]) -> None:
        self.db.add_all(items)
        self.db.commit()

    def clear_trip(self, trip_id: int, *, commit: bool = True) -> None:
        self.db.execute(delete(TripItineraryItem).where(TripItineraryItem.trip_id == trip_id))
        if commit:
            self.db.commit()

    def commit(self) -> None:
        self.db.commit()


class PackingRepository(BaseRepository[TripPackingItem]):
    model = TripPackingItem

    def list_for_trip(self, trip_id: int) -> list[TripPackingItem]:
        stmt = (
            select(TripPackingItem)
            .where(TripPackingItem.trip_id == trip_id)
            .order_by(TripPackingItem.category, TripPackingItem.order_index, TripPackingItem.id)
        )
        return list(self.db.scalars(stmt).all())

    def next_order_index(self, trip_id: int) -> int:
        current = self.db.scalar(
            select(func.max(TripPackingItem.order_index)).where(TripPackingItem.trip_id == trip_id)
        )
        return 0 if current is None else current + 1

    def add_many(self, items: list[TripPackingItem]) -> None:
        self.db.add_all(items)
        self.db.commit()

    def clear_trip(self, trip_id: int, *, commit: bool = True) -> None:
        self.db.execute(delete(TripPackingItem).where(TripPackingItem.trip_id == trip_id))
        if commit:
            self.db.commit()

    def set_all_packed(self, trip_id: int, packed: bool) -> None:
        for item in self.list_for_trip(trip_id):
            item.packed = packed
        self.db.commit()

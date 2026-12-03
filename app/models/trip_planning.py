"""Trip itinerary (day-by-day plan) and packing list — both belong to a Trip and are
shared with its accepted collaborators (owner/editor can change them, viewer can read)."""

from enum import StrEnum

from sqlalchemy import Boolean, Enum, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin


class ItineraryItemKind(StrEnum):
    PLACE = "place"
    ACTIVITY = "activity"
    FOOD = "food"
    TRANSPORT = "transport"
    STAY = "stay"
    NOTE = "note"


class TripItineraryItem(Base, TimestampMixin):
    __tablename__ = "trip_itinerary_items"
    __table_args__ = (Index("ix_trip_itinerary_items_trip_day", "trip_id", "day_number", "order_index"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    trip_id: Mapped[int] = mapped_column(ForeignKey("trips.id", ondelete="CASCADE"), index=True)
    day_number: Mapped[int] = mapped_column(Integer)  # 1-based, day 1 = trip.start_date
    kind: Mapped[ItineraryItemKind] = mapped_column(Enum(ItineraryItemKind), default=ItineraryItemKind.ACTIVITY)
    title: Mapped[str] = mapped_column(String(200))
    start_time: Mapped[str | None] = mapped_column(String(5), nullable=True)  # "HH:MM", local to the trip
    location: Mapped[str | None] = mapped_column(String(200), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    order_index: Mapped[int] = mapped_column(Integer, default=0)


class TripPackingItem(Base, TimestampMixin):
    __tablename__ = "trip_packing_items"
    __table_args__ = (Index("ix_trip_packing_items_trip_category", "trip_id", "category"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    trip_id: Mapped[int] = mapped_column(ForeignKey("trips.id", ondelete="CASCADE"), index=True)
    category: Mapped[str] = mapped_column(String(50), default="Other")
    label: Mapped[str] = mapped_column(String(150))
    quantity: Mapped[int] = mapped_column(Integer, default=1)
    packed: Mapped[bool] = mapped_column(Boolean, default=False)
    order_index: Mapped[int] = mapped_column(Integer, default=0)

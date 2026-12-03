"""trip itinerary and packing

Revision ID: 10e4770ab2c3
Revises: f5d5a34fccc1
Create Date: 2026-12-03 21:50:21.501849

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '10e4770ab2c3'
down_revision: Union[str, Sequence[str], None] = 'f5d5a34fccc1'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""

    op.create_table('trip_itinerary_items',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('trip_id', sa.Integer(), nullable=False),
    sa.Column('day_number', sa.Integer(), nullable=False),
    sa.Column('kind', sa.Enum('PLACE', 'ACTIVITY', 'FOOD', 'TRANSPORT', 'STAY', 'NOTE', name='itineraryitemkind'), nullable=False),
    sa.Column('title', sa.String(length=200), nullable=False),
    sa.Column('start_time', sa.String(length=5), nullable=True),
    sa.Column('location', sa.String(length=200), nullable=True),
    sa.Column('notes', sa.Text(), nullable=True),
    sa.Column('order_index', sa.Integer(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    sa.ForeignKeyConstraint(['trip_id'], ['trips.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_trip_itinerary_items_created_at'), 'trip_itinerary_items', ['created_at'], unique=False)
    op.create_index('ix_trip_itinerary_items_trip_day', 'trip_itinerary_items', ['trip_id', 'day_number', 'order_index'], unique=False)
    op.create_index(op.f('ix_trip_itinerary_items_trip_id'), 'trip_itinerary_items', ['trip_id'], unique=False)
    op.create_table('trip_packing_items',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('trip_id', sa.Integer(), nullable=False),
    sa.Column('category', sa.String(length=50), nullable=False),
    sa.Column('label', sa.String(length=150), nullable=False),
    sa.Column('quantity', sa.Integer(), nullable=False),
    sa.Column('packed', sa.Boolean(), nullable=False),
    sa.Column('order_index', sa.Integer(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    sa.ForeignKeyConstraint(['trip_id'], ['trips.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_trip_packing_items_created_at'), 'trip_packing_items', ['created_at'], unique=False)
    op.create_index('ix_trip_packing_items_trip_category', 'trip_packing_items', ['trip_id', 'category'], unique=False)
    op.create_index(op.f('ix_trip_packing_items_trip_id'), 'trip_packing_items', ['trip_id'], unique=False)



def downgrade() -> None:
    """Downgrade schema."""

    op.drop_index(op.f('ix_trip_packing_items_trip_id'), table_name='trip_packing_items')
    op.drop_index('ix_trip_packing_items_trip_category', table_name='trip_packing_items')
    op.drop_index(op.f('ix_trip_packing_items_created_at'), table_name='trip_packing_items')
    op.drop_table('trip_packing_items')
    op.drop_index(op.f('ix_trip_itinerary_items_trip_id'), table_name='trip_itinerary_items')
    op.drop_index('ix_trip_itinerary_items_trip_day', table_name='trip_itinerary_items')
    op.drop_index(op.f('ix_trip_itinerary_items_created_at'), table_name='trip_itinerary_items')
    op.drop_table('trip_itinerary_items')
    # Enum types outlive their tables on Postgres; drop them so a re-upgrade works.
    sa.Enum(name='itineraryitemkind').drop(op.get_bind(), checkfirst=True)


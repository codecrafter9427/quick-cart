"""Pick sessions, product barcodes, and delivery estimate columns.

Revision ID: 005_m22_pick_delivery
Revises: 004_assignment_reoffer
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "005_m22_pick_delivery"
down_revision: Union[str, None] = "004_assignment_reoffer"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _add_column(table: str, column: sa.Column) -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    names = {col["name"] for col in inspector.get_columns(table)}
    if column.name not in names:
        op.add_column(table, column)


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    tables = set(inspector.get_table_names())

    if "products" in tables:
        _add_column("products", sa.Column("barcode", sa.String(length=64), nullable=True))
        indexes = {idx["name"] for idx in inspector.get_indexes("products")}
        if "ix_products_barcode" not in indexes:
            op.create_index("ix_products_barcode", "products", ["barcode"], unique=True)

    if "delivery_assignments" in tables:
        _add_column("delivery_assignments", sa.Column("route_sequence", sa.Integer(), nullable=True))
        _add_column("delivery_assignments", sa.Column("eta_minutes", sa.Integer(), nullable=True))
        _add_column("delivery_assignments", sa.Column("eta_distance_km", sa.Numeric(8, 2), nullable=True))
        _add_column("delivery_assignments", sa.Column("proof_photo_url", sa.String(length=512), nullable=True))

    if "pick_sessions" not in tables:
        op.create_table(
            "pick_sessions",
            sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
            sa.Column("order_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("orders.id", ondelete="CASCADE"), nullable=False),
            sa.Column("picker_user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
            sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("packed_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("lines_short", sa.Integer(), nullable=False, server_default="0"),
        )
        op.create_index("ix_pick_sessions_order_id", "pick_sessions", ["order_id"])
        op.create_index("ix_pick_sessions_picker_user_id", "pick_sessions", ["picker_user_id"])


def downgrade() -> None:
    pass

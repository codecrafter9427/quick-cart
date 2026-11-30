"""QuickCart 2.0 platform tables: permissions, store hours, order item state.

Revision ID: 003_m20_platform
Revises: 002_m11_reliability
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "003_m20_platform"
down_revision: Union[str, None] = "002_m11_reliability"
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

    if "stores" in tables:
        _add_column("stores", sa.Column("is_open", sa.Boolean(), nullable=False, server_default=sa.true()))
        _add_column("stores", sa.Column("capacity_orders", sa.Integer(), nullable=False, server_default="500"))
        _add_column(
            "stores",
            sa.Column("timezone", sa.String(length=64), nullable=False, server_default="Asia/Kolkata"),
        )

    if "orders" in tables:
        _add_column("orders", sa.Column("order_number", sa.String(length=32), nullable=True))
        _add_column("orders", sa.Column("slot_start", sa.DateTime(timezone=True), nullable=True))
        _add_column("orders", sa.Column("slot_end", sa.DateTime(timezone=True), nullable=True))
        indexes = {idx["name"] for idx in sa.inspect(bind).get_indexes("orders")}
        if "uq_orders_order_number" not in indexes:
            op.create_index("uq_orders_order_number", "orders", ["order_number"], unique=True)

    if "order_items" in tables:
        _add_column(
            "order_items",
            sa.Column("status", sa.String(length=32), nullable=False, server_default="pending"),
        )
        _add_column(
            "order_items",
            sa.Column("fulfilled_quantity", sa.Integer(), nullable=False, server_default="0"),
        )
        _add_column(
            "order_items",
            sa.Column("substituted_product_id", postgresql.UUID(as_uuid=True), nullable=True),
        )

    if "delivery_assignments" in tables:
        _add_column("delivery_assignments", sa.Column("batch_id", postgresql.UUID(as_uuid=True), nullable=True))
        _add_column("delivery_assignments", sa.Column("failure_reason", sa.String(length=64), nullable=True))
        _add_column("delivery_assignments", sa.Column("proof_note", sa.Text(), nullable=True))

    tables = set(sa.inspect(bind).get_table_names())
    if "role_permissions" not in tables:
        op.create_table(
            "role_permissions",
            sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
            sa.Column("role", sa.String(length=32), nullable=False),
            sa.Column("permission", sa.String(length=64), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
            sa.UniqueConstraint("role", "permission", name="uq_role_permissions_role_permission"),
        )
        op.create_index("ix_role_permissions_role", "role_permissions", ["role"])
    if "user_store_access" not in tables:
        op.create_table(
            "user_store_access",
            sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
            sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
            sa.Column("store_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("stores.id", ondelete="CASCADE"), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
            sa.UniqueConstraint("user_id", "store_id", name="uq_user_store_access_user_store"),
        )
    if "store_service_areas" not in tables:
        op.create_table(
            "store_service_areas",
            sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
            sa.Column("store_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("stores.id", ondelete="CASCADE"), nullable=False),
            sa.Column("postal_code", sa.String(length=16), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
            sa.UniqueConstraint("store_id", "postal_code", name="uq_store_service_areas_store_postal"),
        )
    if "background_jobs" not in tables:
        op.create_table(
            "background_jobs",
            sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
            sa.Column("kind", sa.String(length=64), nullable=False),
            sa.Column("payload", sa.Text(), nullable=False, server_default="{}"),
            sa.Column("status", sa.String(length=32), nullable=False, server_default="pending"),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        )


def downgrade() -> None:
    bind = op.get_bind()
    tables = set(sa.inspect(bind).get_table_names())
    for name in ("background_jobs", "store_service_areas", "user_store_access", "role_permissions"):
        if name in tables:
            op.drop_table(name)

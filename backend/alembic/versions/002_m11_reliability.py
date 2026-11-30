"""QuickCart 1.1 coupon redemptions, service codes, assignment history.

Revision ID: 002_m11_reliability
Revises: 001_m1_foundation
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "002_m11_reliability"
down_revision: Union[str, None] = "001_m1_foundation"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    tables = set(inspector.get_table_names())

    if "stores" in tables:
        store_cols = {col["name"] for col in inspector.get_columns("stores")}
        if "service_postal_codes" not in store_cols:
            op.add_column("stores", sa.Column("service_postal_codes", sa.String(length=512), nullable=True))
            op.execute(
                "UPDATE stores SET service_postal_codes = '560034,560102' "
                "WHERE service_postal_codes IS NULL"
            )

    if "delivery_assignments" in tables:
        for constraint in inspector.get_unique_constraints("delivery_assignments"):
            if constraint.get("column_names") == ["order_id"] and constraint.get("name"):
                op.drop_constraint(constraint["name"], "delivery_assignments", type_="unique")

    if "coupon_redemptions" not in tables:
        op.create_table(
            "coupon_redemptions",
            sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
            sa.Column("coupon_id", postgresql.UUID(as_uuid=True), nullable=False),
            sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
            sa.Column("order_id", postgresql.UUID(as_uuid=True), nullable=False),
            sa.Column("redeemed_at", sa.DateTime(timezone=True), nullable=False),
            sa.ForeignKeyConstraint(["coupon_id"], ["coupons.id"], ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["order_id"], ["orders.id"], ondelete="CASCADE"),
            sa.PrimaryKeyConstraint("id"),
            sa.UniqueConstraint("order_id", name="uq_coupon_redemptions_order"),
        )
        op.create_index("ix_coupon_redemptions_coupon_id", "coupon_redemptions", ["coupon_id"])
        op.create_index("ix_coupon_redemptions_user_id", "coupon_redemptions", ["user_id"])


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    tables = set(inspector.get_table_names())
    if "coupon_redemptions" in tables:
        op.drop_index("ix_coupon_redemptions_user_id", table_name="coupon_redemptions")
        op.drop_index("ix_coupon_redemptions_coupon_id", table_name="coupon_redemptions")
        op.drop_table("coupon_redemptions")
    if "stores" in tables:
        store_cols = {col["name"] for col in inspector.get_columns("stores")}
        if "service_postal_codes" in store_cols:
            op.drop_column("stores", "service_postal_codes")

"""Allow a new delivery offer after a rejected assignment.

Revision ID: 004_assignment_reoffer
Revises: 003_m20_platform
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "004_assignment_reoffer"
down_revision: Union[str, None] = "003_m20_platform"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if "delivery_assignments" not in inspector.get_table_names():
        return
    indexes = {idx["name"]: idx for idx in inspector.get_indexes("delivery_assignments")}
    current = indexes.get("ix_delivery_assignments_order_id")
    if current and current.get("unique"):
        op.drop_index("ix_delivery_assignments_order_id", table_name="delivery_assignments")
        op.create_index("ix_delivery_assignments_order_id", "delivery_assignments", ["order_id"], unique=False)


def downgrade() -> None:
    pass

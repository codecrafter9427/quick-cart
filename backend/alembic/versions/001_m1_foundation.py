"""M1 foundation — full QuickCart schema.

Revision ID: 001_m1_foundation
Revises:
Create Date: 2025-11-30
"""

from typing import Sequence, Union

from alembic import op

from app.db.session import Base
import app.models  # noqa: F401 — register all tables on metadata

revision: str = "001_m1_foundation"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Create all M1 tables (hand-authored revision; schema defined in ORM models)."""
    bind = op.get_bind()
    Base.metadata.create_all(bind=bind)


def downgrade() -> None:
    bind = op.get_bind()
    Base.metadata.drop_all(bind=bind)
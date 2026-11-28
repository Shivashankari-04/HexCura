"""Initial schema (baseline from the SQLAlchemy models).

Revision ID: 0001
"""
from alembic import op

from app import models  # noqa: F401
from app.db import docstore  # noqa: F401
from app.db.sql import Base

revision = "0001"
down_revision = None


def upgrade() -> None:
    Base.metadata.create_all(bind=op.get_bind())


def downgrade() -> None:
    Base.metadata.drop_all(bind=op.get_bind())

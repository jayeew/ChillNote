"""Condition and media configuration for encouragements and rewards."""

from alembic import op
from backend.db import rules

revision = "0002"
down_revision = "0001"


def upgrade():
    rules.create(op.get_bind(), checkfirst=True)


def downgrade():
    rules.drop(op.get_bind(), checkfirst=True)

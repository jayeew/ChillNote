"""Editorial cloze question bank."""

from alembic import op
from backend.db import curated

revision = "0003"
down_revision = "0002"


def upgrade():
    curated.create(op.get_bind(), checkfirst=True)


def downgrade():
    curated.drop(op.get_bind(), checkfirst=True)

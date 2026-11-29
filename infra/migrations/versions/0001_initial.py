"""Create learning, catalog, session and content tables."""

from alembic import op
from backend.db import md

revision = "0001"
down_revision = None


def upgrade():
    md.create_all(op.get_bind(), checkfirst=True)


def downgrade():
    md.drop_all(op.get_bind(), checkfirst=True)

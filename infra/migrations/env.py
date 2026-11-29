from alembic import context
from backend.db import engine, md

with engine.begin() as connection:
    context.configure(connection=connection, target_metadata=md)
    with context.begin_transaction():
        context.run_migrations()

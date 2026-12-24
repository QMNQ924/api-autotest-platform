"""Add the batch run trigger to the native MySQL enum."""
import sqlalchemy as sa
from alembic import op

revision = "c891d65ef002"
down_revision = "7742532e5150"

old = sa.Enum("manual", "schedule", "ci", name="run_trigger")
new = sa.Enum("manual", "schedule", "ci", "batch", name="run_trigger")


def upgrade() -> None:
    # SQLite already stores the field as an unconstrained VARCHAR(8).
    if op.get_context().dialect.name == "mysql":
        op.alter_column("run", "trigger", existing_type=old, type_=new, existing_nullable=False)


def downgrade() -> None:
    runs = sa.table("run", sa.column("trigger", new))
    op.execute(runs.update().where(runs.c.trigger == "batch").values(trigger="manual"))
    if op.get_context().dialect.name == "mysql":
        op.alter_column("run", "trigger", existing_type=new, type_=old, existing_nullable=False)

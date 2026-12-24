"""Store one schedule per project and migrate the legacy trigger."""
import sqlalchemy as sa
from alembic import op

revision = "f23d71b248e0"
down_revision = "c891d65ef002"


def rename_trigger(before, after):
    def enum(*values):
        return sa.Enum("manual", *values, "ci", "batch", name="run_trigger")

    mysql = op.get_context().dialect.name == "mysql"
    both = enum(before, after)
    if mysql:
        op.alter_column("run", "trigger", existing_type=enum(before), type_=both, existing_nullable=False)
    # SQLite VARCHAR widths are advisory. Rebuilding run would cascade to run_result.
    runs = sa.table("run", sa.column("trigger", both))
    op.execute(runs.update().where(runs.c.trigger == before).values(trigger=after))
    if mysql:
        op.alter_column("run", "trigger", existing_type=both, type_=enum(after), existing_nullable=False)


def upgrade():
    rename_trigger("schedule", "scheduled")
    op.create_table(
        "schedule",
        sa.Column("project_id", sa.Integer, sa.ForeignKey("project.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("environment_id", sa.Integer, sa.ForeignKey("environment.id", ondelete="CASCADE"), nullable=False),
        sa.Column("frequency", sa.String(10), nullable=False),
        sa.Column("hour", sa.Integer, nullable=False),
        sa.Column("minute", sa.Integer, nullable=False),
        sa.Column("next_run_at", sa.DateTime, nullable=True),
    )
    op.create_index("ix_schedule_next_run_at", "schedule", ["next_run_at"])


def downgrade():
    op.drop_table("schedule")
    rename_trigger("scheduled", "schedule")

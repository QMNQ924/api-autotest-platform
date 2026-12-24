"""api_endpoint

Revision ID: 7742532e5150
Revises: 6b1031cfb216
Create Date: 2026-12-24 17:42:55.192574

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '7742532e5150'
down_revision: Union[str, Sequence[str], None] = '6b1031cfb216'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table('api_endpoint',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('project_id', sa.Integer(), nullable=False),
        sa.Column('method', sa.String(length=16), nullable=False),
        sa.Column('path', sa.String(length=2048), nullable=False),
        sa.Column('path_hash', sa.String(length=64), nullable=False),
        sa.Column('summary', sa.Text(), nullable=False),
        sa.Column('operation_id', sa.Text(), nullable=False),
        sa.Column('parameters', sa.JSON(), nullable=False),
        sa.Column('request_body', sa.JSON(), nullable=True),
        sa.Column('source', sa.String(length=16), nullable=False),
        sa.Column('default_case_id', sa.Integer(), nullable=True),
        sa.ForeignKeyConstraint(['default_case_id'], ['test_case.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['project_id'], ['project.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('default_case_id'),
        sa.UniqueConstraint('project_id', 'method', 'path_hash')
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_table('api_endpoint')

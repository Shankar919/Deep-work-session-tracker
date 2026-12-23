"""record the end of each pause

Revision ID: 20261222_02
Revises: 20261222_01
"""
from alembic import op
import sqlalchemy as sa

revision = "20261222_02"
down_revision = "20261222_01"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("interruptions", sa.Column("resumed_at", sa.DateTime(), nullable=True))


def downgrade():
    op.drop_column("interruptions", "resumed_at")

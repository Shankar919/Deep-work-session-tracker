"""match session tables to the public schema

Revision ID: 20261222_03
Revises: 20261222_02
"""
from alembic import op
import sqlalchemy as sa

revision = "20261222_03"
down_revision = "20261222_02"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "interruption_resumptions",
        sa.Column("interruption_id", sa.Integer(), primary_key=True),
        sa.Column("resumed_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(
            ["interruption_id"],
            ["interruptions.id"],
            ondelete="CASCADE",
        ),
    )
    op.execute(
        sa.text(
            "INSERT INTO interruption_resumptions (interruption_id, resumed_at) "
            "SELECT id, resumed_at FROM interruptions WHERE resumed_at IS NOT NULL"
        )
    )
    with op.batch_alter_table("interruptions") as batch_op:
        batch_op.drop_column("resumed_at")
    with op.batch_alter_table("sessions") as batch_op:
        batch_op.drop_column("interruption_count")
        batch_op.drop_column("resume_count")


def downgrade():
    with op.batch_alter_table("sessions") as batch_op:
        batch_op.add_column(sa.Column("interruption_count", sa.Integer(), nullable=False, server_default="0"))
        batch_op.add_column(sa.Column("resume_count", sa.Integer(), nullable=False, server_default="0"))
    with op.batch_alter_table("interruptions") as batch_op:
        batch_op.add_column(sa.Column("resumed_at", sa.DateTime(), nullable=True))
    op.execute(
        sa.text(
            "UPDATE interruptions SET resumed_at = "
            "(SELECT resumed_at FROM interruption_resumptions "
            "WHERE interruption_id = interruptions.id)"
        )
    )
    op.drop_table("interruption_resumptions")

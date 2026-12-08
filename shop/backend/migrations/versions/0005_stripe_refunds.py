"""Add durable Stripe refund attempts.

Revision ID: 0005_stripe_refunds
Revises: 0004_order_operations
"""
from alembic import op
import sqlalchemy as sa

revision = "0005_stripe_refunds"
down_revision = "0004_order_operations"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "stripe_refunds",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("order_id", sa.String(length=36), sa.ForeignKey("orders.id", ondelete="CASCADE"), nullable=False),
        sa.Column("idempotency_key", sa.String(length=128), nullable=False, unique=True),
        sa.Column("stripe_refund_id", sa.String(length=255), nullable=True, unique=True),
        sa.Column("amount_minor", sa.Integer(), nullable=False),
        sa.Column("currency", sa.String(length=3), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False, server_default="pending"),
        sa.Column("reason", sa.String(length=32), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_stripe_refunds_order_id", "stripe_refunds", ["order_id"])


def downgrade():
    op.drop_index("ix_stripe_refunds_order_id", table_name="stripe_refunds")
    op.drop_table("stripe_refunds")

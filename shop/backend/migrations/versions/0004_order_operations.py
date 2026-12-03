"""Add order fulfillment metadata and immutable operations audit events.

Revision ID: 0004_order_operations
Revises: 0003_payment_review
"""
from alembic import op
import sqlalchemy as sa

revision = "0004_order_operations"
down_revision = "0003_payment_review"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("orders", sa.Column("shipping_carrier", sa.String(length=80), nullable=True))
    op.add_column("orders", sa.Column("tracking_number", sa.String(length=120), nullable=True))
    op.add_column("orders", sa.Column("shipped_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("orders", sa.Column("refunded_minor", sa.Integer(), nullable=False, server_default="0"))
    op.create_table(
        "order_audit_events",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("order_id", sa.String(length=36), sa.ForeignKey("orders.id", ondelete="CASCADE"), nullable=False),
        sa.Column("actor", sa.String(length=80), nullable=False),
        sa.Column("action", sa.String(length=80), nullable=False),
        sa.Column("details", sa.Text(), nullable=False, server_default=""),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_order_audit_events_order_id", "order_audit_events", ["order_id"])


def downgrade():
    op.drop_index("ix_order_audit_events_order_id", table_name="order_audit_events")
    op.drop_table("order_audit_events")
    op.drop_column("orders", "refunded_minor")
    op.drop_column("orders", "shipped_at")
    op.drop_column("orders", "tracking_number")
    op.drop_column("orders", "shipping_carrier")

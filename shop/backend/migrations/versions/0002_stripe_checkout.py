"""Add Stripe Checkout and webhook idempotency state.

Revision ID: 0002_stripe_checkout
Revises: 0001_commerce_core
"""
from alembic import op
import sqlalchemy as sa

revision = "0002_stripe_checkout"
down_revision = "0001_commerce_core"
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table("orders") as batch:
        batch.alter_column("customer_name", existing_type=sa.String(160), nullable=True)
        batch.alter_column("customer_email", existing_type=sa.String(254), nullable=True)
        batch.alter_column("shipping_address", existing_type=sa.Text(), nullable=True)
        batch.add_column(sa.Column("stripe_checkout_session_id", sa.String(255), nullable=True))
        batch.add_column(sa.Column("stripe_checkout_url", sa.Text(), nullable=True))
        batch.add_column(sa.Column("stripe_payment_intent_id", sa.String(255), nullable=True))
        batch.add_column(sa.Column("paid_at", sa.DateTime(timezone=True), nullable=True))
        batch.add_column(sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True))
        batch.create_unique_constraint("uq_orders_stripe_checkout_session_id", ["stripe_checkout_session_id"])
    op.create_index("ix_orders_stripe_payment_intent_id", "orders", ["stripe_payment_intent_id"])
    op.create_table(
        "stripe_webhook_events",
        sa.Column("id", sa.String(255), primary_key=True),
        sa.Column("event_type", sa.String(120), nullable=False),
        sa.Column("processing_status", sa.String(24), nullable=False, server_default="received"),
        sa.Column("received_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("processed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("error_code", sa.String(80), nullable=True),
    )


def downgrade():
    op.drop_table("stripe_webhook_events")
    op.drop_index("ix_orders_stripe_payment_intent_id", table_name="orders")
    with op.batch_alter_table("orders") as batch:
        batch.drop_constraint("uq_orders_stripe_checkout_session_id", type_="unique")
        batch.drop_column("updated_at")
        batch.drop_column("paid_at")
        batch.drop_column("stripe_payment_intent_id")
        batch.drop_column("stripe_checkout_url")
        batch.drop_column("stripe_checkout_session_id")
        batch.alter_column("shipping_address", existing_type=sa.Text(), nullable=False)
        batch.alter_column("customer_email", existing_type=sa.String(254), nullable=False)
        batch.alter_column("customer_name", existing_type=sa.String(160), nullable=False)

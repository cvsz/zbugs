"""Add manual review marker for payment/inventory exceptions.

Revision ID: 0003_payment_review
Revises: 0002_stripe_checkout
"""
from alembic import op
import sqlalchemy as sa

revision = "0003_payment_review"
down_revision = "0002_stripe_checkout"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("orders", sa.Column("manual_review_required", sa.Boolean(), nullable=False, server_default=sa.false()))


def downgrade():
    op.drop_column("orders", "manual_review_required")

"""user_job_reviews.research_guidance — the user's steer for company research

Research on an ambiguous company name ("Interface") could write up the wrong
business, and regenerating repeated the mistake. This holds what the user says
to set it right ("the company is interface.ai"). On the review, not the shared
job: two users can have the same job and different hints.

Revision ID: 0041
Revises: 0040
Create Date: 2026-12-16
"""
import sqlalchemy as sa
from alembic import op

revision = "0041"
down_revision = "0040"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("user_job_reviews", sa.Column("research_guidance", sa.Text(), nullable=True))


def downgrade() -> None:
    op.drop_column("user_job_reviews", "research_guidance")

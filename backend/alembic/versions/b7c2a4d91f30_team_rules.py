"""team rules: job approval, verified users, cancelled applications, session versions

Revision ID: b7c2a4d91f30
Revises: e1f92dc06985
Create Date: 2026-12-18 20:30:00
"""
from typing import Sequence, Union

from alembic import op

revision: str = "b7c2a4d91f30"
down_revision: Union[str, None] = "e1f92dc06985"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

UPGRADE = (
    "ALTER TABLE users ADD COLUMN is_verified BOOLEAN DEFAULT false NOT NULL",
    "ALTER TABLE users ADD COLUMN token_version INTEGER DEFAULT 0 NOT NULL",
    "ALTER TABLE jobs ADD COLUMN review_note TEXT DEFAULT '' NOT NULL",
    "ALTER TABLE jobs DROP CONSTRAINT ck_jobs_status_valid",
    "ALTER TABLE jobs ADD CONSTRAINT ck_jobs_status_valid "
    "CHECK (status IN ('pending','open','in_progress','completed','closed','rejected'))",
    # Jobs that are already public stay public; only new ones wait for approval.
    "ALTER TABLE jobs ALTER COLUMN status SET DEFAULT 'pending'",
    "UPDATE jobs SET tokens_required = 5 WHERE status = 'open'",
    "ALTER TABLE applications DROP CONSTRAINT ck_applications_status_valid",
    "ALTER TABLE applications ADD CONSTRAINT ck_applications_status_valid "
    "CHECK (status IN ('under_review','shortlisted','accepted','rejected','withdrawn','cancelled'))",
    # Applicants left waiting on jobs that already chose someone.
    "UPDATE applications SET status = 'cancelled' WHERE status IN ('under_review','shortlisted') "
    "AND job_id IN (SELECT id FROM jobs WHERE status IN ('in_progress','completed'))",
)

DOWNGRADE = (
    "UPDATE applications SET status = 'rejected' WHERE status = 'cancelled'",
    "ALTER TABLE applications DROP CONSTRAINT ck_applications_status_valid",
    "ALTER TABLE applications ADD CONSTRAINT ck_applications_status_valid "
    "CHECK (status IN ('under_review','shortlisted','accepted','rejected','withdrawn'))",
    "UPDATE jobs SET status = 'closed' WHERE status IN ('pending','rejected')",
    "ALTER TABLE jobs ALTER COLUMN status SET DEFAULT 'open'",
    "ALTER TABLE jobs DROP CONSTRAINT ck_jobs_status_valid",
    "ALTER TABLE jobs ADD CONSTRAINT ck_jobs_status_valid "
    "CHECK (status IN ('open','in_progress','completed','closed'))",
    "ALTER TABLE jobs DROP COLUMN review_note",
    "ALTER TABLE users DROP COLUMN token_version",
    "ALTER TABLE users DROP COLUMN is_verified",
)


def upgrade() -> None:
    for statement in UPGRADE:
        op.execute(statement)


def downgrade() -> None:
    for statement in DOWNGRADE:
        op.execute(statement)

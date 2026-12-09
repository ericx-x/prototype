"""store emails as case-insensitive citext

Revision ID: 0003_citext_email
Revises: 0002_token_version
Create Date: 2026-12-08
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0003_citext_email"
down_revision: str | None = "0002_token_version"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

INDEX = "ix_user_email"


def upgrade() -> None:
    # citext makes both lookups and the unique index case-insensitive, so the
    # invariant holds even if application code forgets to normalise.
    op.execute("CREATE EXTENSION IF NOT EXISTS citext")
    op.drop_index(INDEX, table_name="user")
    op.execute(
        'ALTER TABLE "user" ALTER COLUMN email TYPE citext USING email::citext'
    )
    op.create_index(INDEX, "user", ["email"], unique=True)


def downgrade() -> None:
    op.drop_index(INDEX, table_name="user")
    op.execute(
        'ALTER TABLE "user" ALTER COLUMN email TYPE varchar(255) '
        "USING email::varchar"
    )
    op.create_index(INDEX, "user", ["email"], unique=True)

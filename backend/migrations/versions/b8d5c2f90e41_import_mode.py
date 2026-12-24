"""mode of an import job

Revision ID: b8d5c2f90e41
Revises: f3c9b1d47a82
Create Date: 2026-11-25 10:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "b8d5c2f90e41"
down_revision: str | Sequence[str] | None = "f3c9b1d47a82"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "import_job",
        sa.Column(
            "mode",
            sa.String(length=40),
            nullable=False,
            server_default=sa.text("'full'"),
        ),
    )


def downgrade() -> None:
    op.drop_column("import_job", "mode")

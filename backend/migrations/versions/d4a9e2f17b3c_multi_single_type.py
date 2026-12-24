"""a Genius single release is a multi-single; a true single is a song with no album

Revision ID: d4a9e2f17b3c
Revises: b7c1d93a4e52
Create Date: 2026-11-15 07:30:00.000000

"""

from collections.abc import Sequence

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "d4a9e2f17b3c"
down_revision: str | Sequence[str] | None = "b7c1d93a4e52"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # The type is a text column: the value changes, the schema does not. Hand edits move with the releases.
    op.execute("UPDATE album SET album_type = 'multi_single' WHERE album_type = 'single'")
    op.execute("UPDATE album_edit SET album_type = 'multi_single' WHERE album_type = 'single'")


def downgrade() -> None:
    op.execute("UPDATE album SET album_type = 'single' WHERE album_type = 'multi_single'")
    op.execute("UPDATE album_edit SET album_type = 'single' WHERE album_type = 'multi_single'")

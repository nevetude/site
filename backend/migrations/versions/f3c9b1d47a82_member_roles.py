"""roles of a member in a group

Revision ID: f3c9b1d47a82
Revises: d4a9e2f17b3c
Create Date: 2026-11-23 10:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "f3c9b1d47a82"
down_revision: str | Sequence[str] | None = "d4a9e2f17b3c"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

VIEW = """
CREATE VIEW artist_member_view AS SELECT
    m.group_id,
    m.member_id,
    coalesce(e.position, m.position) AS position,
    coalesce(e.roles, ARRAY[]::text[]) AS roles,
    e.start_album_id,
    e.start_song_id,
    e.end_album_id,
    e.end_song_id,
    coalesce(sa.release_date, ss.release_date, e.start_date) AS starts_on,
    CASE WHEN sa.release_date IS NOT NULL THEN sa.release_date_precision
         WHEN ss.release_date IS NOT NULL THEN ss.release_date_precision
         ELSE e.start_precision END AS starts_precision,
    coalesce(ea.release_date, es.release_date, e.end_date) AS ends_on,
    CASE WHEN ea.release_date IS NOT NULL THEN ea.release_date_precision
         WHEN es.release_date IS NOT NULL THEN es.release_date_precision
         ELSE e.end_precision END AS ends_precision,
    coalesce(e.has_left, false) AS has_left
FROM artist_member m
LEFT JOIN artist_member_edit e ON e.group_id = m.group_id AND e.member_id = m.member_id
LEFT JOIN album_view sa ON sa.id = e.start_album_id
LEFT JOIN song_view ss ON ss.id = e.start_song_id
LEFT JOIN album_view ea ON ea.id = e.end_album_id
LEFT JOIN song_view es ON es.id = e.end_song_id
WHERE NOT coalesce(e.removed, false)
"""

OLD_VIEW = VIEW.replace("    coalesce(e.roles, ARRAY[]::text[]) AS roles,\n", "")


def upgrade() -> None:
    op.add_column(
        "artist_member_edit",
        sa.Column(
            "roles",
            postgresql.ARRAY(sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'"),
        ),
    )
    op.execute("DROP VIEW artist_member_view")
    op.execute(VIEW)


def downgrade() -> None:
    op.execute("DROP VIEW artist_member_view")
    op.drop_column("artist_member_edit", "roles")
    op.execute(OLD_VIEW)

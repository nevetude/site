"""A group file in the database: the members of the group and the time of each (see `groups.py`)."""

from typing import TYPE_CHECKING

from sqlalchemy import select

from music_backend.editing import Boundary, MemberSpec, replace_members
from music_backend.enums import ArtistRole
from music_backend.groups import Group, parse_partial_date
from music_backend.models import Artist, ArtistMemberView

if TYPE_CHECKING:
    from sqlalchemy.ext.asyncio import AsyncSession


def _boundary(text: str | None) -> Boundary | None:
    if text is None:
        return None
    day, precision = parse_partial_date(text)
    return Boundary(date=day, precision=precision)


async def apply_group(session: AsyncSession, group: Group) -> None:
    """Makes the members of the group in the database what its file says, in the order of the file. A member that is
    not in the database (the import of that member failed) is left out; one that Genius lists and the file does not is
    hidden. A member without a Genius id (a name put by hand, see `api.artists.resolve_artist`) is not in the file and
    is kept after the ones the file lists."""
    ids = dict(
        (
            await session.execute(
                select(Artist.genius_id, Artist.id).where(
                    Artist.genius_id.in_([group.genius_id, *(m.genius_id for m in group.members)])
                )
            )
        ).all()
    )
    group_id = ids.get(group.genius_id)
    if group_id is None:
        return
    local = (
        await session.execute(
            select(
                ArtistMemberView.member_id,
                ArtistMemberView.roles,
                ArtistMemberView.start_album_id,
                ArtistMemberView.start_song_id,
                ArtistMemberView.starts_on,
                ArtistMemberView.starts_precision,
                ArtistMemberView.end_album_id,
                ArtistMemberView.end_song_id,
                ArtistMemberView.ends_on,
                ArtistMemberView.ends_precision,
                ArtistMemberView.has_left,
            )
            .join(Artist, Artist.id == ArtistMemberView.member_id)
            .where(ArtistMemberView.group_id == group_id, Artist.genius_id.is_(None))
            .order_by(ArtistMemberView.position.nulls_last(), ArtistMemberView.member_id)
        )
    ).all()
    await replace_members(
        session,
        group_id,
        [
            MemberSpec(
                ids[m.genius_id],
                _boundary(m.start),
                _boundary(m.end),
                m.has_left,
                roles=list(m.roles),
            )
            for m in group.members
            if m.genius_id in ids and m.genius_id != group.genius_id
        ]
        + [
            MemberSpec(
                row.member_id,
                Boundary(
                    row.start_album_id, row.start_song_id, row.starts_on, row.starts_precision
                ),
                Boundary(row.end_album_id, row.end_song_id, row.ends_on, row.ends_precision),
                row.has_left,
                roles=[ArtistRole(role) for role in row.roles],
            )
            for row in local
        ],
    )

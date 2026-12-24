from typing import TYPE_CHECKING, Any

from sqlalchemy import select

from music_backend.bio import parse_bio
from music_backend.enums import ArtistType, ImportKind, ImportMode, ImportState
from music_backend.imports.common import (
    Context,
    Follow,
    Task,
    add_if_missing,
    description_of,
    get_or_create_artist_stub,
    log_changes,
    upsert,
)
from music_backend.models import Artist, ArtistAlias, ArtistMember

if TYPE_CHECKING:
    from collections.abc import Mapping

    from sqlalchemy.ext.asyncio import AsyncSession


def related_artists(raw: Mapping[str, Any], relationship_type: str) -> list[dict[str, Any]]:
    """Artists on one side of `artist_relationships`: "members" (of a group) or "member_of" (groups)."""
    return next(
        (
            relation["artists"]
            for relation in raw["artist_relationships"]
            if relation["relationship_type"] == relationship_type
        ),
        [],
    )


async def handle_artist(
    ctx: Context,
    session: AsyncSession,
    task: Task,
    *,
    member_discographies: bool = False,
) -> list[Task]:
    """The artist, its aliases and its group links. `follow` says which links to walk (see `Follow`).
    The walk goes one step up and all the way down, so that no person stays a stub (only groups may): the groups of an
    artist found anywhere are imported with their members; the members walk only down (a group among them brings its
    own members), and the other groups of a member stay stubs. What it found is shown by `Progress.tree`.
    """
    raw = (await ctx.get(f"/artists/{task.genius_id}"))["artist"]
    members, groups = related_artists(raw, "members"), related_artists(raw, "member_of")
    components = raw["name_components"]  # Genius splits artist names itself

    description = description_of(raw["description"]["dom"])
    bio = parse_bio(description)
    artist, changes = await upsert(
        session,
        Artist,
        task.genius_id,
        {
            "name": raw["name"],
            "base_name": components["base_name"],
            "disambiguator": components["disambiguator"],
            # Genius gives no artist type: members mean a group, everyone else is a person by default.
            "artist_type": ArtistType.GROUP if members else ArtistType.PERSON,
            "description": description,
            "real_name": bio.real_name if bio else None,
            "genius_url": raw["url"],
            "cover_url": raw["image_url"],
            "is_verified": raw["is_verified"],
            "is_meme_verified": raw["is_meme_verified"],
            "followers_count": raw["followers_count"],
            "import_state": ImportState.FULL,
        },
    )

    # Base keeps no links to the people it did not read: they would be stubs.
    if task.mode is not ImportMode.BASE:
        for position, member in enumerate(members, start=1):
            stub = await get_or_create_artist_stub(session, member)
            await add_if_missing(
                session,
                ArtistMember,
                {"group_id": artist.id, "member_id": stub.id},
                position=position,
            )
        for group in groups:
            stub = await get_or_create_artist_stub(session, group, ArtistType.GROUP)
            await add_if_missing(
                session, ArtistMember, {"group_id": stub.id, "member_id": artist.id}
            )
    if added := await _add_aliases(session, artist.id, raw["alternate_names"]):
        changes["aliases_added"] = [[], added]

    await log_changes(session, "artist", artist, raw, changes)
    queued: list[Task] = []
    if Follow.MEMBERS in task.follow:
        queued += [
            Task(
                ImportKind.DISCOGRAPHY
                if member_discographies
                and task.mode is ImportMode.FULL
                and (task.discography_members is None or a["id"] in task.discography_members)
                else ImportKind.ARTIST,
                a["id"],
                Follow.MEMBERS | Follow.RELATED,
                mode=task.mode,
                name=a["name"],
            )
            for a in members
        ]
    if Follow.GROUPS in task.follow:
        queued += [
            Task(ImportKind.ARTIST, a["id"], Follow.MEMBERS, mode=task.mode, name=a["name"])
            for a in groups
        ]
    return queued


async def handle_discography(ctx: Context, session: AsyncSession, task: Task) -> list[Task]:
    """The artist first (with the walk over its members and groups), then the list of its newest albums
    (all, or `limit`), then the list of its songs as one last unit. In Full, members walked downward are
    discographies too; groups walked upward are artist pages only. The tasks returned are the units of the
    job: what the artist walk found, then each album, then the songs. The lists themselves write nothing."""
    base = task.mode is ImportMode.BASE
    artist = Task(
        ImportKind.ARTIST,
        task.genius_id,
        Follow.NONE if base else task.follow,
        mode=task.mode,
        discography_members=task.discography_members,
    )
    queued = await handle_artist(
        ctx.for_task(artist), session, artist, member_discographies=not base
    )
    albums: list[dict[str, Any]] = []
    page: int | None = 1
    while page and (task.limit is None or len(albums) < task.limit):
        data = await ctx.get(
            f"/artists/{task.genius_id}/albums",
            {"per_page": 50, "page": page},
        )
        albums += data["albums"]
        page = data["next_page"]
    return [
        *queued,
        *(
            Task(
                ImportKind.ALBUM,
                a["id"],
                Follow.NONE if base else Follow.ALL,
                owner=task.genius_id,
                mode=task.mode,
                name=a["name"],
            )
            for a in albums[: task.limit]
        ),
        Task(
            ImportKind.SINGLES,
            task.genius_id,
            Follow.NONE if base else Follow.ALL,
            owner=task.genius_id,
            mode=task.mode,
        ),
    ]


async def handle_singles(ctx: Context, _session: AsyncSession, task: Task) -> list[Task]:
    """The list of the artist's songs: every song becomes a task. The albums ran before this unit, so
    their songs are in full already and pass by without a request; what is left to read is the songs no
    album brought — the singles of the artist. Base keeps the songs of the artist, not the ones it is
    only featured in."""
    songs: list[Task] = []
    base = task.mode is ImportMode.BASE
    page: int | None = 1
    while page:
        data = await ctx.get(
            f"/artists/{task.genius_id}/songs",
            {"per_page": 50, "page": page},
        )
        songs += [
            Task(
                ImportKind.SONG,
                s["id"],
                Follow.NONE if base else task.follow,
                owner=task.owner,
                mode=task.mode,
                name=s["title"],
            )
            for s in data["songs"]
            if not base or _primary(s, task.genius_id)
        ]
        page = data["next_page"]
    return songs


def _primary(song: Mapping[str, Any], artist_id: int) -> bool:
    """The list names the primary artists when it has them; otherwise the song is read and checked."""
    artists = song.get("primary_artists")
    return artists is None or any(artist["id"] == artist_id for artist in artists)


async def _add_aliases(session: AsyncSession, artist_id: int, names: list[str]) -> list[str]:
    """Add aliases that are missing; existing ones (possibly typed by hand) are never removed."""
    known = set(
        await session.scalars(select(ArtistAlias.name).where(ArtistAlias.artist_id == artist_id))
    )
    added = [name for name in dict.fromkeys(names) if name not in known]
    session.add_all(ArtistAlias(artist_id=artist_id, name=name) for name in added)
    return added

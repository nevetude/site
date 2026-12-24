"""The artist list of the home page (a test feature: it may go away, so it stands on its own).

The server answers with facts and filters on facts; which of them make a "block" on the page is the
client's decision.
"""

from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel
from sqlalchemy import (
    ColumnElement,
    Subquery,
    and_,
    distinct,
    exists,
    func,
    not_,
    or_,
    select,
    union,
)
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from music_backend.api.deps import EditorDep, SessionDep, UserDep
from music_backend.api.names import artist_name
from music_backend.api.queries import (
    album_roles,
    artist_ref_columns,
    count,
    ordering,
    song_roles,
)
from music_backend.api.schemas import ArtistRef, Page, PagingDep, RolesQuery
from music_backend.enums import ArtistType, ImportKind, ImportMode, ImportState, JobStatus
from music_backend.genius_search import best_artist, found_artists
from music_backend.imports.client import GeniusError
from music_backend.imports.common import get_or_create_artist_stub
from music_backend.models import (
    Artist,
    ArtistAlias,
    ArtistMemberView,
    ArtistView,
    ImportJob,
    Nickname,
    NicknameSpelling,
    SongArtistView,
)

router = APIRouter(prefix="/api/v1/artists", tags=["artists"])


class ArtistFilters(BaseModel):
    q: str | None = None  # the name, an alias, a nickname or a spelling has it in them
    import_state: ImportState | None = None
    is_group: bool | None = None
    # Whether an import of the artist's discography was started by hand and has not failed since.
    discography_imported: bool | None = None


class ArtistResolveIn(BaseModel):
    name: str
    # Keep the name as a local artist when Genius has no artist for it (the roster gets the row all the same).
    create: bool = False
    # The Genius hit already picked from the search: the search is not made again, the hit is kept as it is.
    genius_id: int | None = None
    image_url: str | None = None
    url: str | None = None


class ArtistCard(BaseModel):
    id: int
    genius_id: int | None
    base_name: str
    cover_url: str | None
    genius_url: str | None
    is_verified: bool | None
    followers_count: int | None
    tracks_count: int  # songs on which the artist is a primary or a featured artist
    artist_type: ArtistType | None
    import_state: ImportState


class RoleCount(BaseModel):
    role: str
    artists: int


def _named(q: str) -> ColumnElement[bool]:
    """The artists named, aliased, nicknamed or spelled with `q`.

    The matched ids are collected once into a union: the same conditions checked per row of the outer query push its
    cost over the JIT optimization threshold, and the JIT then takes a second and a half on every search."""
    like = f"%{q}%"
    other = aliased(ArtistView)
    matched = union(
        select(other.id).where(other.base_name.ilike(like)),
        select(ArtistAlias.artist_id).where(ArtistAlias.name.ilike(like)),
        select(Nickname.artist_id).where(Nickname.name.ilike(like)),
        select(Nickname.artist_id)
        .join(NicknameSpelling, NicknameSpelling.nickname_id == Nickname.id)
        .where(NicknameSpelling.text.ilike(like)),
    ).subquery()
    return ArtistView.id.in_(select(matched.c[0]))


def _conditions(filters: ArtistFilters) -> list[ColumnElement[bool]]:
    where: list[ColumnElement[bool]] = []
    if filters.q is not None and filters.q.strip():
        where.append(_named(filters.q.strip()))
    if filters.import_state is not None:
        where.append(ArtistView.import_state == filters.import_state)
    if filters.is_group is True:
        where.append(ArtistView.artist_type.in_((ArtistType.GROUP, ArtistType.COLLECTIVE)))
    elif filters.is_group is False:
        where.append(
            or_(
                ArtistView.artist_type.is_(None),
                ArtistView.artist_type.not_in((ArtistType.GROUP, ArtistType.COLLECTIVE)),
            )
        )
    if filters.discography_imported is not None:
        # A job counts from the moment it runs, not from its success: an artist is imported while its job runs and
        # leaves the block when the run failed or was cancelled (a job that never began did not import anything).
        started = (JobStatus.RUNNING, JobStatus.SUCCEEDED)
        own = exists().where(
            ImportJob.kind == ImportKind.DISCOGRAPHY,
            ImportJob.status.in_(started),
            ImportJob.genius_id == ArtistView.genius_id,
        )
        # A full import of a group walks the discographies of its members: each of them is imported as well.
        member = (
            select(ArtistMemberView.member_id)
            .join(Artist, Artist.id == ArtistMemberView.group_id)
            .join(
                ImportJob,
                and_(
                    ImportJob.genius_id == Artist.genius_id,
                    ImportJob.kind == ImportKind.DISCOGRAPHY,
                    ImportJob.mode == ImportMode.FULL,
                    ImportJob.status.in_(started),
                ),
            )
            .where(ArtistMemberView.member_id == ArtistView.id)
            .exists()
        )
        imported = or_(own, member)
        where.append(imported if filters.discography_imported else not_(imported))
    return where


def _artist_roles() -> Subquery:
    """(artist_id, role) for every role an artist has, in songs and in albums."""
    songs, albums = song_roles(), album_roles()
    return union(
        select(songs.c.artist_id, songs.c.role), select(albums.c.artist_id, albums.c.role)
    ).subquery("artist_role")


@router.get("")
async def list_artists(
    filters: Annotated[ArtistFilters, Depends()],
    paging: PagingDep,
    session: SessionDep,
    _: UserDep,
    roles: RolesQuery,
    sort: Literal["name", "followers", "tracks"] = "name",
    order: Literal["asc", "desc"] | None = None,
) -> Page[ArtistCard]:
    """Artists matching all the filters and having every one of `roles` (all of them, not any)."""
    tracks = (
        select(func.count(distinct(SongArtistView.song_id)))
        .where(SongArtistView.artist_id == ArtistView.id)
        .correlate(ArtistView)
        .scalar_subquery()
    )
    artist_roles = _artist_roles()
    where = _conditions(filters)
    where += [
        exists().where(artist_roles.c.artist_id == ArtistView.id, artist_roles.c.role == role)
        for role in roles
    ]
    current = artist_name(ArtistView.id)  # the name the artist has now
    name_key = func.lower(current)
    keys = {
        "name": (name_key, "asc"),
        "followers": (ArtistView.followers_count, "desc"),
        "tracks": (tracks, "desc"),
    }

    rows = await session.execute(
        select(
            ArtistView.id,
            ArtistView.genius_id,
            current.label("base_name"),
            ArtistView.cover_url,
            ArtistView.genius_url,
            ArtistView.is_verified,
            ArtistView.followers_count,
            tracks.label("tracks_count"),
            ArtistView.artist_type,
            ArtistView.import_state,
        )
        .where(*where)
        .order_by(ordering(keys, sort, order), name_key, ArtistView.id)
        .limit(paging.limit)
        .offset(paging.offset)
    )
    total = await count(session, select(ArtistView.id).where(*where))
    return Page.of([ArtistCard(**row._mapping) for row in rows], total, paging)


@router.get("/search")
async def search_artists(
    q: str, session: SessionDep, _: UserDep, limit: Annotated[int, Query(ge=1, le=50)] = 10
) -> list[ArtistRef]:
    """The artists of the library whose name has `q` in it: the name Genius gave, an alias, a nickname or a spelling of
    one. For picking an artist to put in a group; an artist that is not in the library is found on Genius and imported."""
    name = artist_name(ArtistView.id)
    rows = await session.execute(
        select(*artist_ref_columns(name)).where(_named(q)).order_by(func.lower(name)).limit(limit)
    )
    return [ArtistRef.model_validate(row, from_attributes=True) for row in rows]


# How many search hits are opened for their alternate names when the typed name fits none of the hits themselves.
PAGES_READ = 3


async def _artist_by_pages(
    request: Request, hits: list[dict[str, Any]], name: str
) -> dict[str, Any] | None:
    """The artist among the first hits that is also known by `name`: a search hit does not carry the other names
    (Dominic Lord: A$AP Dom), the artist page does."""
    for hit in hits:
        try:
            page = await request.app.state.genius.get(f"/artists/{hit['id']}")
        except GeniusError:
            continue  # another hit may still fit
        artist = (page or {}).get("artist")
        if isinstance(artist, dict) and best_artist([artist], name) is not None:
            return artist
    return None


async def _local_artist(session: AsyncSession, name: str) -> Artist:
    """The artist of the library that `name` stands for when Genius has no artist for it: the one made by hand
    already, or a new one. It is kept only here (no Genius id): nothing is imported for it, and it is not in the
    group file."""
    artist = await session.scalar(
        select(Artist).where(
            Artist.genius_id.is_(None), func.lower(Artist.base_name) == name.lower()
        )
    )
    if artist is None:
        artist = Artist(name=name, base_name=name)
        session.add(artist)
        await session.flush()
    return artist


@router.post("/resolve")
async def resolve_artist(
    body: ArtistResolveIn, request: Request, session: SessionDep, _: EditorDep
) -> ArtistRef | None:
    """The artist a name typed in a roster stands for: one of the library already, or one kept as a stub from Genius.
    With `genius_id`, the hit picked from the search is used as it is (no search is made again). With `create`, a
    name Genius does not know either becomes a local artist (no Genius id) and is returned; without it, such a name
    gives None."""
    name = body.name.strip()
    if not name:
        return None
    if body.genius_id is not None:
        artist = await get_or_create_artist_stub(
            session,
            {
                "id": body.genius_id,
                "name": name,
                "image_url": body.image_url,
                "url": body.url,
            },
        )
        await session.commit()
        return ArtistRef.model_validate(artist, from_attributes=True)
    try:
        data = await request.app.state.genius.get("/search/artists", {"q": name})
    except GeniusError as error:
        raise HTTPException(502, str(error)) from error
    hits = found_artists(data)
    found = best_artist(hits, name)
    if found is None:
        found = await _artist_by_pages(request, hits[:PAGES_READ], name)
    if found is None:
        if not body.create:
            return None
        artist = await _local_artist(session, name)
    else:
        artist = await get_or_create_artist_stub(session, found)
    await session.commit()
    return ArtistRef.model_validate(artist, from_attributes=True)


@router.get("/roles")
async def list_artist_roles(
    filters: Annotated[ArtistFilters, Depends()],
    session: SessionDep,
    _: UserDep,
    limit: Annotated[int, Query(ge=1, le=200)] = 40,
) -> list[RoleCount]:
    """The roles found among the artists matching the filters, the most common first."""
    artist_roles = _artist_roles()
    count = func.count(distinct(artist_roles.c.artist_id))
    rows = await session.execute(
        select(artist_roles.c.role, count.label("artists"))
        .join(ArtistView, ArtistView.id == artist_roles.c.artist_id)
        .where(*_conditions(filters))
        .group_by(artist_roles.c.role)
        .order_by(count.desc(), artist_roles.c.role)
        .limit(limit)
    )
    return [RoleCount(role=role, artists=artists) for role, artists in rows]

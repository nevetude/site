"""The favorite artists and groups of the Lists page, in a database of their own.

Favorites are marked by hand and outlive the library: `make reset` rebuilds only the library, so the row keeps the name
and the cover the artist had when it was marked. While the artist is in the library, the page shows its current name and
cover and puts it in Groups or Artists by its current type.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Literal, cast

from sqlalchemy import (
    BigInteger,
    Identity,
    Integer,
    String,
    case,
    delete,
    func,
    select,
    text,
    update,
)
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from music_backend.collectives import Store, make_database
from music_backend.enums import ArtistType

if TYPE_CHECKING:
    from music_backend.models import ArtistView

type FavoriteKind = Literal["group", "label", "artist"]


class FavoriteBase(DeclarativeBase):
    pass


class FavoriteArtist(FavoriteBase):
    __tablename__ = "favorite_artist"

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    genius_id: Mapped[int] = mapped_column(BigInteger, unique=True)
    base_name: Mapped[str] = mapped_column(String)
    cover_url: Mapped[str | None] = mapped_column(String)
    kind: Mapped[str] = mapped_column(String)
    sort_order: Mapped[int] = mapped_column(Integer, default=0)


def kind_of(artist_type: ArtistType | None) -> FavoriteKind:
    if artist_type in (ArtistType.GROUP, ArtistType.COLLECTIVE):
        return "group"
    if artist_type is ArtistType.LABEL:
        return "label"
    return "artist"


async def save(store: Store, artist: ArtistView) -> None:
    """A favorite is one artist: marking it again refreshes the copy and its category, not its place."""
    genius_id = cast("int", artist.genius_id)  # the API rejects an artist without a Genius id
    kind = kind_of(artist.artist_type)
    async with store.sessions() as db:
        row = await db.scalar(select(FavoriteArtist).where(FavoriteArtist.genius_id == genius_id))
        if row is None:
            last = await db.scalar(
                select(func.max(FavoriteArtist.sort_order)).where(FavoriteArtist.kind == kind)
            )
            db.add(
                FavoriteArtist(
                    genius_id=genius_id,
                    base_name=artist.base_name,
                    cover_url=artist.cover_url,
                    kind=kind,
                    sort_order=(last or 0) + 1,
                )
            )
        else:
            row.base_name = artist.base_name
            row.cover_url = artist.cover_url
            row.kind = kind
        await db.commit()


async def remove(store: Store, genius_id: int) -> None:
    async with store.sessions() as db:
        await db.execute(delete(FavoriteArtist).where(FavoriteArtist.genius_id == genius_id))
        await db.commit()


async def reorder(store: Store, kind: FavoriteKind, ids: list[int]) -> None:
    if not ids:
        return
    order = case(
        {genius_id: index for index, genius_id in enumerate(ids, start=1)},
        value=FavoriteArtist.genius_id,
    )
    async with store.sessions() as db:
        await db.execute(
            update(FavoriteArtist)
            .where(FavoriteArtist.genius_id.in_(ids), FavoriteArtist.kind == kind)
            .values(sort_order=order)
        )
        await db.commit()


async def open_store(url: str) -> Store:
    """The database and its table, made here and not by a migration: it stands outside the library's migrations."""
    await make_database(url)
    engine = create_async_engine(url, pool_pre_ping=True)
    async with engine.begin() as conn:
        await conn.run_sync(FavoriteBase.metadata.create_all)
        # The first version had one flag for groups; a label got a category of its own later.
        legacy = await conn.scalar(
            text(
                "SELECT 1 FROM information_schema.columns "
                "WHERE table_name = 'favorite_artist' AND column_name = 'is_group'"
            )
        )
        if legacy:
            await conn.execute(
                text("ALTER TABLE favorite_artist ADD COLUMN IF NOT EXISTS kind varchar")
            )
            await conn.execute(
                text(
                    "UPDATE favorite_artist SET kind = CASE WHEN is_group THEN 'group' "
                    "ELSE 'artist' END WHERE kind IS NULL"
                )
            )
            await conn.execute(text("ALTER TABLE favorite_artist ALTER COLUMN kind SET NOT NULL"))
            await conn.execute(text("ALTER TABLE favorite_artist DROP COLUMN is_group"))
    return Store(engine, async_sessionmaker(engine, expire_on_commit=False))

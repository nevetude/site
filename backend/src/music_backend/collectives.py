"""The collectives of the library, kept in a database of their own.

A collective is an artist of the library (`artist_type = 'collective'`), but the list is made by hand and outlives a
clean library: `make reset` rebuilds the database of the library, `make reset-collectives` empties this one. The store
keeps a full copy of every such artist (the table is the library's `artist` table) so the page needs nothing from the
library; an artist that the library has is shown with the name and the cover it has now.
"""

from dataclasses import dataclass
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, Integer, MetaData, delete, func, select, text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from music_backend.enums import ArtistType
from music_backend.models.base import (
    NAMING_CONVENTION,
    GeniusEntity,
    IdMixin,
    Named,
    Timestamps,
)
from music_backend.models.catalog import ArtistColumns
from music_backend.models.views import ArtistView

if TYPE_CHECKING:
    from sqlalchemy.ext.asyncio import AsyncSession


class CollectiveBase(DeclarativeBase):
    metadata = MetaData(naming_convention=NAMING_CONVENTION)
    type_annotation_map = {datetime: DateTime(timezone=True)}  # noqa: RUF012


class CollectiveArtist(CollectiveBase, IdMixin, Timestamps, GeniusEntity, Named, ArtistColumns):
    """A copy of a library artist with the columns of the library's `artist` (the same mixins), so the collectives
    database has the whole artist and not only the name and the cover of the page."""

    __tablename__ = "artist"

    sort_order: Mapped[int] = mapped_column(Integer, server_default=text("0"))


@dataclass(slots=True)
class Store:
    engine: AsyncEngine
    sessions: async_sessionmaker[AsyncSession]

    async def close(self) -> None:
        await self.engine.dispose()


def _fill(row: CollectiveArtist, artist: ArtistView) -> CollectiveArtist:
    row.genius_id = artist.genius_id
    row.name = artist.name
    row.base_name = artist.base_name
    row.disambiguator = artist.disambiguator
    row.artist_type = artist.artist_type
    row.import_state = artist.import_state
    row.description = artist.description
    row.real_name = artist.real_name
    row.genius_url = artist.genius_url
    row.cover_url = artist.cover_url
    row.is_verified = artist.is_verified
    row.is_meme_verified = artist.is_meme_verified
    row.followers_count = artist.followers_count
    return row


async def save(store: Store, artist: ArtistView) -> None:
    """The row of a collective: the whole artist as the library has it now (edits included)."""
    async with store.sessions() as db:
        row = await db.scalar(
            select(CollectiveArtist).where(CollectiveArtist.genius_id == artist.genius_id)
        )
        if row is None:
            last = await db.scalar(select(func.max(CollectiveArtist.sort_order)))
            db.add(_fill(CollectiveArtist(sort_order=(last or 0) + 1), artist))
        else:
            _fill(row, artist)
        await db.commit()


async def remove(store: Store, genius_id: int) -> None:
    async with store.sessions() as db:
        await db.execute(delete(CollectiveArtist).where(CollectiveArtist.genius_id == genius_id))
        await db.commit()


async def sync(store: Store, sessions: async_sessionmaker[AsyncSession]) -> None:
    """Copies every artist the library already calls a collective, so a database made before the store kept whole
    artists gets the same rows, and refreshes the rows it has. A row whose artist the library has lost stays."""
    async with sessions() as db:
        artists = (
            await db.scalars(
                select(ArtistView).where(ArtistView.artist_type == ArtistType.COLLECTIVE)
            )
        ).all()
    if not artists:
        return
    async with store.sessions() as db:
        rows = {row.genius_id: row for row in (await db.scalars(select(CollectiveArtist))).all()}
        for artist in artists:
            if artist.genius_id is None:
                continue
            row = rows.get(artist.genius_id)
            if row is None:
                db.add(_fill(CollectiveArtist(), artist))
            else:
                _fill(row, artist)
        await db.commit()


async def make_database(url: str) -> None:
    target = make_url(url)
    server = create_async_engine(target.set(database="postgres"), isolation_level="AUTOCOMMIT")
    async with server.connect() as conn:
        exists = await conn.scalar(
            text("SELECT 1 FROM pg_database WHERE datname = :name"), {"name": target.database}
        )
        if not exists:
            await conn.execute(text(f'CREATE DATABASE "{target.database}"'))
    await server.dispose()


async def open_store(url: str) -> Store:
    """The database, made on the first start, and its tables. They are made here and not by a migration: this database
    stands outside the migrations of the library."""
    await make_database(url)
    engine = create_async_engine(url, pool_pre_ping=True)
    async with engine.begin() as conn:
        legacy = await conn.scalar(text("SELECT to_regclass('public.collective')"))
        await conn.run_sync(CollectiveBase.metadata.create_all)
        if legacy:  # the first version kept three columns; its rows move over and the table goes
            await conn.execute(
                text(
                    "INSERT INTO artist (genius_id, name, base_name, artist_type, cover_url) "
                    "SELECT genius_id, name, name, 'collective', cover_url FROM collective "
                    "ON CONFLICT (genius_id) DO NOTHING"
                )
            )
            await conn.execute(text('DROP TABLE "collective"'))
        await conn.execute(text("ALTER TABLE artist ADD COLUMN IF NOT EXISTS sort_order integer NOT NULL DEFAULT 0"))
        await conn.execute(
            text(
                "UPDATE artist SET sort_order = ranked.n FROM ("
                "  SELECT id, row_number() OVER (ORDER BY lower(base_name), genius_id) AS n FROM artist"
                ") AS ranked WHERE artist.id = ranked.id AND artist.sort_order = 0"
            )
        )
    return Store(engine, async_sessionmaker(engine, expire_on_commit=False))

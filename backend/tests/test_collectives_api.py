from httpx import AsyncClient
from sqlalchemy import select, text
from sqlalchemy.engine import URL
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from music_backend.collectives import CollectiveArtist, Store, open_store, sync
from music_backend.enums import ArtistType
from tests.conftest import truncate_all_tables
from tests.factories import make_artist

type SessionMaker = async_sessionmaker[AsyncSession]


async def write_artist(sessionmaker: SessionMaker, name: str, **kwargs: object) -> int:
    async with sessionmaker() as db:
        artist = await make_artist(db, name, **kwargs)
        await db.commit()
        return artist.id


async def test_a_type_puts_an_artist_in_the_list_and_takes_it_out(
    api: AsyncClient, sessionmaker: SessionMaker
) -> None:
    artist_id = await write_artist(sessionmaker, "Band", genius_id=10)

    assert (await api.get("/api/v1/collectives")).json() == []

    await api.patch(f"/api/v1/artists/{artist_id}", json={"artist_type": "collective"})
    assert (await api.get("/api/v1/collectives")).json() == [
        {"genius_id": 10, "artist_id": artist_id, "base_name": "Band", "cover_url": None}
    ]

    await api.patch(f"/api/v1/artists/{artist_id}", json={"artist_type": "label"})
    assert (await api.get("/api/v1/collectives")).json() == []


async def test_the_list_survives_a_clean_library_and_is_emptied_by_the_delete(
    api: AsyncClient, sessionmaker: SessionMaker, migrated_url: URL
) -> None:
    artist_id = await write_artist(sessionmaker, "Band", genius_id=10)
    await api.patch(
        f"/api/v1/artists/{artist_id}",
        json={"artist_type": "collective", "cover_url": "https://x/band.jpg"},
    )

    await truncate_all_tables(migrated_url)  # what `make reset` does to the library

    kept = {
        "genius_id": 10,
        "artist_id": None,
        "base_name": "Band",
        "cover_url": "https://x/band.jpg",
    }
    assert (await api.get("/api/v1/collectives")).json() == [kept]

    assert (await api.delete("/api/v1/collectives/10")).status_code == 204
    assert (await api.get("/api/v1/collectives")).json() == []


async def test_the_artist_of_the_library_gives_the_name_and_the_cover(
    api: AsyncClient, sessionmaker: SessionMaker
) -> None:
    artist_id = await write_artist(sessionmaker, "Band", genius_id=10)
    await api.patch(
        f"/api/v1/artists/{artist_id}",
        json={"artist_type": "collective", "cover_url": "https://x/one.jpg"},
    )
    await api.patch(f"/api/v1/artists/{artist_id}", json={"cover_url": "https://x/two.jpg"})

    [card] = (await api.get("/api/v1/collectives")).json()
    assert card["cover_url"] == "https://x/two.jpg"


async def test_the_list_keeps_manual_order(api: AsyncClient, sessionmaker: SessionMaker) -> None:
    for name, genius_id in (("Zebra", 1), ("Ants", 2), ("Mice", 3)):
        artist_id = await write_artist(sessionmaker, name, genius_id=genius_id)
        await api.patch(f"/api/v1/artists/{artist_id}", json={"artist_type": "collective"})

    assert [card["base_name"] for card in (await api.get("/api/v1/collectives")).json()] == [
        "Zebra",
        "Ants",
        "Mice",
    ]

    assert (await api.put("/api/v1/collectives/order", json=[2, 3, 1])).status_code == 204
    assert [card["base_name"] for card in (await api.get("/api/v1/collectives")).json()] == [
        "Ants",
        "Mice",
        "Zebra",
    ]


async def test_the_reset_of_the_type_takes_the_artist_out(
    api: AsyncClient, sessionmaker: SessionMaker
) -> None:
    artist_id = await write_artist(
        sessionmaker, "Band", genius_id=10, artist_type=ArtistType.PERSON
    )
    await api.patch(f"/api/v1/artists/{artist_id}", json={"artist_type": "collective"})

    await api.patch(f"/api/v1/artists/{artist_id}", json={"reset": ["artist_type"]})

    assert (await api.get(f"/api/v1/artists/{artist_id}")).json()["artist_type"] == "person"
    assert (await api.get("/api/v1/collectives")).json() == []


async def test_an_artist_made_by_hand_has_no_place_in_the_list(
    api: AsyncClient, sessionmaker: SessionMaker
) -> None:
    artist_id = await write_artist(sessionmaker, "Band", artist_type=ArtistType.PERSON)

    await api.patch(f"/api/v1/artists/{artist_id}", json={"artist_type": "collective"})

    assert (await api.get("/api/v1/collectives")).json() == []


async def test_the_stored_row_is_the_whole_artist(
    api: AsyncClient, sessionmaker: SessionMaker, collectives: Store
) -> None:
    artist_id = await write_artist(
        sessionmaker,
        "Band",
        genius_id=10,
        description="A band",
        real_name="Band Members",
        cover_url="https://x/band.jpg",
        is_verified=True,
        followers_count=42,
    )

    await api.patch(
        f"/api/v1/artists/{artist_id}",
        json={"artist_type": "collective", "real_name": "The Members"},
    )

    async with collectives.sessions() as db:
        row = await db.scalar(select(CollectiveArtist))
    assert row is not None
    assert (row.genius_id, row.name, row.base_name) == (10, "Band", "Band")
    assert row.artist_type is ArtistType.COLLECTIVE
    assert (row.description, row.real_name, row.cover_url) == (
        "A band",
        "The Members",
        "https://x/band.jpg",
    )
    assert (row.is_verified, row.followers_count) == (True, 42)


async def test_the_start_copies_the_collectives_the_library_already_has(
    api: AsyncClient, sessionmaker: SessionMaker, collectives: Store
) -> None:
    await write_artist(sessionmaker, "Old band", genius_id=11, artist_type=ArtistType.COLLECTIVE)

    await sync(collectives, sessionmaker)
    await sync(collectives, sessionmaker)  # a second run changes nothing

    async with collectives.sessions() as db:
        rows = (await db.scalars(select(CollectiveArtist))).all()
    assert [(row.genius_id, row.base_name, row.artist_type) for row in rows] == [
        (11, "Old band", ArtistType.COLLECTIVE)
    ]


async def test_the_rows_of_the_first_table_move_over(collectives: Store) -> None:
    async with collectives.engine.begin() as conn:
        await conn.execute(
            text(
                'CREATE TABLE "collective" (id serial PRIMARY KEY, genius_id bigint UNIQUE NOT NULL,'
                " name text NOT NULL, cover_url text, added_at timestamptz DEFAULT now())"
            )
        )
        await conn.execute(
            text(
                'INSERT INTO "collective" (genius_id, name, cover_url)'
                " VALUES (12, 'Legacy', 'https://x/legacy.jpg')"
            )
        )

    store = await open_store(collectives.engine.url.render_as_string(hide_password=False))
    try:
        async with store.sessions() as db:
            row = await db.scalar(select(CollectiveArtist).where(CollectiveArtist.genius_id == 12))
        assert row is not None
        assert (row.base_name, row.cover_url, row.artist_type) == (
            "Legacy",
            "https://x/legacy.jpg",
            ArtistType.COLLECTIVE,
        )
        async with store.engine.connect() as conn:
            assert await conn.scalar(text("SELECT to_regclass('public.collective')")) is None
    finally:
        await store.close()

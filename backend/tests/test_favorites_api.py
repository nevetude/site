from httpx import AsyncClient
from sqlalchemy.engine import URL
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from music_backend.enums import ArtistType
from tests.conftest import truncate_all_tables
from tests.factories import make_artist

type SessionMaker = async_sessionmaker[AsyncSession]


async def write_artist(
    sessionmaker: SessionMaker, name: str, genius_id: int, **kwargs: object
) -> int:
    async with sessionmaker() as db:
        artist = await make_artist(db, name, genius_id=genius_id, **kwargs)
        await db.commit()
        return artist.id


async def test_a_favorite_is_marked_and_taken_off(
    api: AsyncClient, sessionmaker: SessionMaker
) -> None:
    artist_id = await write_artist(sessionmaker, "Band", 10)

    assert (await api.get("/api/v1/favorites")).json() == []
    assert (await api.post("/api/v1/favorites", json={"genius_id": 10})).status_code == 204
    assert (await api.get("/api/v1/favorites")).json() == [
        {
            "genius_id": 10,
            "artist_id": artist_id,
            "base_name": "Band",
            "cover_url": None,
            "artist_type": None,
            "kind": "artist",
        }
    ]

    assert (await api.delete("/api/v1/favorites/10")).status_code == 204
    assert (await api.get("/api/v1/favorites")).json() == []


async def test_the_category_follows_the_type(api: AsyncClient, sessionmaker: SessionMaker) -> None:
    artist_id = await write_artist(sessionmaker, "Band", 10, artist_type=ArtistType.GROUP)
    await api.post("/api/v1/favorites", json={"genius_id": 10})
    [card] = (await api.get("/api/v1/favorites")).json()
    assert (card["kind"], card["artist_type"]) == ("group", "group")

    await api.patch(f"/api/v1/artists/{artist_id}", json={"artist_type": "label"})
    [card] = (await api.get("/api/v1/favorites")).json()
    assert (card["kind"], card["artist_type"]) == ("label", "label")

    await api.patch(f"/api/v1/artists/{artist_id}", json={"artist_type": "person"})
    [card] = (await api.get("/api/v1/favorites")).json()
    assert (card["kind"], card["artist_type"]) == ("artist", "person")


async def test_a_label_keeps_its_category_after_a_clean_library(
    api: AsyncClient, sessionmaker: SessionMaker, migrated_url: URL
) -> None:
    await write_artist(sessionmaker, "Label", 10, artist_type=ArtistType.LABEL)
    await api.post("/api/v1/favorites", json={"genius_id": 10})

    await truncate_all_tables(migrated_url)

    [card] = (await api.get("/api/v1/favorites")).json()
    assert (card["artist_type"], card["kind"]) == (None, "label")


async def test_the_list_survives_a_clean_library(
    api: AsyncClient, sessionmaker: SessionMaker, migrated_url: URL
) -> None:
    await write_artist(sessionmaker, "Band", 10, cover_url="https://x/band.jpg")
    await api.post("/api/v1/favorites", json={"genius_id": 10})

    await truncate_all_tables(migrated_url)  # what `make reset` does to the library

    assert (await api.get("/api/v1/favorites")).json() == [
        {
            "genius_id": 10,
            "artist_id": None,
            "base_name": "Band",
            "cover_url": "https://x/band.jpg",
            "artist_type": None,
            "kind": "artist",
        }
    ]


async def test_the_library_gives_the_current_name_and_cover(
    api: AsyncClient, sessionmaker: SessionMaker
) -> None:
    artist_id = await write_artist(sessionmaker, "Band", 10, cover_url="https://x/one.jpg")
    await api.post("/api/v1/favorites", json={"genius_id": 10})
    await api.patch(f"/api/v1/artists/{artist_id}", json={"cover_url": "https://x/two.jpg"})

    [card] = (await api.get("/api/v1/favorites")).json()
    assert (card["base_name"], card["cover_url"]) == ("Band", "https://x/two.jpg")


async def test_each_category_keeps_its_own_order(
    api: AsyncClient, sessionmaker: SessionMaker
) -> None:
    for name, genius_id, artist_type in (
        ("Zebra", 1, ArtistType.GROUP),
        ("Ants", 2, ArtistType.GROUP),
        ("Mice", 3, ArtistType.PERSON),
    ):
        await write_artist(sessionmaker, name, genius_id, artist_type=artist_type)
        await api.post("/api/v1/favorites", json={"genius_id": genius_id})

    def names(cards: list[dict[str, object]]) -> list[object]:
        return [card["base_name"] for card in cards]

    assert names((await api.get("/api/v1/favorites")).json()) == ["Zebra", "Ants", "Mice"]

    assert (
        await api.put("/api/v1/favorites/order", json={"kind": "group", "ids": [2, 1]})
    ).status_code == 204
    assert names((await api.get("/api/v1/favorites")).json()) == ["Ants", "Zebra", "Mice"]

    # An artist of the other category is not moved by a group's order.
    assert (
        await api.put("/api/v1/favorites/order", json={"kind": "artist", "ids": [3]})
    ).status_code == 204
    assert names((await api.get("/api/v1/favorites")).json()) == ["Ants", "Zebra", "Mice"]


async def test_an_artist_outside_the_library_cannot_be_marked(api: AsyncClient) -> None:
    assert (await api.post("/api/v1/favorites", json={"genius_id": 99})).status_code == 404
    assert (await api.get("/api/v1/favorites")).json() == []

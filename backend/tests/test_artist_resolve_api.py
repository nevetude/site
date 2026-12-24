from typing import Any

import respx
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from music_backend.enums import ImportState
from music_backend.models import Artist

GENIUS = "https://genius.com/api"

type SessionMaker = async_sessionmaker[AsyncSession]


def hit(genius_id: int, name: str, *aliases: str) -> dict[str, Any]:
    return {
        "id": genius_id,
        "name": name,
        "image_url": f"https://img/{genius_id}.jpg",
        "alternate_names": list(aliases),
    }


def search(*hits: dict[str, Any]) -> dict[str, Any]:
    return {
        "response": {
            "sections": [{"type": "artists", "hits": [{"result": artist} for artist in hits]}]
        }
    }


async def test_a_name_the_library_does_not_have_is_kept_as_a_stub(
    api: AsyncClient, respx_mock: respx.MockRouter, sessionmaker: SessionMaker
) -> None:
    respx_mock.get(f"{GENIUS}/search/artists", params={"q": "P on the Boards"}).respond(
        json=search(hit(30, "A$AP P On The Boards"))
    )

    response = await api.post("/api/v1/artists/resolve", json={"name": "P on the Boards"})

    assert response.status_code == 200
    artist = response.json()
    assert (artist["genius_id"], artist["base_name"], artist["import_state"]) == (
        30,
        "A$AP P On The Boards",
        "stub",
    )
    async with sessionmaker() as db:
        stored = (await db.scalars(select(Artist))).all()
    assert [(one.genius_id, one.import_state) for one in stored] == [(30, ImportState.STUB)]


async def test_a_stylised_name_finds_the_artist_genius_lists(
    api: AsyncClient, respx_mock: respx.MockRouter
) -> None:
    respx_mock.get(f"{GENIUS}/search/artists", params={"q": "ASAP Dom"}).respond(
        json=search(hit(5, "Nobody"), hit(31, "A$AP Dom"))
    )

    response = await api.post("/api/v1/artists/resolve", json={"name": "ASAP Dom"})

    assert response.status_code == 200
    assert response.json()["genius_id"] == 31


async def test_an_artist_of_the_library_is_returned_as_it_is(
    api: AsyncClient, respx_mock: respx.MockRouter, sessionmaker: SessionMaker
) -> None:
    async with sessionmaker() as db:
        known = Artist(
            genius_id=31,
            name="A$AP Dom",
            base_name="A$AP Dom",
            import_state=ImportState.FULL,
        )
        db.add(known)
        await db.commit()
        known_id = known.id
    respx_mock.get(f"{GENIUS}/search/artists", params={"q": "ASAP Dom"}).respond(
        json=search(hit(31, "A$AP Dom"))
    )

    response = await api.post("/api/v1/artists/resolve", json={"name": "ASAP Dom"})

    assert response.status_code == 200
    assert (response.json()["id"], response.json()["import_state"]) == (known_id, "full")
    async with sessionmaker() as db:
        assert len((await db.scalars(select(Artist))).all()) == 1


async def test_a_name_only_the_artist_page_knows_finds_the_artist(
    api: AsyncClient, respx_mock: respx.MockRouter
) -> None:
    respx_mock.get(f"{GENIUS}/search/artists", params={"q": "ASAP Dom"}).respond(
        json=search(hit(5, "Dominic Lord"))
    )
    page = {**hit(5, "Dominic Lord", "A$AP Dom"), "url": "https://genius.com/artists/Dominic-lord"}
    respx_mock.get(f"{GENIUS}/artists/5").respond(json={"response": {"artist": page}})

    response = await api.post("/api/v1/artists/resolve", json={"name": "ASAP Dom"})

    assert response.status_code == 200
    assert (response.json()["genius_id"], response.json()["base_name"]) == (5, "Dominic Lord")


async def test_a_name_genius_does_not_know_is_kept_locally_when_asked(
    api: AsyncClient, respx_mock: respx.MockRouter, sessionmaker: SessionMaker
) -> None:
    respx_mock.get(f"{GENIUS}/search/artists", params={"q": "A$AP AV"}).respond(
        json=search(hit(1, "Asaf Avidan"))
    )
    respx_mock.get(f"{GENIUS}/artists/1").respond(
        json={"response": {"artist": hit(1, "Asaf Avidan")}}
    )

    first = await api.post("/api/v1/artists/resolve", json={"name": "A$AP AV", "create": True})
    second = await api.post("/api/v1/artists/resolve", json={"name": "A$AP AV", "create": True})

    assert first.status_code == 200
    artist = first.json()
    assert (artist["genius_id"], artist["base_name"], artist["import_state"]) == (
        None,
        "A$AP AV",
        "full",
    )
    assert second.json()["id"] == artist["id"]
    async with sessionmaker() as db:
        stored = (await db.scalars(select(Artist))).all()
    assert [(one.genius_id, one.base_name) for one in stored] == [(None, "A$AP AV")]


async def test_a_name_no_hit_fits_gives_nothing(
    api: AsyncClient, respx_mock: respx.MockRouter
) -> None:
    respx_mock.get(f"{GENIUS}/search/artists", params={"q": "P on the Boards"}).respond(
        json=search(hit(1, "Boards of Canada"))
    )
    respx_mock.get(f"{GENIUS}/artists/1").respond(
        json={"response": {"artist": hit(1, "Boards of Canada")}}
    )

    response = await api.post("/api/v1/artists/resolve", json={"name": "P on the Boards"})

    assert response.status_code == 200
    assert response.json() is None

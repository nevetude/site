from typing import Any

import respx
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from music_backend.models import Album, AlbumCredit, AlbumRelationship, Artist, Song, SongArtist
from tests.conftest import wait_for_job
from tests.fakes import (
    album_payload,
    artist_payload,
    person,
    related_album,
    song_album,
    song_payload,
    track,
)

GENIUS = "https://genius.com/api"

type SessionMaker = async_sessionmaker[AsyncSession]


def answer(key: str, payload: dict[str, Any]) -> dict[str, Any]:
    return {"response": {key: payload}}


async def start(api: AsyncClient, **body: Any) -> dict[str, Any]:
    created = await api.post("/api/v1/imports", json=body)
    assert created.status_code == 202
    return await wait_for_job(api, created.json()["id"])


def base_discography(respx_mock: respx.MockRouter) -> None:
    respx_mock.get(f"{GENIUS}/artists/10").respond(
        json=answer("artist", artist_payload(10, "Mob", members=(person(1, "Ann"),)))
    )
    respx_mock.get(f"{GENIUS}/artists/10/albums").respond(
        json={"response": {"albums": [{"id": 100, "name": "Own"}], "next_page": None}}
    )
    respx_mock.get(f"{GENIUS}/albums/100").respond(
        json=answer(
            "album",
            album_payload(
                100,
                "Own",
                primary_artists=[person(10, "Mob")],
                performance_groups=[{"label": "Producer", "artists": [person(97, "Producer")]}],
                album_relationships=[
                    {"relationship_type": "reissue_of", "albums": [related_album(900)]}
                ],
            ),
        )
    )
    respx_mock.get(f"{GENIUS}/albums/100/tracks").respond(
        json={"response": {"tracks": [track(500, "Own Song")], "next_page": None}}
    )
    respx_mock.get(f"{GENIUS}/songs/500").respond(
        json=answer(
            "song",
            song_payload(
                500,
                "Own Song",
                primary_artists=[person(10, "Mob")],
                featured_artists=[person(98, "Guest")],
                writer_artists=[person(97, "Producer")],
                song_relationships=[
                    {"relationship_type": "samples", "songs": [{"id": 700, "title": "Sample"}]}
                ],
                albums=[song_album(100, "Own", 2020, person(10, "Mob"))],
            ),
        )
    )
    respx_mock.get("https://genius.com/songs/500").respond(text="<html><body></body></html>")
    respx_mock.get(f"{GENIUS}/artists/10/songs").respond(
        json={
            "response": {
                "songs": [
                    {"id": 500, "title": "Own Song", "primary_artists": [person(10, "Mob")]},
                    {"id": 501, "title": "Guest Song", "primary_artists": [person(2, "Bob")]},
                ],
                "next_page": None,
            }
        }
    )


async def test_base_keeps_only_the_albums_and_songs_of_the_artist(
    api: AsyncClient, respx_mock: respx.MockRouter, sessionmaker: SessionMaker
) -> None:
    base_discography(respx_mock)

    job = await start(api, kind="discography", genius_id=10, mode="base")

    assert (job["status"], job["mode"]) == ("succeeded", "base")
    async with sessionmaker() as db:
        artists = set(await db.scalars(select(Artist.genius_id)))
        albums = set(await db.scalars(select(Album.genius_id)))
        songs = set(await db.scalars(select(Song.genius_id)))
        credit_count = len((await db.scalars(select(AlbumCredit))).all())
        relation_count = len((await db.scalars(select(AlbumRelationship))).all())
        roles = set(
            await db.scalars(
                select(Artist.genius_id).join(SongArtist, SongArtist.artist_id == Artist.id)
            )
        )
    # No member, featured artist, producer or sample was made a stub; no relation was saved.
    assert artists == {10}
    assert albums == {100}
    assert songs == {500}
    assert roles == {10}
    assert (credit_count, relation_count) == (0, 0)


async def test_base_reads_the_discographies_of_the_members_of_a_saved_group(
    api: AsyncClient, respx_mock: respx.MockRouter, sessionmaker: SessionMaker
) -> None:
    respx_mock.get(f"{GENIUS}/artists/10").respond(
        json=answer("artist", artist_payload(10, "Mob", members=(person(1, "Ann"),)))
    )
    respx_mock.get(f"{GENIUS}/artists/1").respond(json=answer("artist", artist_payload(1, "Ann")))
    respx_mock.get(f"{GENIUS}/artists/10/albums").respond(
        json={"response": {"albums": [], "next_page": None}}
    )
    respx_mock.get(f"{GENIUS}/artists/10/songs").respond(
        json={"response": {"songs": [], "next_page": None}}
    )
    respx_mock.get(f"{GENIUS}/artists/1/albums").respond(
        json={
            "response": {
                "albums": [{"id": 200, "name": "Ann's"}, {"id": 201, "name": "Guest's"}],
                "next_page": None,
            }
        }
    )
    respx_mock.get(f"{GENIUS}/artists/1/songs").respond(
        json={"response": {"songs": [], "next_page": None}}
    )
    respx_mock.get(f"{GENIUS}/albums/200").respond(
        json=answer("album", album_payload(200, primary_artists=[person(1, "Ann")]))
    )
    respx_mock.get(f"{GENIUS}/albums/200/tracks").respond(
        json={"response": {"tracks": [], "next_page": None}}
    )
    respx_mock.get(f"{GENIUS}/albums/201").respond(
        json=answer("album", album_payload(201, primary_artists=[person(9, "Someone")]))
    )
    respx_mock.get(f"{GENIUS}/albums/201/tracks").respond(
        json={"response": {"tracks": [], "next_page": None}}
    )
    group = {"name": "Mob", "members": [{"genius_id": 1, "name": "Ann"}]}

    job = await start(api, kind="discography", genius_id=10, mode="base", group=group)

    assert (job["status"], job["mode"]) == ("succeeded", "base")
    async with sessionmaker() as db:
        albums = set(await db.scalars(select(Album.genius_id)))
        artists = set(await db.scalars(select(Artist.genius_id)))
    # The album Ann is only a guest of is read and left alone; she is not made a stub.
    assert albums == {200}
    assert artists == {1, 10}


async def test_full_discography_reads_members_added_to_the_saved_group(
    api: AsyncClient, respx_mock: respx.MockRouter, sessionmaker: SessionMaker
) -> None:
    respx_mock.get(f"{GENIUS}/artists/10").respond(
        json=answer(
            "artist",
            artist_payload(10, "Mob", members=(person(1, "Ann"), person(2, "Bob"))),
        )
    )
    respx_mock.get(f"{GENIUS}/artists/1").respond(json=answer("artist", artist_payload(1, "Ann")))
    respx_mock.get(f"{GENIUS}/artists/2").respond(json=answer("artist", artist_payload(2, "Bob")))
    respx_mock.get(f"{GENIUS}/artists/3").respond(json=answer("artist", artist_payload(3, "Cat")))
    for artist_id in (10, 1, 3):
        respx_mock.get(f"{GENIUS}/artists/{artist_id}/songs").respond(
            json={"response": {"songs": [], "next_page": None}}
        )
    respx_mock.get(f"{GENIUS}/artists/10/albums").respond(
        json={"response": {"albums": [], "next_page": None}}
    )
    respx_mock.get(f"{GENIUS}/artists/1/albums").respond(
        json={"response": {"albums": [], "next_page": None}}
    )
    respx_mock.get(f"{GENIUS}/artists/3/albums").respond(
        json={
            "response": {
                "albums": [{"id": 200, "name": "Cat's"}],
                "next_page": None,
            }
        }
    )
    respx_mock.get(f"{GENIUS}/albums/200").respond(
        json=answer("album", album_payload(200, primary_artists=[person(3, "Cat")]))
    )
    respx_mock.get(f"{GENIUS}/albums/200/tracks").respond(
        json={"response": {"tracks": [], "next_page": None}}
    )
    group = {
        "name": "Mob",
        "members": [{"genius_id": 1, "name": "Ann"}, {"genius_id": 3, "name": "Cat"}],
    }

    job = await start(api, kind="discography", genius_id=10, mode="full", group=group)

    assert job["status"] == "succeeded"
    assert job["error"] is None
    async with sessionmaker() as db:
        albums = set(await db.scalars(select(Album.genius_id)))
        artists = set(await db.scalars(select(Artist.genius_id)))
    assert albums == {200}
    assert artists == {1, 2, 3, 10}
    requested = {str(call.request.url) for call in respx_mock.calls}
    assert f"{GENIUS}/artists/2/albums" not in requested
    assert f"{GENIUS}/artists/2/songs" not in requested

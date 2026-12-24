from datetime import date

import pytest
from httpx import AsyncClient
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from music_backend.enums import ArtistType, DatePrecision, ImportKind, JobStatus, SongArtistRole
from music_backend.models import (
    Album,
    AlbumArtist,
    AlbumArtistEdit,
    AlbumCoverArt,
    AlbumCredit,
    AlbumTrackEdit,
    ArtistAlias,
    ArtistMember,
    CreditRole,
    GeniusResponse,
    Genre,
    ImportJob,
    Song,
    SongArtist,
    SongArtistEdit,
    SongAudio,
    SongCredit,
    SongCreditEdit,
    SongVideo,
)
from tests.factories import make_album, make_artist, make_song, place

type SessionMaker = async_sessionmaker[AsyncSession]


async def arrange(sessionmaker: SessionMaker) -> dict[str, int]:
    """Thom is the main artist of one song, a producer of a second one, only a guest on a third."""
    async with sessionmaker() as db:
        thom = await make_artist(db, "Thom", genius_id=10)
        db.add(GeniusResponse(entity_type="artist", entity_id=thom.id, raw={"id": 10}))
        band = await make_artist(db, "Band", genius_id=11, artist_type=ArtistType.GROUP)
        flea = await make_artist(db, "Flea", genius_id=12)
        db.add_all(
            [
                ArtistAlias(artist_id=thom.id, name="T. Y."),
                ArtistMember(group_id=band.id, member_id=thom.id, position=1),
                ArtistMember(group_id=band.id, member_id=flea.id, position=2),
                ImportJob(kind=ImportKind.DISCOGRAPHY, genius_id=10, status=JobStatus.SUCCEEDED),
            ]
        )
        genre = Genre(name="Rock", base_name="Rock")
        db.add(genre)
        await db.flush()
        own = await make_song(db, "Own", genre_id=genre.id)
        produced = await make_song(db, "Produced", view_count=500)
        guest = await make_song(db, "Guest")
        producer = CreditRole(name="Producer")
        db.add(producer)
        await db.flush()
        db.add_all(
            [
                SongArtist(song_id=own.id, artist_id=thom.id, role=SongArtistRole.PRIMARY),
                SongCredit(song_id=own.id, artist_id=thom.id, role_id=producer.id),
                SongCredit(song_id=produced.id, artist_id=thom.id, role_id=producer.id),
                SongArtist(song_id=guest.id, artist_id=thom.id, role=SongArtistRole.FEATURED),
            ]
        )
        album = await make_album(db, "Album")
        await place(db, album, own, position=1, is_primary=True)
        db.add(AlbumArtist(album_id=album.id, artist_id=thom.id, position=1))
        remix = await make_album(db, "Remixes")
        db.add(AlbumCredit(album_id=remix.id, artist_id=thom.id, role_id=producer.id))
        label_role = CreditRole(name="Label")
        db.add(label_role)
        await db.flush()
        db.add(AlbumCredit(album_id=album.id, artist_id=band.id, role_id=label_role.id))
        await db.commit()
        return {"thom": thom.id, "band": band.id}


async def test_the_artist_with_everything_around_it(
    api: AsyncClient, sessionmaker: SessionMaker
) -> None:
    ids = await arrange(sessionmaker)

    detail = (await api.get(f"/api/v1/artists/{ids['thom']}")).json()

    assert (detail["base_name"], detail["aliases"]) == ("Thom", ["T. Y."])
    assert [g["artist"]["base_name"] for g in detail["groups"]] == ["Band"]
    assert (detail["songs_count"], detail["albums_count"]) == (3, 2)
    assert {r["role"]: r["works"] for r in detail["song_roles"]} == {
        "Artist": 1,
        "Producer": 2,
        "Featured": 1,
    }
    assert {r["role"]: r["works"] for r in detail["album_roles"]} == {"Artist": 1, "Producer": 1}
    assert {r["role"]: r["works"] for r in detail["appearance_roles"]} == {"Producer": 1}
    assert detail["genres"] == [{"genre": "Rock", "songs": 1}]
    assert [(j["kind"], j["status"]) for j in detail["imports"]] == [("discography", "succeeded")]
    band = (await api.get(f"/api/v1/artists/{ids['band']}")).json()
    assert [m["artist"]["base_name"] for m in band["members"]] == [
        "Thom",
        "Flea",
    ]  # in the order of the group


async def test_an_unknown_artist_is_a_404(api: AsyncClient) -> None:
    for tail in ("", "/songs", "/albums", "/raw", "/collaborators"):
        assert (await api.get(f"/api/v1/artists/999{tail}")).status_code == 404


async def test_songs_by_role_with_all_the_roles_of_each(
    api: AsyncClient, sessionmaker: SessionMaker
) -> None:
    thom = (await arrange(sessionmaker))["thom"]

    everything = (await api.get(f"/api/v1/artists/{thom}/songs?sort=name")).json()
    assert [(s["base_name"], sorted(s["roles"])) for s in everything["items"]] == [
        ("Guest", ["Featured"]),
        ("Own", ["Artist", "Producer"]),
        ("Produced", ["Producer"]),
    ]
    both = (await api.get(f"/api/v1/artists/{thom}/songs?roles=Artist&roles=Producer")).json()
    assert [s["base_name"] for s in both["items"]] == ["Own"]  # the artist has both roles on it
    assert both["total"] == 1
    own = everything["items"][1]
    assert (own["genre"], own["album"]) == ("Rock", "Album")
    assert own["producers"] == [
        {"id": thom, "base_name": "Thom", "genius_url": None, "import_state": "full"}
    ]
    assert (own["artists"], own["explicit"]) == (["Thom"], False)
    assert everything["total"] == 3  # omitted primary still includes every participation
    appearances = (await api.get(f"/api/v1/artists/{thom}/songs?primary=false&sort=name")).json()
    assert [s["base_name"] for s in appearances["items"]] == ["Guest", "Produced"]
    assert appearances["total"] == 2  # Own stays excluded despite its Producer credit
    produced = (
        await api.get(f"/api/v1/artists/{thom}/songs?primary=false&roles=Producer&offset=1")
    ).json()
    assert produced["items"] == []
    assert produced["total"] == 1
    assert everything["items"][0]["producers"] == []  # a song nobody is credited as its producer
    views = (await api.get(f"/api/v1/artists/{thom}/songs?sort=views")).json()["items"]
    assert views[0]["base_name"] == "Produced"  # no views goes last


async def test_standalone_songs_are_the_ones_no_album_holds(
    api: AsyncClient, sessionmaker: SessionMaker
) -> None:
    thom = (await arrange(sessionmaker))["thom"]
    async with sessionmaker() as db:
        loose = await make_song(db, "Loose")  # a single: no album, and Thom is its main artist
        db.add(SongArtist(song_id=loose.id, artist_id=thom, role=SongArtistRole.PRIMARY))
        await db.commit()

    singles = (await api.get(f"/api/v1/artists/{thom}/songs?singles=true&sort=name")).json()

    assert [s["base_name"] for s in singles["items"]] == [
        "Guest",
        "Loose",
        "Produced",
    ]  # "Own" is on an album
    assert singles["total"] == 3
    by_role = (await api.get(f"/api/v1/artists/{thom}/songs?singles=true&roles=Producer")).json()
    assert [s["base_name"] for s in by_role["items"]] == ["Produced"]
    # The singles of the artist: only the songs it is a main artist of, not a guest or a producer.
    own = (await api.get(f"/api/v1/artists/{thom}/songs?singles=true&primary=true")).json()
    assert [s["base_name"] for s in own["items"]] == ["Loose"]
    assert own["total"] == 1
    appearances = (
        await api.get(f"/api/v1/artists/{thom}/songs?singles=true&primary=false&sort=name&limit=1")
    ).json()
    assert [s["base_name"] for s in appearances["items"]] == ["Guest"]
    assert appearances["total"] == 2
    next_page = (
        await api.get(
            f"/api/v1/artists/{thom}/songs?singles=true&primary=false&sort=name&limit=1&offset=1"
        )
    ).json()
    assert [s["base_name"] for s in next_page["items"]] == ["Produced"]
    assert next_page["total"] == 2


@pytest.mark.parametrize("primary", [True, False])
@pytest.mark.parametrize(
    ("song_date", "album_date", "secondary_date", "included"),
    [
        ("2020-05-01", "2020-05-17", None, True),
        ("2020-06-01", "2020-05-17", None, True),
        ("2020-05-17", "2020-05-17", None, False),
        (None, "2020-05-17", None, False),
        ("2020-05-17", None, None, False),
        (None, None, None, False),
        ("2020-05-17", "2020-05-17", "2021-05-17", False),
        ("2020-05-01", "2020-05-17", "2020-05-01", True),
    ],
)
async def test_singles_compare_the_song_date_with_its_primary_album(
    api: AsyncClient,
    sessionmaker: SessionMaker,
    song_date: str | None,
    album_date: str | None,
    secondary_date: str | None,
    included: bool,
    primary: bool,
) -> None:
    async with sessionmaker() as db:
        artist = await make_artist(db)
        album = await make_album(
            db,
            "Primary album",
            release_date=date.fromisoformat(album_date) if album_date else None,
            release_date_precision=DatePrecision.DAY if album_date else None,
        )
        song = await make_song(
            db,
            "Album song",
            release_date=date.fromisoformat(song_date) if song_date else None,
            release_date_precision=DatePrecision.DAY if song_date else None,
        )
        db.add(AlbumArtist(album_id=album.id, artist_id=artist.id))
        db.add(
            SongArtist(
                song_id=song.id,
                artist_id=artist.id,
                role=SongArtistRole.PRIMARY if primary else SongArtistRole.FEATURED,
            )
        )
        if secondary_date:
            secondary = await make_album(
                db,
                "Secondary album",
                release_date=date.fromisoformat(secondary_date),
                release_date_precision=DatePrecision.DAY,
            )
            await place(db, secondary, song, is_primary=False)
        await place(db, album, song, is_primary=True)
        await db.commit()
        artist_id, song_id = artist.id, song.id

    url = f"/api/v1/artists/{artist_id}/songs?singles=true&primary={str(primary).lower()}"
    response = await api.get(f"{url}&limit=1")
    assert response.status_code == 200
    page = response.json()
    assert page["total"] == int(included)
    assert [item["id"] for item in page["items"]] == ([song_id] if included else [])
    if included:
        assert page["items"][0]["album"] == "Primary album"
        next_page = (await api.get(f"{url}&offset=1")).json()
        assert next_page["items"] == []
        assert next_page["total"] == 1
    all_songs = (await api.get(f"/api/v1/artists/{artist_id}/songs")).json()
    assert all_songs["total"] == 1


async def test_albums_and_the_raw_response(api: AsyncClient, sessionmaker: SessionMaker) -> None:
    thom = (await arrange(sessionmaker))["thom"]

    albums = (await api.get(f"/api/v1/artists/{thom}/albums?sort=name")).json()
    assert [
        (a["base_name"], a["roles"], a["tracks_count"], a["artists"], a["labels"])
        for a in albums["items"]
    ] == [
        ("Album", ["Artist", "Producer"], 1, ["Thom"], ["Band"]),  # includes the track's credit
        ("Remixes", ["Producer"], 0, [], []),
    ]
    only_credited = (
        await api.get(f"/api/v1/artists/{thom}/albums?roles=Producer&sort=name")
    ).json()
    assert [a["base_name"] for a in only_credited["items"]] == ["Album", "Remixes"]
    assert only_credited["total"] == 2
    assert (await api.get(f"/api/v1/artists/{thom}/raw")).json() == {"id": 10}


async def test_album_participation_separates_own_releases_from_appearances(
    api: AsyncClient, sessionmaker: SessionMaker
) -> None:
    async with sessionmaker() as db:
        artist = await make_artist(db, "Current")
        other = await make_artist(db, "Other")
        producer, writer = CreditRole(name="Producer"), CreditRole(name="Writer")
        db.add_all([producer, writer])
        await db.flush()
        own_song = await make_song(db, "Own song")
        guest = await make_song(db, "Guest song")
        guest_again = await make_song(db, "Another guest song")
        produced = await make_song(db, "Production only")
        db.add_all(
            [
                SongArtist(song_id=own_song.id, artist_id=artist.id, role=SongArtistRole.PRIMARY),
                SongCredit(song_id=own_song.id, artist_id=artist.id, role_id=producer.id),
                SongCredit(song_id=produced.id, artist_id=artist.id, role_id=producer.id),
                SongCredit(song_id=produced.id, artist_id=artist.id, role_id=writer.id),
            ]
        )
        for song in (guest, guest_again, produced):
            db.add(SongArtist(song_id=song.id, artist_id=other.id, role=SongArtistRole.PRIMARY))
        for song in (guest, guest_again):
            db.add(SongArtist(song_id=song.id, artist_id=artist.id, role=SongArtistRole.FEATURED))
            db.add(SongCredit(song_id=song.id, artist_id=artist.id, role_id=producer.id))
        albums = {}
        for name in (
            "Own",
            "Co-main",
            "Guest",
            "Production",
            "Compilation",
            "Credit",
            "Future",
            "Unrelated",
        ):
            album = await make_album(db, name, is_released=name != "Future")
            albums[name] = album
            if name != "Own":
                db.add(AlbumArtist(album_id=album.id, artist_id=other.id, position=1))
        for name in ("Own", "Co-main"):
            db.add(AlbumArtist(album_id=albums[name].id, artist_id=artist.id, position=2))
        for name in ("Own", "Guest", "Credit", "Future"):
            db.add(AlbumCredit(album_id=albums[name].id, artist_id=artist.id, role_id=producer.id))
        await place(db, albums["Own"], own_song)
        await place(
            db, albums["Compilation"], own_song
        )  # song main artist is not album main artist
        await place(db, albums["Guest"], guest)
        await place(db, albums["Guest"], guest_again)  # repeated roles and a matching album credit
        await place(db, albums["Production"], produced)
        await db.commit()
        artist_id = artist.id

    url = f"/api/v1/artists/{artist_id}/albums"
    everything = (await api.get(f"{url}?sort=name")).json()
    assert [(a["base_name"], a["roles"]) for a in everything["items"]] == [
        ("Co-main", ["Artist"]),
        ("Compilation", ["Artist", "Producer"]),
        ("Credit", ["Producer"]),
        ("Guest", ["Featured", "Producer"]),
        ("Own", ["Artist", "Producer"]),
        ("Production", ["Producer", "Writer"]),
    ]
    assert everything["total"] == 6
    own = (await api.get(f"{url}?primary=true&sort=name")).json()
    assert [a["base_name"] for a in own["items"]] == ["Co-main", "Own"]
    assert own["total"] == 2
    appearances = (await api.get(f"{url}?primary=false&sort=name")).json()
    assert [a["base_name"] for a in appearances["items"]] == [
        "Compilation",
        "Credit",
        "Guest",
        "Production",
    ]
    assert appearances["total"] == 4
    assert all(a["artists"] == ["Other"] for a in appearances["items"])
    # All four appearances are produced, but the own album's duplicate credit never leaks in.
    for offset, expected in enumerate(["Compilation", "Credit", "Guest", "Production", None]):
        page = (
            await api.get(f"{url}?primary=false&roles=Producer&sort=name&limit=1&offset={offset}")
        ).json()
        assert [a["base_name"] for a in page["items"]] == ([expected] if expected else [])
        assert page["total"] == 4
    both = (await api.get(f"{url}?primary=false&roles=Producer&roles=Writer")).json()
    assert [a["base_name"] for a in both["items"]] == ["Production"]
    assert both["total"] == 1
    named = (await api.get(f"{url}?primary=false&q=Guest&roles=Featured")).json()
    assert [a["base_name"] for a in named["items"]] == ["Guest"]
    assert named["total"] == 1
    future = (await api.get(f"{url}?primary=false&include_unreleased=true&roles=Producer")).json()
    assert future["total"] == len(future["items"]) == 5
    detail = (await api.get(f"/api/v1/artists/{artist_id}")).json()
    assert detail["albums_count"] == 7  # includes the unreleased album, not the unrelated one
    assert {r["role"]: r["works"] for r in detail["album_roles"]} == {"Artist": 2, "Producer": 1}
    assert {r["role"]: r["works"] for r in detail["appearance_roles"]} == {
        "Artist": 1,
        "Featured": 1,
        "Producer": 5,
        "Writer": 1,
    }


async def test_participation_and_primary_filters_respect_removed_memberships(
    api: AsyncClient, sessionmaker: SessionMaker
) -> None:
    async with sessionmaker() as db:
        artist = await make_artist(db)
        album = await make_album(db)
        song = await make_song(db)
        producer = CreditRole(name="Producer")
        db.add(producer)
        await db.flush()
        credit = SongCredit(song_id=song.id, artist_id=artist.id, role_id=producer.id)
        db.add_all(
            [
                AlbumArtist(album_id=album.id, artist_id=artist.id),
                SongArtist(song_id=song.id, artist_id=artist.id, role=SongArtistRole.PRIMARY),
                credit,
            ]
        )
        track = await place(db, album, song)
        track_edit = AlbumTrackEdit(album_track_id=track.id, removed=True)
        db.add(track_edit)
        await db.commit()
        artist_id, album_id, song_id, credit_id = artist.id, album.id, song.id, credit.id

    url = f"/api/v1/artists/{artist_id}"
    albums = (await api.get(f"{url}/albums")).json()
    assert albums["items"][0]["roles"] == ["Artist"]  # a removed track contributes nothing
    assert (await api.get(f"{url}/songs?primary=false")).json()["total"] == 0
    async with sessionmaker() as db, db.begin():
        await db.execute(update(AlbumTrackEdit).values(removed=False))
        db.add(AlbumArtistEdit(album_id=album_id, artist_id=artist_id, removed=True))
    own = (await api.get(f"{url}/albums?primary=true")).json()
    assert own["items"] == []
    assert own["total"] == 0
    appearances = (await api.get(f"{url}/albums?primary=false")).json()
    assert appearances["total"] == 1
    assert appearances["items"][0]["roles"] == ["Artist", "Producer"]
    async with sessionmaker() as db, db.begin():
        db.add(
            SongArtistEdit(
                song_id=song_id, artist_id=artist_id, role=SongArtistRole.PRIMARY, removed=True
            )
        )
    albums = (await api.get(f"{url}/albums?primary=false")).json()
    assert albums["items"][0]["roles"] == ["Producer"]
    songs = (await api.get(f"{url}/songs?primary=false")).json()
    assert songs["total"] == 1
    assert songs["items"][0]["roles"] == ["Producer"]
    async with sessionmaker() as db, db.begin():
        db.add(SongCreditEdit(song_credit_id=credit_id, removed=True))
    albums = (await api.get(f"{url}/albums")).json()
    assert albums["items"] == []
    assert albums["total"] == 0
    detail = (await api.get(url)).json()
    assert detail["albums_count"] == 0
    assert detail["album_roles"] == []
    assert detail["appearance_roles"] == []


async def test_a_card_says_when_its_cover_is_marked_explicit(
    api: AsyncClient, sessionmaker: SessionMaker
) -> None:
    thom = (await arrange(sessionmaker))["thom"]
    async with sessionmaker() as db, db.begin():
        # Only the cover art with the same picture as the cover the album shows counts, not another art of the album.
        for name, art_url, explicit in (
            ("Album", "main.jpg", True),
            ("Remixes", "other.jpg", True),
        ):
            album = await db.scalar(select(Album).where(Album.base_name == name))
            assert album
            album.cover_url = "main.jpg"
            db.add(
                AlbumCoverArt(
                    genius_id=hash(name) % 10**6,
                    album_id=album.id,
                    position=1,
                    explicit=explicit,
                    image_url=art_url,
                    thumbnail_image_url=art_url,
                    genius_url="https://genius.com/x",
                )
            )

    items = (await api.get(f"/api/v1/artists/{thom}/albums?sort=name")).json()["items"]
    assert [(a["base_name"], a["cover_explicit"]) for a in items] == [
        ("Album", True),
        ("Remixes", False),
    ]


async def test_unreleased_albums_are_shown_only_on_request(
    api: AsyncClient, sessionmaker: SessionMaker
) -> None:
    thom = (await arrange(sessionmaker))["thom"]
    async with sessionmaker() as db, db.begin():
        await db.execute(
            update(Album).where(Album.base_name == "Remixes").values(is_released=False)
        )

    hidden = (await api.get(f"/api/v1/artists/{thom}/albums")).json()
    assert [a["base_name"] for a in hidden["items"]] == ["Album"]
    assert hidden["total"] == 1
    shown = (await api.get(f"/api/v1/artists/{thom}/albums?include_unreleased=true")).json()
    assert sorted(a["base_name"] for a in shown["items"]) == ["Album", "Remixes"]
    assert shown["total"] == 2


async def test_real_name_dates_and_profile_links(
    api: AsyncClient, sessionmaker: SessionMaker
) -> None:
    async with sessionmaker() as db:
        rich = await make_artist(
            db,
            "Rich",
            description="Richard Roe (born June 17, 1987) is a rapper.",
            real_name="Richard Roe",  # the import writes it from the description
        )
        # Genius sends "" for a missing link and bare handles for some networks.
        links = {"instagram": "rich", "spotify": "https://sp/rich", "tidal": ""}
        db.add(GeniusResponse(entity_type="artist", entity_id=rich.id, raw={"social_links": links}))
        plain = await make_artist(db, "Plain", description="Just a rapper.")
        await db.commit()

    detail = (await api.get(f"/api/v1/artists/{rich.id}")).json()
    assert detail["real_name"] == "Richard Roe"
    assert detail["born"] == {"date": "1987-06-17", "precision": "day"}
    assert detail["died"] is None
    assert detail["links"] == [
        {"kind": "spotify", "url": "https://sp/rich"},
        {"kind": "instagram", "url": "https://instagram.com/rich"},
    ]
    nothing = (await api.get(f"/api/v1/artists/{plain.id}")).json()
    assert (nothing["real_name"], nothing["born"], nothing["links"]) == (None, None, [])


async def test_clips_of_the_songs_of_the_artist_are_sorted_and_shown_once(
    api: AsyncClient, sessionmaker: SessionMaker
) -> None:
    thom = (await arrange(sessionmaker))["thom"]
    async with sessionmaker() as db, db.begin():
        songs = (
            await db.scalars(select(Song).order_by(Song.base_name))
        ).all()  # Guest, Own, Produced
        for song, views in zip(songs, (5, 50, 500), strict=True):
            song.view_count = views
        # one clip on two songs of the artist, one clip of a song the artist is not on
        db.add_all(
            [
                SongVideo(song_id=songs[0].id, url="https://y/a"),
                SongVideo(song_id=songs[1].id, url="https://y/a"),
                SongVideo(song_id=songs[2].id, url="https://y/b"),
                SongAudio(song_id=songs[2].id, provider="spotify", url="https://s/c"),
            ]
        )
        stranger = await make_song(db, "Stranger")
        db.add(SongVideo(song_id=stranger.id, url="https://y/d"))

    by_views = (await api.get(f"/api/v1/artists/{thom}/videos?sort=views")).json()

    assert [(v["url"], v["song_name"]) for v in by_views["items"]] == [
        ("https://y/b", "Produced"),
        ("https://y/a", "Own"),  # the song created first stands for the shared clip
    ]
    assert by_views["total"] == 2
    by_name = (await api.get(f"/api/v1/artists/{thom}/videos?sort=name")).json()
    assert [v["song_name"] for v in by_name["items"]] == ["Own", "Produced"]


async def test_collaborators_are_the_artists_of_the_shared_songs(
    api: AsyncClient, sessionmaker: SessionMaker
) -> None:
    async with sessionmaker() as db:
        main = await make_artist(db, "Main", genius_id=20)
        feat = await make_artist(db, "Feat", genius_id=21)
        prod = await make_artist(db, "Prod", genius_id=22)
        member = await make_artist(db, "Member", genius_id=23)
        company = await make_artist(db, "Label Co", genius_id=24)
        producer = CreditRole(name="Producer")
        writer = CreditRole(name="Writer")
        label = CreditRole(name="Label")
        db.add_all([producer, writer, label])
        await db.flush()
        one = await make_song(
            db, "One", release_date=date(2020, 5, 1), release_date_precision=DatePrecision.DAY
        )
        two = await make_song(
            db, "Two", release_date=date(2021, 6, 1), release_date_precision=DatePrecision.DAY
        )
        three = await make_song(
            db, "Three", release_date=date(2019, 1, 1), release_date_precision=DatePrecision.DAY
        )
        db.add_all(
            [
                SongArtist(song_id=one.id, artist_id=main.id, role=SongArtistRole.PRIMARY),
                SongArtist(song_id=one.id, artist_id=feat.id, role=SongArtistRole.FEATURED),
                SongCredit(song_id=one.id, artist_id=feat.id, role_id=writer.id),
                SongCredit(song_id=one.id, artist_id=prod.id, role_id=producer.id),
                SongCredit(song_id=one.id, artist_id=company.id, role_id=label.id),
                SongCredit(song_id=two.id, artist_id=main.id, role_id=producer.id),
                SongArtist(song_id=two.id, artist_id=feat.id, role=SongArtistRole.PRIMARY),
                SongCredit(song_id=two.id, artist_id=prod.id, role_id=writer.id),
                SongArtist(song_id=three.id, artist_id=member.id, role=SongArtistRole.PRIMARY),
                SongCredit(song_id=three.id, artist_id=main.id, role_id=producer.id),
                ArtistMember(group_id=main.id, member_id=member.id, position=1),
            ]
        )
        await db.commit()
        main_id, feat_id, prod_id = main.id, feat.id, prod.id

    url = f"/api/v1/artists/{main_id}/collaborators"
    everything = (await api.get(f"{url}?sort=name")).json()
    assert [
        (c["artist"]["base_name"], c["songs"], sorted(c["roles"]), c["latest"])
        for c in everything["items"]
    ] == [
        ("Feat", 2, ["Artist", "Featured", "Writer"], "2021-06-01"),
        ("Member", 1, ["Artist"], "2019-01-01"),
        ("Prod", 2, ["Producer", "Writer"], "2021-06-01"),
    ]
    # The label company behind the credit is not a colleague, and the artist is not its own collaborator.
    assert everything["total"] == 3
    # The roles of the artist itself on the shared songs are what it was doing there.
    featured = (await api.get(f"{url}?roles=Featured")).json()
    assert [c["artist"]["base_name"] for c in featured["items"]] == ["Feat"]
    assert featured["total"] == 1
    both = (await api.get(f"{url}?roles=Producer&roles=Writer")).json()
    assert [c["artist"]["base_name"] for c in both["items"]] == ["Prod"]
    assert both["total"] == 1
    # The members of the group can be left out: the members block shows them already.
    hidden = (await api.get(f"{url}?hide_members=true&sort=name")).json()
    assert [c["artist"]["base_name"] for c in hidden["items"]] == ["Feat", "Prod"]
    assert hidden["total"] == 2
    # By default the most shared songs come first; the newest shared release orders the third way.
    most = (await api.get(f"{url}?limit=1")).json()
    assert most["items"][0]["artist"]["id"] == min(feat_id, prod_id)
    assert most["total"] == 3
    released = (await api.get(f"{url}?sort=released")).json()
    assert [c["artist"]["base_name"] for c in released["items"]] == ["Feat", "Prod", "Member"]
    detail = (await api.get(f"/api/v1/artists/{main_id}")).json()
    assert {r["role"]: r["artists"] for r in detail["collaboration_roles"]} == {
        "Artist": 2,
        "Featured": 1,
        "Producer": 1,
        "Writer": 2,
    }

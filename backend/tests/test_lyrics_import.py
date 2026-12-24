from pathlib import Path

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from music_backend.enums import ImportKind, ImportState
from music_backend.imports.common import Task
from music_backend.models import Song
from tests.fakes import FakeGenius, import_all, song_payload

type SessionMaker = async_sessionmaker[AsyncSession]

URL = "https://genius.com/songs/28"  # the url song_payload gives
PAGE = (
    '<div data-lyrics-container="true">[Verse 1]<br>first line<br>second line'
    "<br><br>[Chorus]<br>sung line</div>"
)
TEXT = "[Verse 1]\nfirst line\nsecond line\n\n[Chorus]\nsung line"


async def test_the_import_writes_the_text_of_the_song_page(
    sessionmaker: SessionMaker, tmp_path: Path
) -> None:
    fake = FakeGenius(pages={URL: PAGE})

    failures = await import_all(sessionmaker, fake, Task(ImportKind.SONG, 28), lyrics_dir=tmp_path)

    assert failures == []
    assert (tmp_path / "28.txt").read_text(encoding="utf-8") == TEXT + "\n"
    assert f"page {URL}" in fake.calls


async def test_a_file_put_by_hand_is_never_overwritten(
    sessionmaker: SessionMaker, tmp_path: Path
) -> None:
    (tmp_path / "28.txt").write_text("hand written\n", encoding="utf-8")
    fake = FakeGenius(pages={URL: PAGE})

    await import_all(sessionmaker, fake, Task(ImportKind.SONG, 28), lyrics_dir=tmp_path)

    assert (tmp_path / "28.txt").read_text(encoding="utf-8") == "hand written\n"
    assert f"page {URL}" not in fake.calls


async def test_an_instrumental_is_not_asked_for(sessionmaker: SessionMaker, tmp_path: Path) -> None:
    fake = FakeGenius(songs={28: song_payload(28, instrumental=True)}, pages={URL: PAGE})

    await import_all(sessionmaker, fake, Task(ImportKind.SONG, 28), lyrics_dir=tmp_path)

    assert not (tmp_path / "28.txt").exists()
    assert not [call for call in fake.calls if call.startswith("page ")]


async def test_a_page_without_text_leaves_no_file(
    sessionmaker: SessionMaker, tmp_path: Path
) -> None:
    await import_all(sessionmaker, FakeGenius(), Task(ImportKind.SONG, 28), lyrics_dir=tmp_path)

    assert not (tmp_path / "28.txt").exists()


async def test_only_section_names_are_not_a_text(
    sessionmaker: SessionMaker, tmp_path: Path
) -> None:
    fake = FakeGenius(pages={URL: '<div data-lyrics-container="true">[Instrumental]</div>'})

    await import_all(sessionmaker, fake, Task(ImportKind.SONG, 28), lyrics_dir=tmp_path)

    assert not (tmp_path / "28.txt").exists()


async def test_a_refused_page_is_a_warning_not_a_failed_import(
    sessionmaker: SessionMaker, tmp_path: Path
) -> None:
    fake = FakeGenius(bad_pages={URL})

    failures = await import_all(sessionmaker, fake, Task(ImportKind.SONG, 28), lyrics_dir=tmp_path)

    assert failures == []
    assert not (tmp_path / "28.txt").exists()
    async with sessionmaker() as db:
        song = await db.scalar(select(Song).where(Song.genius_id == 28))
    assert song is not None
    assert song.import_state is ImportState.FULL

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import make_url


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # Local dev default matching compose.yaml; override with DATABASE_URL.
    database_url: str = "postgresql+asyncpg://music:music@localhost:5432/music"
    # The collectives are curated by hand and outlive the library: they have a database of their own in the same server.
    # `make reset` rebuilds only the library; `make reset-collectives` empties this one. Unset means the library's
    # database with `_collectives` after its name (`music_collectives`).
    collectives_database_url: str | None = None
    # The favorites of the Lists page are curated by hand too: their own database survives `make reset` together with
    # the collectives. Unset means the library's database with `_favorites` after its name.
    favorites_database_url: str | None = None
    genius_base_url: str = "https://genius.com/api"
    # Closed songs answer 403 to anonymous users; with a user token (`GENIUS_USER_TOKEN` in `backend/.env`, from the OAuth flow in `docs/genius-api-notes.md`) they
    # are read from the official API.
    genius_official_url: str = "https://api.genius.com"
    genius_user_token: str | None = None
    # Politeness towards Genius: minimum pause between two requests.
    # 5 requests a second. The official API announces 10 000 an hour (x-ratelimit-limit, 2.8 a second);
    # the public API publishes no limit, so this is a bet; a 429 stops the import (see RateLimitedError).
    genius_min_interval_s: float = 0.2
    # Pause before the first retry of a failed request; it grows with each further attempt.
    genius_retry_backoff_s: float = 2.0
    # The lyrics are in no API: at import the song page is read and its text written here, one file per song named
    # by its Genius id (`<genius id>.txt`); a file put by hand is never overwritten. A song without a file (an
    # instrumental, a page without text) shows no lyrics. The folder is not in git (`lyrics/` in `.gitignore`).
    lyrics_dir: Path = Path(__file__).resolve().parents[3] / "lyrics"
    # Groups of artists, one file per group (`<genius id>.json`): kept outside of the database, so that a clean start
    # (`make reset`) does not lose them and a group can be imported again at once. In git, they are small.
    groups_dir: Path = Path(__file__).resolve().parents[3] / "groups"
    # Local-only shortcut: every request acts as the admin user. Turn off when real login exists.
    dev_auto_login: bool = True


@lru_cache
def get_settings() -> Settings:
    return Settings()


def collectives_url(settings: Settings) -> str:
    if settings.collectives_database_url:
        return settings.collectives_database_url
    library = make_url(settings.database_url)
    return library.set(database=f"{library.database}_collectives").render_as_string(
        hide_password=False
    )


def favorites_url(settings: Settings) -> str:
    if settings.favorites_database_url:
        return settings.favorites_database_url
    library = make_url(settings.database_url)
    return library.set(database=f"{library.database}_favorites").render_as_string(
        hide_password=False
    )

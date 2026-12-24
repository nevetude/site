"""Rebuilding a database from nothing: `python -m music_backend.reset [main|collectives|favorites]`.

`make reset` runs it for the library and then the migrations build it again. For the collectives and the favorites it
drops and makes the database and its table at once, so nothing else has to run; stop the API first, as with the library.
"""

import asyncio
import sys

from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import create_async_engine

from music_backend.collectives import open_store
from music_backend.config import collectives_url, favorites_url, get_settings
from music_backend.favorites import open_store as open_favorites_store


async def recreate(url: str) -> None:
    target = make_url(url)
    server = create_async_engine(target.set(database="postgres"), isolation_level="AUTOCOMMIT")
    async with server.connect() as conn:
        await conn.execute(text(f'DROP DATABASE IF EXISTS "{target.database}" WITH (FORCE)'))
        await conn.execute(text(f'CREATE DATABASE "{target.database}"'))
    await server.dispose()


async def reset(which: str) -> None:
    settings = get_settings()
    if which in ("collectives", "favorites"):
        url = collectives_url(settings) if which == "collectives" else favorites_url(settings)
        await recreate(url)
        store = await open_store(url) if which == "collectives" else await open_favorites_store(url)
        await store.close()
    else:
        await recreate(settings.database_url)


if __name__ == "__main__":
    asyncio.run(reset(sys.argv[1] if len(sys.argv) > 1 else "main"))

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel
from sqlalchemy import select

from music_backend.api.deps import EditorDep, SessionDep
from music_backend.enums import ImportState
from music_backend.genius_search import aliases, found_artists
from music_backend.imports.client import GeniusError
from music_backend.models import Artist

router = APIRouter(prefix="/api/v1/genius", tags=["genius"])


class ArtistSearchHit(BaseModel):
    genius_id: int
    name: str
    image_url: str | None
    # The Genius page, so the artist can be opened before it is read into the library.
    url: str | None
    # The other names Genius lists for the artist, e.g. "Mikel Barkley & KEL KILLUMINATI" for KEL.
    aliases: list[str]
    # None: not in our database yet; STUB or FULL: already there.
    db_state: ImportState | None
    artist_id: int | None


@router.get("/search/artists")
async def search_genius_artists(
    q: str,
    request: Request,
    session: SessionDep,
    _: EditorDep,
) -> list[ArtistSearchHit]:
    try:
        data = await request.app.state.genius.get("/search/artists", {"q": q})
    except GeniusError as error:
        raise HTTPException(502, str(error)) from error

    results = found_artists(data)
    known = {
        artist.genius_id: artist
        for artist in await session.scalars(
            select(Artist).where(Artist.genius_id.in_([r["id"] for r in results]))
        )
    }
    return [
        ArtistSearchHit(
            genius_id=r["id"],
            name=r["name"],
            image_url=r.get("image_url"),
            url=r.get("url"),
            aliases=aliases(r),
            db_state=known[r["id"]].import_state if r["id"] in known else None,
            artist_id=known[r["id"]].id if r["id"] in known else None,
        )
        for r in results
    ]

"""The favorites of the Lists page: the artists and groups marked by hand, in their own database.

A favorite is one artist. Its category follows the artist's type while the artist is in the library; after a clean
library it stays in the category it had when it was marked.
"""

from typing import cast

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel
from sqlalchemy import case, select

from music_backend.api.deps import EditorDep, SessionDep, UserDep
from music_backend.api.names import artist_name
from music_backend.api.queries import artist_ref_columns
from music_backend.collectives import Store
from music_backend.enums import ArtistType
from music_backend.favorites import (
    FavoriteArtist,
    FavoriteKind,
    kind_of,
    remove,
    reorder,
    save,
)
from music_backend.models import ArtistView

router = APIRouter(prefix="/api/v1/favorites", tags=["favorites"])


class FavoriteCard(BaseModel):
    genius_id: int
    artist_id: (
        int | None
    )  # None while the library has no such artist (after a reset, before the import)
    base_name: str
    cover_url: str | None
    artist_type: ArtistType | None
    kind: FavoriteKind


class FavoriteIn(BaseModel):
    genius_id: int


class FavoriteOrderIn(BaseModel):
    kind: FavoriteKind
    ids: list[int]


def store_of(request: Request) -> Store:
    return cast(Store, request.app.state.favorites)


@router.get("")
async def list_favorites(request: Request, session: SessionDep, _: UserDep) -> list[FavoriteCard]:
    async with store_of(request).sessions() as db:
        rows = (
            await db.scalars(
                select(FavoriteArtist).order_by(
                    case(
                        (FavoriteArtist.kind == "group", 0),
                        (FavoriteArtist.kind == "label", 1),
                        else_=2,
                    ),
                    FavoriteArtist.sort_order,
                    FavoriteArtist.id,
                )
            )
        ).all()
    if not rows:
        return []
    name = artist_name(ArtistView.id)
    found = {
        artist.genius_id: artist
        for artist in await session.execute(
            select(*artist_ref_columns(name)).where(
                ArtistView.genius_id.in_({row.genius_id for row in rows})
            )
        )
        if artist.genius_id is not None
    }
    cards = []
    for row in rows:
        artist = found.get(row.genius_id)
        kind: FavoriteKind = (
            kind_of(artist.artist_type) if artist is not None else cast(FavoriteKind, row.kind)
        )
        cards.append(
            FavoriteCard(
                genius_id=row.genius_id,
                artist_id=artist.id if artist else None,
                base_name=artist.base_name if artist else row.base_name,
                cover_url=artist.cover_url if artist else row.cover_url,
                artist_type=artist.artist_type if artist else None,
                kind=kind,
            )
        )
    return cards


@router.post("", status_code=204)
async def add_favorite(
    body: FavoriteIn, request: Request, session: SessionDep, _: EditorDep
) -> None:
    artist = await session.scalar(select(ArtistView).where(ArtistView.genius_id == body.genius_id))
    if artist is None or artist.genius_id is None:
        raise HTTPException(404, "Artist is not in the library")
    await save(store_of(request), artist)


@router.put("/order", status_code=204)
async def reorder_favorites(body: FavoriteOrderIn, request: Request, _: EditorDep) -> None:
    await reorder(store_of(request), body.kind, body.ids)


@router.delete("/{genius_id}", status_code=204)
async def remove_favorite(genius_id: int, request: Request, _: EditorDep) -> None:
    await remove(store_of(request), genius_id)

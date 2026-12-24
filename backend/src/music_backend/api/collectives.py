"""The collectives: the artists marked as a collective, in their own database (`collectives.py`).

The list follows the type of an artist (`PATCH /artists/{id}` puts an artist into it and takes it out), and is kept
when a clean library is built again: an artist the library does not have yet is shown with the name and the cover the
list kept, and is linked to once it is imported.
"""

from typing import cast

from fastapi import APIRouter, Request
from pydantic import BaseModel
from sqlalchemy import case, select, update

from music_backend.api.deps import EditorDep, SessionDep, UserDep
from music_backend.api.names import artist_name
from music_backend.api.queries import artist_ref_columns
from music_backend.collectives import CollectiveArtist, Store, remove, save
from music_backend.enums import ArtistType
from music_backend.models import ArtistView

router = APIRouter(prefix="/api/v1/collectives", tags=["collectives"])


class CollectiveCard(BaseModel):
    genius_id: int
    artist_id: (
        int | None
    )  # None while the library has no such artist (after a reset, before the import)
    base_name: str
    cover_url: str | None


def store_of(request: Request) -> Store:
    return cast(Store, request.app.state.collectives)


async def follow_type(store: Store, artist: ArtistView) -> None:
    """The list is exactly the artists whose type is `collective`; the row is a copy of the whole artist."""
    if artist.genius_id is None:  # an artist made by hand has no place in the list of Genius ids
        return
    if artist.artist_type is ArtistType.COLLECTIVE:
        await save(store, artist)
    else:
        await remove(store, artist.genius_id)


@router.get("")
async def list_collectives(
    request: Request, session: SessionDep, _: UserDep
) -> list[CollectiveCard]:
    async with store_of(request).sessions() as db:
        rows = (await db.scalars(select(CollectiveArtist).order_by(CollectiveArtist.sort_order))).all()
    if not rows:
        return []
    name = artist_name(ArtistView.id)
    found = {
        row.genius_id: row
        for row in await session.execute(
            select(*artist_ref_columns(name)).where(
                ArtistView.genius_id.in_({row.genius_id for row in rows})
            )
        )
    }
    cards = []
    for row in rows:
        artist = found.get(row.genius_id)
        cards.append(
            CollectiveCard(
                genius_id=cast(int, row.genius_id),  # every row of the store is a Genius artist
                artist_id=artist.id if artist else None,
                base_name=artist.base_name if artist else row.base_name,
                cover_url=artist.cover_url if artist else row.cover_url,
            )
        )
    return cards


@router.put("/order", status_code=204)
async def reorder_collectives(
    request: Request,
    _: EditorDep,
    ids: list[int],
) -> None:
    if not ids:
        return
    order = case(
        {genius_id: index for index, genius_id in enumerate(ids, start=1)},
        value=CollectiveArtist.genius_id,
    )
    async with store_of(request).sessions() as db:
        await db.execute(
            update(CollectiveArtist)
            .where(CollectiveArtist.genius_id.in_(ids))
            .values(sort_order=order)
        )
        await db.commit()


@router.delete("/{genius_id}", status_code=204)
async def remove_collective(genius_id: int, request: Request, _: EditorDep) -> None:
    """For an entry whose artist the library does not have (another one goes out by its type)."""
    await remove(store_of(request), genius_id)

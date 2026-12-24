"""Reading a roster typed as text: names, roles and years, before anything is saved."""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from music_backend.api.deps import EditorDep
from music_backend.enums import ArtistRole
from music_backend.roster import parse_roster, sort_members

router = APIRouter(prefix="/api/v1/roster", tags=["roster"])


class RosterIn(BaseModel):
    text: str


class RosterMemberOut(BaseModel):
    name: str
    aliases: list[str]
    roles: list[ArtistRole]
    unknown_roles: list[str]
    start: str | None
    end: str | None
    active: bool | None
    has_left: bool
    years: str


@router.post("/parse")
async def parse(body: RosterIn, _: EditorDep) -> list[RosterMemberOut]:
    """The members in the text, oldest first. A word that is not a role comes back as unknown."""
    try:
        members = sort_members(parse_roster(body.text))
    except ValueError as error:
        raise HTTPException(422, str(error)) from error
    return [
        RosterMemberOut(
            name=member.name,
            aliases=list(member.aliases),
            roles=list(member.roles),
            unknown_roles=list(member.unknown_roles),
            start=member.start,
            end=member.end,
            active=member.active,
            has_left=member.has_left,
            years=member.years,
        )
        for member in members
    ]

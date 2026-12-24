"""Reading a roster typed as text, the way people write one in a wiki or a chat.

An entry is a name, an optional alias, and one or more parenthesised groups of roles and years:

    Diamondsonmydick (vocals)
    Hi-C (vocals, producer, 2017-21)
    A$AP TyY (vocals) (2014-present)
    Krxxk (2021)

Entries are separated by commas or new lines; commas inside brackets and parentheses do not
separate. Roles are matched to `ArtistRole`; a word that is not a role is kept as unknown so the
caller can show it instead of silently losing it.
"""

import re
from dataclasses import dataclass

from music_backend.enums import ArtistRole

_DASHES = re.compile(r"\s*[-\u2010\u2011\u2012\u2013\u2014\u2015\u2212]\s*")
_PERIOD = re.compile(r"(?P<start>\?|\d{4})(?:-(?P<end>\?|\d{2,4}|present|now))?", re.IGNORECASE)
_BRACKET_ALIAS = re.compile(r"\[\s*aka\s+(?P<alias>[^\]]+?)\s*\]", re.IGNORECASE)
_PLAIN_ALIAS = re.compile(r"\s+aka\s+(?P<alias>.+?)(?=\s*\(|\Z)", re.IGNORECASE)
_PRESENT = {"present", "now"}
_DASH = "\u2013"  # the dash of the years, as the page shows them

_ROLE_WORDS: dict[str, ArtistRole] = {
    **{role.value: role for role in ArtistRole},
    "founders": ArtistRole.FOUNDER,
    "producers": ArtistRole.PRODUCER,
    "production": ArtistRole.PRODUCER,
    "beatmaker": ArtistRole.PRODUCER,
    "beats": ArtistRole.PRODUCER,
    "art": ArtistRole.ARTWORK,
    "designer": ArtistRole.DESIGN,
    # Singing is what a member is, not an instrument beside it: a roster that says vocals says Artist.
    "vocal": ArtistRole.ARTIST,
    "vocals": ArtistRole.ARTIST,
    "singer": ArtistRole.ARTIST,
    "rapper": ArtistRole.ARTIST,
    "mc": ArtistRole.ARTIST,
}


@dataclass(slots=True, frozen=True)
class Member:
    name: str
    aliases: tuple[str, ...] = ()
    years: str = "?"  # "2017-2021" (with an en dash), "2013-?" or "present"
    start: str | None = None  # the year the member joined
    end: str | None = None  # the year the member left; none while they are present
    active: bool | None = None  # true: present, false: left, none: the year is unknown
    roles: tuple[ArtistRole, ...] = ()
    unknown_roles: tuple[str, ...] = ()  # words in the list that name no role

    @property
    def has_left(self) -> bool:
        """Whether the member left at a time nobody knows: an end of "?" and no year. A known end says it itself."""
        return self.end is None and not (
            self.years in {"?", f"?{_DASH}?", "present"} or self.years.endswith("present")
        )


def split_entries(text: str) -> list[str]:
    """Split on commas and line breaks outside `[...]` and `(...)`."""
    parts: list[str] = []
    current: list[str] = []
    depth = 0
    for char in text:
        if char in "([":
            depth += 1
        elif char in ")]" and depth > 0:
            depth -= 1
        if (char == "," or char == "\n") and depth == 0:
            entry = "".join(current).strip()
            if entry:
                parts.append(entry)
            current = []
            continue
        current.append(char)
    entry = "".join(current).strip()
    if entry:
        parts.append(entry)
    return parts


def _split_aliases(value: str) -> tuple[str, ...]:
    return tuple(part.strip() for part in re.split(r"[,;]", value) if part.strip())


def _split_tail(entry: str) -> tuple[str, tuple[str, ...], str | None]:
    """Return the name, the aliases, and the contents of the groups at the end, joined by commas."""
    aliases: list[str] = []

    def take(match: re.Match[str]) -> str:
        aliases.extend(_split_aliases(match["alias"]))
        return " "

    text = _BRACKET_ALIAS.sub(take, entry)
    plain = _PLAIN_ALIAS.search(text)
    if plain is not None:
        aliases.extend(_split_aliases(plain["alias"]))
        text = f"{text[: plain.start()]} {text[plain.end() :]}"
    text = text.strip()
    groups: list[str] = []
    while text.endswith(")"):
        depth = 0
        opening = -1
        for index in range(len(text) - 1, -1, -1):
            char = text[index]
            if char == ")":
                depth += 1
            elif char == "(":
                depth -= 1
                if depth == 0:
                    opening = index
                    break
        if opening < 0:
            break
        groups.append(text[opening + 1 : -1])
        text = text[:opening].rstrip()
    content = ",".join(reversed(groups)) if groups else None
    return text, tuple(aliases), content


def _expand_end(end: str, start: str | None) -> str:
    if len(end) == 4:
        return end
    if start is None:
        return f"20{end}"
    year = int(start[:2]) * 100 + int(end)
    if year < int(start):
        year += 100
    return str(year)


def _parse_period(raw: str | None) -> tuple[str | None, str | None, bool | None, str]:
    """Return `(start, end, active, years)` for the text that names the years."""
    if raw is None:
        return None, None, None, "?"
    text = _DASHES.sub("-", raw).strip()
    if not text or text == "?":
        return None, None, None, "?"
    if text.lower() in _PRESENT:
        return None, None, True, "present"
    match = _PERIOD.fullmatch(text)
    if match is None:
        raise ValueError(f"cannot parse years: {raw!r}")
    start = None if match["start"] == "?" else match["start"]
    end_raw = match["end"]
    if end_raw is None:
        if start is None:
            return None, None, None, "?"
        return start, start, False, start
    if end_raw.lower() in _PRESENT:
        return start, None, True, f"{start or '?'}{_DASH}present"
    if end_raw == "?":
        return start, None, None, f"{start or '?'}{_DASH}?"
    end = _expand_end(end_raw, start)
    return start, end, False, f"{start or '?'}{_DASH}{end}"


def _period_token(text: str) -> bool:
    return text == "?" or text.lower() in _PRESENT or _PERIOD.fullmatch(text) is not None


def _content(
    content: str | None,
) -> tuple[tuple[ArtistRole, ...], tuple[str, ...], str | None, str | None, bool | None, str]:
    if content is None:
        return (), (), None, None, None, "?"
    period: str | None = None
    roles: list[ArtistRole] = []
    unknown: list[str] = []
    for token in content.split(","):
        token = token.strip()
        if not token:
            continue
        cleaned = _DASHES.sub("-", token)
        if _period_token(cleaned):
            period = period or token
            continue
        role = _ROLE_WORDS.get(cleaned.casefold())
        if role is None:
            if any(char.isdigit() for char in token):
                raise ValueError(f"cannot parse years: {token!r}")
            unknown.append(token)
        elif role not in roles:
            roles.append(role)
    start, end, active, years = _parse_period(period)
    return tuple(roles), tuple(unknown), start, end, active, years


def parse_entry(entry: str) -> Member:
    name, aliases, content = _split_tail(entry)
    if not name:
        raise ValueError(f"a member without a name: {entry!r}")
    roles, unknown, start, end, active, years = _content(content)
    return Member(
        name=name,
        aliases=aliases,
        years=years,
        start=start,
        end=end,
        active=active,
        roles=roles,
        unknown_roles=unknown,
    )


def sort_members(members: list[Member]) -> list[Member]:
    """Oldest first; a member whose start year is unknown goes last, in the order of names."""

    def key(member: Member) -> tuple[int, int, str]:
        if member.start is None:
            return 1, 0, member.name.casefold()
        return 0, int(member.start), member.name.casefold()

    return sorted(members, key=key)


def parse_roster(text: str) -> list[Member]:
    return [parse_entry(entry) for entry in split_entries(text)]

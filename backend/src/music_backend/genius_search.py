"""Reading the artist search of Genius, and picking the artist a typed name stands for."""

import re
import unicodedata
from typing import Any


def found_artists(data: Any) -> list[dict[str, Any]]:
    """The artists of a search answer. Genius usually wraps them in sections, but its artists search may
    also give a plain list; both are read, and an artist that appears twice is kept once."""
    found: list[dict[str, Any]] = []

    def collect(item: Any) -> None:
        if not isinstance(item, dict):
            return
        artist = item.get("result") or item.get("artist") or item
        if isinstance(artist.get("id"), int) and isinstance(artist.get("name"), str):
            found.append(artist)

    artists = data.get("artists") if isinstance(data, dict) else data
    if isinstance(artists, list):
        for item in artists:
            collect(item)
    if isinstance(data, dict):
        for item in data.get("hits") or []:
            collect(item)
        for section in data.get("sections") or []:
            if section.get("type") not in ("artist", "artists"):
                continue
            for item in section.get("hits") or []:
                collect(item)

    unique = {artist["id"]: artist for artist in found}
    return list(unique.values())


def aliases(artist: dict[str, Any]) -> list[str]:
    names = artist.get("alternate_names") or artist.get("aliases") or []
    if not isinstance(names, list):
        return []
    return list(
        dict.fromkeys(name.strip() for name in names if isinstance(name, str) and name.strip())
    )


def name_key(name: str) -> str:
    """A name without case, punctuation or spaces: `$` is what names like A$AP write an S with, and a note in
    parentheses (J. Scott (USA)) is not part of the name."""
    text = re.sub(r"[([].*?[)\]]", "", name)
    text = unicodedata.normalize("NFKD", text).casefold().replace("$", "s")
    return "".join(char for char in text if char.isalnum())


def best_artist(artists: list[dict[str, Any]], wanted: str) -> dict[str, Any] | None:
    """The artist of the hits that fits the name best: the same name (or one it is also known by), then a name the
    typed one is a long enough tail of (P on the Boards: A$AP P On The Boards). None when no hit fits."""
    key = name_key(wanted)
    best: dict[str, Any] | None = None
    best_score = 0
    for artist in artists:
        names = [artist["name"], *aliases(artist)]
        keys = [name_key(name) for name in names]
        if key in keys:
            score = 2
        elif any(
            (len(key) >= 6 and candidate.endswith(key))
            or (len(candidate) >= 6 and key.endswith(candidate))
            for candidate in keys
        ):
            score = 1
        else:
            score = 0
        if score > best_score:
            best, best_score = artist, score
    return best

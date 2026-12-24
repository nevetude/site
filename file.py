"""Проверка доступа к Genius: официальный API (с токеном) и публичный (как его читает наш импорт).

Запуск:  GENIUS_TOKEN=... python3 check_genius.py
Токен берётся только из переменной окружения и уходит только на api.genius.com.
Публичный API запрашивается без токена и с тем же честным User-Agent, что у импорта.
"""

import json
import os
import sys
import urllib.error
import urllib.request

USER_AGENT = "music-research/0.1 (personal project, low volume)"
TOKEN = os.environ.get("GENIUS_TOKEN")

# (имя, хост, путь, нужен ли токен)
CHECKS = [
    ("official /account", "https://api.genius.com", "/account", True),
    ("official artist", "https://api.genius.com", "/artists/1421", True),
    (
        "official artist albums",
        "https://api.genius.com",
        "/artists/1421/albums?per_page=3",
        True,
    ),
    (
        "official artist songs",
        "https://api.genius.com",
        "/artists/1421/songs?per_page=3",
        True,
    ),
    ("official album", "https://api.genius.com", "/albums/2", True),
    (
        "official album tracks",
        "https://api.genius.com",
        "/albums/2/tracks?per_page=3",
        True,
    ),
    ("public search", "https://genius.com/api", "/search/artist?q=eminem", False),
    (
        "public artist albums",
        "https://genius.com/api",
        "/artists/1421/albums?per_page=3",
        False,
    ),
    ("public album", "https://genius.com/api", "/albums/2", False),
]

# Поля, которые импорт читает напрямую у альбома (backend/src/music_backend/imports/album.py).
ALBUM_FIELDS = [
    "cover_art_thumbnail_url",
    "updated_at",
    "release_date_components",
    "performance_groups",
]


def fetch(
    host: str, path: str, token: str | None
) -> tuple[int | None, dict[str, str], bytes]:
    headers = {"User-Agent": USER_AGENT, "Accept": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    request = urllib.request.Request(host + path, headers=headers)
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            return response.status, dict(response.headers), response.read()
    except urllib.error.HTTPError as error:  # 4xx и 5xx тоже интересны: читаем тело
        return error.code, dict(error.headers), error.read()
    except OSError as error:
        print(f"    нет соединения: {error!r}")
        return None, {}, b""


def describe(status: int, headers: dict[str, str], body: bytes) -> str:
    """Кто ответил: Cloudflare (HTML-проверка) или сам Genius (JSON), и что внутри."""
    if headers.get("cf-mitigated") == "challenge":
        return "Cloudflare просит пройти проверку на бота (HTML, не JSON)"
    try:
        data = json.loads(body)
    except ValueError:
        return f"не JSON ({headers.get('content-type')}), {len(body)} байт"
    message = data.get("meta", {}).get("message")
    response = data.get("response")
    if not isinstance(response, dict):
        return f"JSON, meta.message={message!r}"
    parts = [f"ключи response: {', '.join(response)}"]
    album = response.get("album")
    if isinstance(album, dict):
        missing = [name for name in ALBUM_FIELDS if name not in album]
        parts.append(f"нет полей, которые читает импорт: {missing or 'всё на месте'}")
    return "; ".join(parts)


def main() -> None:
    if not TOKEN:
        print("GENIUS_TOKEN не задан: официальные запросы будут пропущены.\n")
    for name, host, path, needs_token in CHECKS:
        print(f"== {name}: {host}{path}")
        if needs_token and not TOKEN:
            print("    пропущено (нет токена)")
            continue
        status, headers, body = fetch(host, path, TOKEN if needs_token else None)
        if status is None:
            continue
        print(f"    HTTP {status}: {describe(status, headers, body)}")
    sys.exit(0)


main()

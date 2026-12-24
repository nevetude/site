# ADR 0007: Collectives in a database of their own

Status: accepted (decisions of the user, 2026-11-23).

## What the user wanted
1. A page of its own for **collectives**, opened from the header and named **Collectives**.
2. A collective is a kind of artist (a label, a band, a crew) and is shown in the metadata of other entities exactly as
   a label is (the row "Collective" of an album).
3. The collectives are kept in a database **separate from the library**, which `make reset` does not delete; a command
   of its own empties it.
4. No page for a collective of its own: it is used as an artist (the import, the links, the release lists stay the
   artist's).
5. The type of an artist is changed by **buttons on the artist cards of the home page**, cycling
   Collective → Label → Group → Person, instead of opening the artist page and choosing the type there.

## The artist type (`enums.py`)
- `ArtistType.COLLECTIVE` is a new value of a text column: no migration, as with every enum value.
- The type lives in the edit layer (`artist_edit.artist_type`) like every field set by hand; Genius never gives it.
  `PATCH /artists/{id}` keeps being the one write that changes a type (and `reset: ["artist_type"]` takes the edit back).

## The list and its database (`collectives.py`)
- The list **is exactly the artists whose type is `collective`**: nobody adds an entry to it, the type does. A second
  database in the same Postgres server keeps a **copy of the whole artist** in a table of its own, `artist` (the same
  columns as the library's `artist`: the shared mixins, the API fields, the type and the import state), so the list
  survives `make reset`, when the library and its edits are gone.
- `PATCH /artists/{id}` with `artist_type` (or a reset of it) reads the artist back and writes or refreshes that row
  (`api/collectives.py::follow_type`), or deletes it. An artist made by hand (no Genius id) has no place in the list.
- On the start of the API (`collectives.py::sync`) a row is made or refreshed for every artist the library already
  calls a collective; a row whose artist the library has lost stays as it is. A database of the first version (one
  table `collective` with the Genius id, the name and the cover) moves its rows into `artist` and drops the old table.
- `GET /collectives` merges the stored rows with the library: an artist the library has gives its name and cover as
  they are now; one the library lost shows the stored name and cover, with `artist_id: null`, until the import brings
  it back.
- `DELETE /collectives/{genius_id}` drops a stored row whose artist the library no longer has (a row of an artist that is
  in the library goes out by its type).
- The database is made on the first start of the API (`open_store`): `CREATE DATABASE` if missing and `create_all` for
  its tables, outside the migrations of the library. The name is `collectives_database_url` or the library's name
  with `_collectives` after it (`music` → `music_collectives`).
- Commands: `make reset` drops and rebuilds only the library (it no longer deletes the volume of the container, which
  would take the collectives with it); `make reset-collectives` drops and makes the collectives database again;
  `python -m music_backend.reset main|collectives` is what both call.

## Why not the alternatives
- *A table in the library*: `make reset` would empty the list with everything else, which the user ruled out.
- *A JSON file like the groups*: the list has to be read with the names and covers of the library, so it is a database
  read joined across two databases in code; a file would put the same work on every request and one more format.
- *A page of a collective*: not wanted yet; a collective is an artist and links to the artist page as a label does.

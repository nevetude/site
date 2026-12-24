from music_backend.genius_search import best_artist


def hit(genius_id: int, name: str, *aliases: str) -> dict[str, object]:
    return {"id": genius_id, "name": name, "alternate_names": list(aliases)}


def test_a_name_is_matched_without_case_punctuation_and_stylised_s() -> None:
    assert best_artist([hit(1, "A$AP Dom")], "ASAP Dom") == hit(1, "A$AP Dom")
    assert best_artist([hit(2, "Da$h")], "Dash") == hit(2, "Da$h")


def test_a_long_tail_of_a_name_is_enough() -> None:
    assert best_artist([hit(1, "A$AP P On The Boards")], "P on the Boards") == hit(
        1, "A$AP P On The Boards"
    )


def test_an_alias_counts_as_the_name() -> None:
    artists = [hit(1, "KEL", "Mikel Barkley & KEL KILLUMINATI")]
    assert best_artist(artists, "KEL Killuminati") == hit(
        1, "KEL", "Mikel Barkley & KEL KILLUMINATI"
    )


def test_a_note_in_parentheses_is_not_part_of_the_name() -> None:
    artists = [hit(1, "A$AP Snacks", "J. Scott (USA)")]
    assert best_artist(artists, "A$AP J. Scott") == hit(1, "A$AP Snacks", "J. Scott (USA)")


def test_an_artist_that_does_not_fit_is_not_picked() -> None:
    assert best_artist([hit(1, "Boards of Canada")], "P on the Boards") is None

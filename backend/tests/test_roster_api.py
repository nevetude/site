from httpx import AsyncClient

TEXT = """Diamondsonmydick (vocals), Hi-C (vocals, producer, 2017-21), 48run0 (design, 2018),
Stunny (2020-21), sadparappa (?-2021), Bones"""


async def test_the_roster_is_read_with_roles_and_years(api: AsyncClient) -> None:
    response = await api.post("/api/v1/roster/parse", json={"text": TEXT})

    assert response.status_code == 200
    members = response.json()
    assert [m["name"] for m in members] == [
        "Hi-C",
        "48run0",
        "Stunny",
        "Bones",
        "Diamondsonmydick",
        "sadparappa",
    ]
    hi = members[0]
    assert hi["roles"] == ["artist", "producer"]
    assert (hi["start"], hi["end"], hi["years"], hi["has_left"]) == (
        "2017",
        "2021",
        "2017\u20132021",
        False,
    )
    design = members[1]
    assert design["roles"] == ["design"]
    assert design["years"] == "2018"
    unknown = members[5]
    assert (unknown["start"], unknown["end"], unknown["has_left"], unknown["years"]) == (
        None,
        "2021",
        False,
        "?\u20132021",
    )
    bones = members[3]
    assert (bones["roles"], bones["years"], bones["has_left"]) == ([], "?", False)


async def test_vocals_in_the_text_is_the_artist_role(api: AsyncClient) -> None:
    response = await api.post("/api/v1/roster/parse", json={"text": "X (vocals, guitar)"})

    assert response.status_code == 200
    [member] = response.json()
    assert member["roles"] == ["artist", "guitar"]


async def test_a_word_that_is_not_a_role_is_kept(api: AsyncClient) -> None:
    response = await api.post("/api/v1/roster/parse", json={"text": "X (dj, 2020)"})

    assert response.status_code == 200
    [member] = response.json()
    assert (member["roles"], member["unknown_roles"]) == ([], ["dj"])


async def test_a_parenthesis_that_is_not_years_is_refused(api: AsyncClient) -> None:
    response = await api.post("/api/v1/roster/parse", json={"text": "X (vocals, 20xx)"})

    assert response.status_code == 422
    assert "20xx" in response.json()["detail"]


async def test_roles_and_years_in_two_parentheses_are_both_read(api: AsyncClient) -> None:
    response = await api.post(
        "/api/v1/roster/parse",
        json={
            "text": (
                "A$AP TyY (vocals) (2014-present), ASAP Dom [aka Dominic Lord] (vocals, ?-2011)"
            )
        },
    )

    assert response.status_code == 200
    tyy, dom = response.json()
    assert (tyy["name"], tyy["roles"], tyy["years"]) == (
        "A$AP TyY",
        ["artist"],
        "2014\u2013present",
    )
    assert (dom["name"], dom["aliases"], dom["roles"], dom["years"]) == (
        "ASAP Dom",
        ["Dominic Lord"],
        ["artist"],
        "?\u20132011",
    )

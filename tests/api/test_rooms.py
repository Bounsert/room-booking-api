from tests.utils import slot, slot_body


def test_admin_creates_room_and_normalizes_equipment(client, admin):
    resp = client.post(
        "/api/v1/rooms",
        json={"name": "  Beta ", "capacity": 4, "equipment": ["TV", "tv", " Phone "]},
        headers=admin["headers"],
    )
    assert resp.status_code == 201
    body = resp.json()
    assert body["name"] == "Beta"
    assert body["equipment"] == ["phone", "tv"]


def test_regular_user_cannot_modify_rooms(client, user, room):
    headers = user["headers"]
    assert (
        client.post("/api/v1/rooms", json={"name": "X", "capacity": 2}, headers=headers).status_code
        == 403
    )
    assert (
        client.patch(
            f"/api/v1/rooms/{room['id']}", json={"capacity": 2}, headers=headers
        ).status_code
        == 403
    )
    assert client.delete(f"/api/v1/rooms/{room['id']}", headers=headers).status_code == 403


def test_rooms_require_authentication(client):
    assert client.get("/api/v1/rooms").status_code == 401


def test_duplicate_room_name_is_conflict(client, admin, room):
    resp = client.post(
        "/api/v1/rooms", json={"name": room["name"], "capacity": 3}, headers=admin["headers"]
    )
    assert resp.status_code == 409


def test_invalid_capacity_is_422(client, admin):
    resp = client.post(
        "/api/v1/rooms", json={"name": "Bad", "capacity": 0}, headers=admin["headers"]
    )
    assert resp.status_code == 422


def test_get_update_delete_room(client, admin, user, room):
    got = client.get(f"/api/v1/rooms/{room['id']}", headers=user["headers"])
    assert got.status_code == 200

    upd = client.patch(
        f"/api/v1/rooms/{room['id']}", json={"capacity": 10}, headers=admin["headers"]
    )
    assert upd.status_code == 200
    assert upd.json()["capacity"] == 10
    assert upd.json()["name"] == "Alpha"

    assert client.delete(f"/api/v1/rooms/{room['id']}", headers=admin["headers"]).status_code == 204
    assert client.get(f"/api/v1/rooms/{room['id']}", headers=user["headers"]).status_code == 404


def test_cannot_delete_room_with_bookings(client, admin, user, room):
    client.post("/api/v1/bookings", json=slot_body(room["id"], 10), headers=user["headers"])
    resp = client.delete(f"/api/v1/rooms/{room['id']}", headers=admin["headers"])
    assert resp.status_code == 409


def test_list_pagination_and_filters(client, admin, user):
    for i, (cap, equip) in enumerate(
        [(2, []), (4, ["tv"]), (6, ["tv", "projector"]), (8, []), (10, ["tv"])]
    ):
        client.post(
            "/api/v1/rooms",
            json={"name": f"Room {i}", "capacity": cap, "equipment": equip},
            headers=admin["headers"],
        )
    headers = user["headers"]

    page = client.get("/api/v1/rooms", params={"limit": 2, "offset": 2}, headers=headers).json()
    assert page["total"] == 5 and len(page["items"]) == 2
    assert page["limit"] == 2 and page["offset"] == 2

    big = client.get("/api/v1/rooms", params={"min_capacity": 6}, headers=headers).json()
    assert big["total"] == 3

    tv = client.get(
        "/api/v1/rooms", params={"equipment": ["tv", "projector"]}, headers=headers
    ).json()
    assert [r["name"] for r in tv["items"]] == ["Room 2"]

    found = client.get("/api/v1/rooms", params={"q": "room 4"}, headers=headers).json()
    assert found["total"] == 1

    assert client.get("/api/v1/rooms", params={"limit": 1000}, headers=headers).status_code == 422


def test_available_rooms_excludes_booked_and_small_rooms(client, admin, user, room):
    small = client.post(
        "/api/v1/rooms", json={"name": "Tiny", "capacity": 2}, headers=admin["headers"]
    ).json()
    client.post("/api/v1/bookings", json=slot_body(room["id"], 10, 2), headers=user["headers"])

    start, end = slot(11, 1)
    params = {"start": start.isoformat(), "end": end.isoformat()}
    ids = [
        r["id"]
        for r in client.get(
            "/api/v1/rooms/available", params=params, headers=user["headers"]
        ).json()["items"]
    ]
    assert ids == [small["id"]]

    params["min_capacity"] = 5
    assert (
        client.get("/api/v1/rooms/available", params=params, headers=user["headers"]).json()[
            "total"
        ]
        == 0
    )

    free_start, free_end = slot(12, 1)
    params = {"start": free_start.isoformat(), "end": free_end.isoformat()}
    ids = {
        r["id"]
        for r in client.get(
            "/api/v1/rooms/available", params=params, headers=user["headers"]
        ).json()["items"]
    }
    assert ids == {room["id"], small["id"]}


def test_available_rooms_validates_interval(client, user):
    start, end = slot(10, 1)
    reversed_ = client.get(
        "/api/v1/rooms/available",
        params={"start": end.isoformat(), "end": start.isoformat()},
        headers=user["headers"],
    )
    assert reversed_.status_code == 422
    naive = client.get(
        "/api/v1/rooms/available",
        params={"start": "2030-01-01T10:00:00", "end": "2030-01-01T11:00:00"},
        headers=user["headers"],
    )
    assert naive.status_code == 422

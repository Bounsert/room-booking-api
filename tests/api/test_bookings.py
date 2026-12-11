from datetime import UTC, datetime, timedelta

from tests.utils import slot, slot_body


def _book(client, who, room_id, start_hour, hours=1):
    return client.post(
        "/api/v1/bookings", json=slot_body(room_id, start_hour, hours), headers=who["headers"]
    )


def test_create_booking(client, user, room):
    resp = _book(client, user, room["id"], 10)
    assert resp.status_code == 201
    body = resp.json()
    assert body["status"] == "active"
    assert body["user_id"] == user["id"]
    assert body["room_id"] == room["id"]


def test_overlapping_booking_is_conflict(client, user, other_user, room):
    assert _book(client, user, room["id"], 10, 2).status_code == 201
    for start_hour, hours in [(10, 2), (11, 2), (9, 2), (9, 4), (10, 1)]:
        resp = _book(client, other_user, room["id"], start_hour, hours)
        assert resp.status_code == 409, (start_hour, hours)
        assert resp.json()["error"]["code"] == "conflict"


def test_adjacent_bookings_are_allowed(client, user, other_user, room):
    assert _book(client, user, room["id"], 10, 2).status_code == 201
    assert _book(client, other_user, room["id"], 12, 1).status_code == 201
    assert _book(client, other_user, room["id"], 9, 1).status_code == 201


def test_same_time_in_different_rooms_is_allowed(client, admin, user, other_user, room):
    other_room = client.post(
        "/api/v1/rooms", json={"name": "Beta", "capacity": 4}, headers=admin["headers"]
    ).json()
    assert _book(client, user, room["id"], 10).status_code == 201
    assert _book(client, other_user, other_room["id"], 10).status_code == 201


def test_cancel_frees_the_slot(client, user, other_user, room):
    booking = _book(client, user, room["id"], 10).json()
    cancel = client.post(f"/api/v1/bookings/{booking['id']}/cancel", headers=user["headers"])
    assert cancel.status_code == 200
    assert cancel.json()["status"] == "cancelled"
    assert _book(client, other_user, room["id"], 10).status_code == 201


def test_cancel_twice_is_conflict(client, user, room):
    booking = _book(client, user, room["id"], 10).json()
    url = f"/api/v1/bookings/{booking['id']}/cancel"
    assert client.post(url, headers=user["headers"]).status_code == 200
    assert client.post(url, headers=user["headers"]).status_code == 409


def test_cannot_see_or_cancel_someone_elses_booking(client, user, other_user, room):
    booking = _book(client, user, room["id"], 10).json()
    url = f"/api/v1/bookings/{booking['id']}"
    assert client.get(url, headers=other_user["headers"]).status_code == 404
    assert client.post(f"{url}/cancel", headers=other_user["headers"]).status_code == 404
    assert client.get(url, headers=user["headers"]).status_code == 200


def test_list_is_scoped_to_user_but_admin_sees_all(client, admin, user, other_user, room):
    _book(client, user, room["id"], 10)
    _book(client, other_user, room["id"], 12)

    mine = client.get("/api/v1/bookings", headers=user["headers"]).json()
    assert mine["total"] == 1 and mine["items"][0]["user_id"] == user["id"]

    everything = client.get("/api/v1/bookings", headers=admin["headers"]).json()
    assert everything["total"] == 2


def test_list_filters(client, user, room):
    first = _book(client, user, room["id"], 10).json()
    _book(client, user, room["id"], 14)
    client.post(f"/api/v1/bookings/{first['id']}/cancel", headers=user["headers"])

    cancelled = client.get(
        "/api/v1/bookings", params={"status": "cancelled"}, headers=user["headers"]
    )
    assert cancelled.json()["total"] == 1

    cutoff, _ = slot(12)
    later = client.get(
        "/api/v1/bookings", params={"starts_after": cutoff.isoformat()}, headers=user["headers"]
    )
    assert later.json()["total"] == 1

    page = client.get("/api/v1/bookings", params={"limit": 1}, headers=user["headers"]).json()
    assert page["total"] == 2 and len(page["items"]) == 1


def test_booking_validation_rules(client, user, room):
    start, end = slot(10)
    base = {"room_id": room["id"]}

    reversed_ = {**base, "start_time": end.isoformat(), "end_time": start.isoformat()}
    assert (
        client.post("/api/v1/bookings", json=reversed_, headers=user["headers"]).status_code == 422
    )

    past_start = datetime.now(UTC) - timedelta(hours=2)
    past = {
        **base,
        "start_time": past_start.isoformat(),
        "end_time": (past_start + timedelta(hours=1)).isoformat(),
    }
    assert client.post("/api/v1/bookings", json=past, headers=user["headers"]).status_code == 422

    naive = {**base, "start_time": "2030-01-01T10:00:00", "end_time": "2030-01-01T11:00:00"}
    assert client.post("/api/v1/bookings", json=naive, headers=user["headers"]).status_code == 422

    assert _book(client, user, room["id"], 10, hours=9).status_code == 422


def test_booking_unknown_room_is_404(client, user):
    assert _book(client, user, 9999, 10).status_code == 404


def test_booking_requires_auth(client, room):
    resp = client.post("/api/v1/bookings", json=slot_body(room["id"], 10))
    assert resp.status_code == 401

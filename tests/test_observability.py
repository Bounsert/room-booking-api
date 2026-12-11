import json
import logging

from app.core.logging import JsonFormatter, request_id_var


def test_response_contains_generated_request_id(client):
    resp = client.get("/api/v1/health")
    assert len(resp.headers["X-Request-ID"]) == 32


def test_valid_incoming_request_id_is_reused(client):
    resp = client.get("/api/v1/health", headers={"X-Request-ID": "trace-abc.123"})
    assert resp.headers["X-Request-ID"] == "trace-abc.123"


def test_unsafe_incoming_request_id_is_replaced(client):
    resp = client.get("/api/v1/health", headers={"X-Request-ID": "bad id with spaces"})
    assert resp.headers["X-Request-ID"] != "bad id with spaces"
    assert len(resp.headers["X-Request-ID"]) == 32


def test_error_responses_also_carry_request_id(client):
    resp = client.get("/api/v1/does-not-exist")
    assert resp.status_code == 404
    assert "X-Request-ID" in resp.headers


def test_each_request_is_logged_with_details(client, caplog):
    with caplog.at_level(logging.INFO, logger="app.request"):
        client.get("/api/v1/health")
    record = next(r for r in caplog.records if r.name == "app.request")
    assert record.status_code == 200
    assert record.path == "/api/v1/health"
    assert record.method == "GET"
    assert record.duration_ms >= 0


def test_json_formatter_outputs_request_id_and_extra_fields():
    request_id_var.set("req-42")
    record = logging.LogRecord("demo", logging.INFO, __file__, 1, "hello %s", ("world",), None)
    record.booking_id = 7
    payload = json.loads(JsonFormatter().format(record))
    assert payload["message"] == "hello world"
    assert payload["request_id"] == "req-42"
    assert payload["booking_id"] == 7
    assert payload["level"] == "INFO"

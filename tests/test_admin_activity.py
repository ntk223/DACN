"""Monitor actual ledger outcomes without leaking payloads or changing operation state."""
from __future__ import annotations

import json

import pytest
from fastapi.testclient import TestClient

from sandbox_kit_clone.config import Settings
from sandbox_kit_clone.gateway.app import create_app
from sandbox_kit_clone.providers.fake import FakeProvider


@pytest.fixture
def client(tmp_path):
    app = create_app(Settings(data_dir=str(tmp_path / "data")), FakeProvider(base_dir=tmp_path / "fake"))
    with TestClient(app) as test_client:
        yield test_client


def test_activity_names_and_readonly_snapshot(client):
    workspace = client.post("/admin/api/workspaces", json={"name": "Demo Python"}).json()
    snapshot = client.get("/admin/api/activity").json()
    assert snapshot["workspace_names"][workspace["workspace_id"]] == "Demo Python"
    event = snapshot["events"][0]
    assert event["kind"] == "workspace_create" and event["status"] == "success"
    assert event["session_id"] == workspace["session_id"]
    assert next(w for w in client.get("/admin/api/overview").json()["workspaces"] if w["id"] == workspace["workspace_id"])["name"] == "Demo Python"
    assert next(s for s in client.get("/admin/api/sandboxes").json()["sessions"] if s["session_id"] == workspace["session_id"])["workspace_name"] == "Demo Python"
    assert client.get("/admin/api/activity").json()["total"] == snapshot["total"]
    assert "/admin/api/activity" not in client.get("/openapi.json").json()["paths"]


@pytest.mark.parametrize("digest,status,expected", [
    ({"exit_code": 0, "timed_out": False}, "success", "success"),
    ({"exit_code": 7, "timed_out": False}, "success", "failed"),
    ({"exit_code": -15, "timed_out": True}, "success", "failed"),
    ({"error_detail": "exec failed"}, "success", "failed"),
    ({"error": {"code": "command_blocked", "message": "Blocked"}}, "failed", "failed"),
    ({}, "running", "running"),
])
def test_activity_does_not_confuse_successful_rpc_with_successful_command(client, digest, status, expected):
    manager = client.app.state.manager
    workspace = client.post("/admin/api/workspaces", json={"name": "Isolation"}).json()
    manager.store.record_operation("test-op", "test-request", workspace["workspace_id"], "container", "command_run",
                                   status=status, session_id=workspace["session_id"])
    # Values are deliberately injected in the private test store, not into a real sandbox.
    if status != "running":
        digest.update(stdout="private-output", stderr="private-error", env={"TOKEN": "private-token"})
        manager.store.finish_operation("test-op", status, json.dumps(digest))
    response = client.get("/admin/api/activity")
    event = next(e for e in response.json()["events"] if e["id"] == "test-op")
    assert event["status"] == expected and event["recorded_status"] == status
    assert all(value not in response.text for value in ["private-output", "private-error", "private-token"])
    with manager.store._lock:
        stored = manager.store._conn.execute("SELECT status FROM operations WHERE request_id = ?", ("test-request",)).fetchone()
    assert stored["status"] == status


def test_activity_limit_and_malformed_result_remain_observable(client):
    manager = client.app.state.manager
    for index in range(3):
        manager.store.record_operation(str(index), str(index), "workspace", None, "command_run")
        manager.store.finish_operation(str(index), "failed", "invalid-json")
    snapshot = client.get("/admin/api/activity?limit=2").json()
    assert len(snapshot["events"]) == 2 and snapshot["total"] == 3
    assert snapshot["counts"]["failed"] == 2
    assert client.get("/admin/api/activity?limit=0").status_code == 422
    assert client.get("/admin/api/activity?limit=501").status_code == 422

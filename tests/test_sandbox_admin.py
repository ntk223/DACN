"""Quản lý sandbox (W2): nạp file VFS vào sandbox, REST /admin/api/sandboxes*, chọn provider.
Bổ sung W3: REST pull (nhận thay đổi sandbox về kho) và param ``force`` cho stop."""

from __future__ import annotations

import os
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from sandbox_kit_clone.config import Settings, get_settings
from sandbox_kit_clone.gateway.app import create_app
from sandbox_kit_clone.providers.factory import get_provider
from sandbox_kit_clone.providers.fake import FakeProvider


@pytest.fixture()
def app(tmp_path: Path):
    settings = Settings(data_dir=str(tmp_path / "data"))
    return create_app(settings=settings, provider=FakeProvider(base_dir=tmp_path / "fake"))


@pytest.fixture()
def client(app) -> TestClient:
    return TestClient(app)


@pytest.fixture()
def session(client: TestClient) -> dict:
    ws = client.post("/admin/api/workspaces", json={"name": "sb"}).json()
    put = f"/admin/api/workspaces/{ws['workspace_id']}/file"
    assert client.put(put, json={"path": "src/app.py", "content": "print('hi')\n"}).status_code == 200
    assert client.put(put, json={"path": "README.md", "content": "# sb\n"}).status_code == 200
    return ws


def _start(client: TestClient, session_id: str, **body) -> dict:
    res = client.post(f"/admin/api/sessions/{session_id}/start", json={"ttl_seconds": 600, **body})
    assert res.status_code == 200, res.text
    return res.json()


def test_page_served(client: TestClient) -> None:
    # Trang sandbox cũ đã gộp vào /admin (SPA) — route cũ chuyển hướng.
    res = client.get("/admin/sandboxes", follow_redirects=False)
    assert res.status_code == 302 and res.headers["location"] == "/admin/"


def test_start_materializes_vfs_files(app, client: TestClient, session: dict) -> None:
    started = _start(client, session["session_id"])
    assert started["materialized_files"] == 2 and started["synced_revision"] == 2
    sandbox_id = started["sandbox_id"]

    detail = client.get(f"/admin/api/sandboxes/{sandbox_id}").json()
    assert [f["path"] for f in detail["workspace"]["files"]] == ["README.md", "src/app.py"]
    f = client.get(f"/admin/api/sandboxes/{sandbox_id}/file", params={"path": "src/app.py"}).json()
    assert f["content"] == "print('hi')\n" and f["encoding"] == "utf-8"

    manager = app.state.manager
    sync = manager.store.get_sync_state(sandbox_id)
    assert sync["status"] == "synced" and sync["last_synced_revision"] == 2
    _ws, vfs = manager.resolve_session(session["session_id"])
    info = vfs.get_file_info("src/app.py")
    vfs.close()
    assert info["synced_sha256"] == info["sha256"]
    # Thư mục tạm dùng để nạp đã được dọn.
    assert not any((Path(manager.settings.data_dir) / "materialize").glob("*"))


def test_lifecycle_actions_and_overview(client: TestClient, session: dict) -> None:
    sid = session["session_id"]
    sandbox_id = _start(client, sid)["sandbox_id"]
    over = client.get("/admin/api/sandboxes").json()
    row = next(s for s in over["sessions"] if s["session_id"] == sid)
    assert over["provider"] == "fake" and row["state"] == "RUNNING"
    assert row["provider_state"] == "running" and row["drift"] is False and row["workspace_name"] == "sb"

    assert client.post(f"/admin/api/sessions/{sid}/pause").json()["state"] == "PAUSED"
    assert client.post(f"/admin/api/sessions/{sid}/pause").status_code == 400  # sai trạng thái
    assert client.post(f"/admin/api/sessions/{sid}/resume").json()["state"] == "RUNNING"
    assert client.post(f"/admin/api/sessions/{sid}/renew", json={"ttl_seconds": 60}).json()["expires_at"]
    assert client.post(f"/admin/api/sessions/{sid}/explode").status_code == 404
    assert client.post(f"/admin/api/sessions/{sid}/stop").json()["state"] == "STANDBY"
    assert client.get(f"/admin/api/sandboxes/{sandbox_id}").status_code == 404
    # Bật lại được sau khi dừng — file vẫn còn trong kho.
    assert _start(client, sid)["materialized_files"] == 2


def test_drift_and_orphan_cleanup(app, client: TestClient, session: dict) -> None:
    provider: FakeProvider = app.state.provider
    sid = session["session_id"]
    sandbox_id = _start(client, sid)["sandbox_id"]

    # Không xóa được sandbox đang thuộc phiên → phải dùng stop.
    assert client.delete(f"/admin/api/sandboxes/{sandbox_id}").status_code == 409

    # Sandbox bị dừng ngoài hệ thống → sổ ghi RUNNING nhưng thực tế paused → lệch.
    provider.pause_sandbox(sandbox_id)
    row = next(s for s in client.get("/admin/api/sandboxes").json()["sessions"] if s["session_id"] == sid)
    assert row["drift"] is True

    orphan = provider.create_sandbox("ghost-session", "img", 60)
    over = client.get("/admin/api/sandboxes").json()
    assert [o["sandbox_id"] for o in over["orphans"]] == [orphan]
    assert client.delete(f"/admin/api/sandboxes/{orphan}").status_code == 200
    assert client.get("/admin/api/sandboxes").json()["orphans"] == []


def test_start_with_unknown_session(client: TestClient) -> None:
    res = client.post("/admin/api/sessions/nope/start", json={})
    assert res.status_code == 400 and res.json()["error"]["code"] == "session_not_found"


@pytest.mark.parametrize("invalid", [
    {"provider": "k8s"}, {"policy_mode": "disabled"}, {"policy_layer2_mode": "disabled"},
    {"maintenance_interval_seconds": 0}, {"orphan_interval_seconds": -1},
    {"operation_stale_seconds": 0}, {"orphan_min_age_seconds": -1},
    {"pull_delete_max_files": -1}, {"pull_delete_max_percent": -1}, {"pull_delete_max_percent": 101},
])
def test_provider_setting_validation(tmp_path: Path, invalid) -> None:
    with pytest.raises(ValueError):
        Settings(**invalid)
    assert get_provider(Settings(data_dir=str(tmp_path))).name == "fake"


def test_environment_configuration_defaults_overrides_and_cache(monkeypatch, tmp_path):
    """Startup tolerates empty/malformed scalar env values; invalid modes remain rejected."""
    get_settings.cache_clear()
    try:
        for name in list(os.environ):
            if name.startswith("SANDBOX_KIT_"):
                monkeypatch.delenv(name)
        assert get_settings() == Settings()
        monkeypatch.setenv("SANDBOX_KIT_DATA_DIR", f"  {tmp_path}  ")
        monkeypatch.setenv("SANDBOX_KIT_HOST", "   ")
        monkeypatch.setenv("SANDBOX_KIT_PORT", "not-a-number")
        monkeypatch.setenv("SANDBOX_KIT_AGENT_READY_TIMEOUT", " ")
        monkeypatch.setenv("SANDBOX_KIT_COMMAND_TIMEOUT_MAX", " 45 ")
        monkeypatch.setenv("SANDBOX_KIT_SANDBOX_NETWORK", "off")
        monkeypatch.setenv("SANDBOX_KIT_FAKE_EXEC_HOST", " YES ")
        monkeypatch.setenv("SANDBOX_KIT_RECOVERY_ENABLED", " ")
        monkeypatch.setenv("SANDBOX_KIT_API_KEY", " test-only-key ")
        get_settings.cache_clear()
        configured = get_settings()
        assert configured.data_dir == str(tmp_path) and configured.host == "127.0.0.1"
        assert configured.port == 8000 and configured.agent_ready_timeout == 90
        assert configured.command_timeout_max == 45
        assert not configured.sandbox_network and configured.fake_exec_host and configured.recovery_enabled
        assert configured.api_key == "test-only-key"
        monkeypatch.setenv("SANDBOX_KIT_PORT", "9001")
        assert get_settings() is configured
        get_settings.cache_clear()
        assert get_settings().port == 9001
    finally:
        get_settings.cache_clear()


PULL_SUMMARY = {
    "pulled": 2,
    "applied": [{"path": "out.txt", "kind": "file"}, {"path": "tmp.log", "kind": "delete"}],
    "conflicts": [],
    "failures": [],
    "bytes": 128,
    "duration_ms": 5,
    "policy": "sandbox_wins",
}


def test_pull_endpoint(app, client: TestClient, session: dict, monkeypatch: pytest.MonkeyPatch) -> None:
    """POST /sessions/{id}/pull → gọi đúng Manager.sync_pull và trả nguyên summary."""
    sid = session["session_id"]
    _start(client, sid)
    manager = app.state.manager
    seen: dict = {}

    def fake_sync_pull(session_id: str, **_kwargs):
        seen["session_id"] = session_id
        return dict(PULL_SUMMARY)

    monkeypatch.setattr(manager, "sync_pull", fake_sync_pull)

    res = client.post(f"/admin/api/sessions/{sid}/pull")
    assert res.status_code == 200, res.text
    assert res.json() == PULL_SUMMARY
    assert seen["session_id"] == sid

    # Endpoint pull phải được khớp trước routeLifecycle bắt-all (/{action}).
    assert client.post(f"/admin/api/sessions/{sid}/explode").status_code == 404


def test_stop_endpoint_force_param(app, client: TestClient, session: dict, monkeypatch: pytest.MonkeyPatch) -> None:
    """Stop nhận query ?force=true và truyền đúng xuống Manager.sandbox_stop."""
    sid = session["session_id"]
    _start(client, sid)
    manager = app.state.manager
    calls: list[tuple[str, bool]] = []

    def fake_stop(session_id: str, force: bool = False):
        calls.append((session_id, force))
        return {"state": "STANDBY"}

    monkeypatch.setattr(manager, "sandbox_stop", fake_stop)

    # Stop thường → force=False.
    assert client.post(f"/admin/api/sessions/{sid}/stop").json() == {"state": "STANDBY"}
    assert calls[-1] == (sid, False)

    # ?force=true → truyền force=True xuống manager (bỏ qua gate chống mất dữ liệu).
    assert client.post(f"/admin/api/sessions/{sid}/stop?force=true").json() == {"state": "STANDBY"}
    assert calls[-1] == (sid, True)
    assert [force for _, force in calls if force] == [True]

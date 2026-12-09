"""W4: lifespan thật, runner có shutdown, xác nhận xóa qua REST và MCP."""

from __future__ import annotations

import asyncio
from pathlib import Path

import anyio
import pytest
from fastapi.testclient import TestClient

from sandbox_kit_clone.config import Settings
from sandbox_kit_clone.gateway.app import create_app
from sandbox_kit_clone.gateway.maintenance import maintenance_loop
from sandbox_kit_clone.providers.fake import FakeProvider


def test_lifespan_recovers_before_serving_and_stops_worker(tmp_path, monkeypatch):
    settings = Settings(data_dir=str(tmp_path / "data"))
    provider = FakeProvider(tmp_path / "fake")
    app = create_app(settings, provider)
    manager = app.state.manager
    sid = manager.create_workspace()["session_id"]
    bid = manager.sandbox_start(sid)["sandbox_id"]
    provider.pause_sandbox(bid)  # DB RUNNING; boot phải nhận trạng thái thực
    calls = []
    original = manager.maintenance
    def maintenance(**kwargs):
        calls.append(kwargs)
        return original(**kwargs)
    monkeypatch.setattr(manager, "maintenance", maintenance)
    with TestClient(app) as client:
        assert app.state.recovery["adopted"][0]["state"] == "PAUSED"
        assert client.get("/health").status_code == 200
    assert calls and calls[0]["sweep_orphans"]
    assert provider.get_sandbox_state(bid) == "paused"  # shutdown giữ sandbox cho lần boot tới
    provider.terminate_sandbox(bid)
    manager.store.close()


@pytest.mark.asyncio
async def test_runner_retries_failure_and_stop_wakes_sleep(tmp_path):
    app = create_app(Settings(data_dir=str(tmp_path)), FakeProvider(tmp_path / "fake"))
    manager = app.state.manager
    stop = anyio.Event()
    called = []
    def maintenance(**kwargs):
        called.append(kwargs)
        raise RuntimeError("temporary outage")
    manager.maintenance = maintenance
    task = asyncio.create_task(maintenance_loop(manager, stop))
    # Đợi worker đầu tiên, không phụ thuộc sleep 30s của cấu hình mặc định.
    for _ in range(100):
        if called:
            break
        await asyncio.sleep(0.01)
    stop.set()
    await asyncio.wait_for(task, timeout=2)
    assert called
    manager.store.close()


def test_mass_delete_rest_and_mcp_confirmation_share_snapshot(tmp_path, monkeypatch):
    app = create_app(Settings(data_dir=str(tmp_path / "data")), FakeProvider(tmp_path / "fake"))
    m = app.state.manager
    sid = m.create_workspace()["session_id"]
    _, vfs = m.resolve_session(sid)
    vfs.write_file("keep.txt", "keep")
    vfs.write_file("gone.txt", "gone")
    vfs.close()
    bid = m.sandbox_start(sid)["sandbox_id"]
    root = Path(m.provider.describe_sandbox(bid)["volume"])
    (root / "gone.txt").unlink()
    monkeypatch.setattr(m.provider, "has_exec_agent", lambda bid: True)
    class Client:
        def wait_ready(self, timeout):
            pass

        def list_files(self, **kwargs):
            import hashlib
            return [{"path": "keep.txt", "sha256": hashlib.sha256(b"keep").hexdigest(), "size": 4}]
    monkeypatch.setattr(m.exec_clients, "get", lambda *args: Client())
    client = TestClient(app)
    response = client.post(f"/admin/api/sessions/{sid}/pull")
    assert response.status_code == 409
    error = response.json()["error"]
    assert error["code"] == "mass_delete_blocked" and error["details"]["paths"] == ["gone.txt"]
    blocked = app.state.tool_fns["sync_pull"](sid)
    assert blocked["error"]["details"] == error["details"]
    confirmed = client.post(f"/admin/api/sessions/{sid}/pull", params={
        "confirm_deletions": error["details"]["confirmation_token"],
    })
    assert confirmed.status_code == 200
    assert confirmed.json()["applied"] == [{"path": "gone.txt", "kind": "delete"}]
    assert confirmed.json()["warnings"]
    m.provider.terminate_sandbox(bid)
    m.store.close()

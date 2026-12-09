"""W4: lỗi giữa các bước bền vững, dọn dẹp an toàn, quota và ghi vết chính sách."""

from __future__ import annotations

import hashlib
import json
import os
import sqlite3
import threading
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from sandbox_kit_clone.config import Settings
from sandbox_kit_clone.errors import AppError, ErrorCode
from sandbox_kit_clone.manager.exec_client import PulledFile
from sandbox_kit_clone.manager.manager import Manager
from sandbox_kit_clone.providers.fake import FakeProvider
from sandbox_kit_clone.system.store import SystemStore
from sandbox_kit_clone.vfs.core import VFS


@pytest.fixture()
def manager(tmp_path):
    m = Manager(Settings(data_dir=str(tmp_path / "data")), FakeProvider(tmp_path / "fake"))
    yield m
    m.exec_clients.close()
    for bid in m.provider.list_sandboxes():
        m.provider.terminate_sandbox(bid)
    m.store.close()


def start(m, files=4, ttl=60):
    sid = m.create_workspace()["session_id"]
    _, vfs = m.resolve_session(sid)
    try:
        for i in range(files):
            vfs.write_file(f"{i}.txt", str(i))
    finally:
        vfs.close()
    bid = m.sandbox_start(sid, ttl_seconds=ttl)["sandbox_id"]
    return sid, bid, Path(m.provider.describe_sandbox(bid)["volume"])


class FilesystemClient:
    def __init__(self, root):
        self.root = root

    def wait_ready(self, timeout):
        pass

    def list_files(self, **kwargs):
        return [{"path": p.relative_to(self.root).as_posix(), "size": p.stat().st_size,
                 "sha256": hashlib.sha256(p.read_bytes()).hexdigest()}
                for p in sorted(self.root.rglob("*")) if p.is_file()]

    def pull(self, paths):
        for path in paths:
            data = (self.root / path).read_bytes()
            yield PulledFile(path, len(data), hashlib.sha256(data).hexdigest(), _chunks=[data])


def attach(m, root, monkeypatch):
    monkeypatch.setattr(m.provider, "has_exec_agent", lambda bid: True)
    client = FilesystemClient(root)
    monkeypatch.setattr(m.exec_clients, "get", lambda *args: client)
    return client


def read_vfs(m, sid, path):
    _, vfs = m.resolve_session(sid)
    try:
        return vfs.read_file(path)
    finally:
        vfs.close()


def test_restart_adopts_preserves_baseline_revision_and_renewal(manager):
    sid, bid, root = start(manager)
    manager.sandbox_renew(sid, 1000)
    expiry = manager.store.get_session(sid)["expires_at"]
    watermark = manager.store.get_sync_state(bid)["last_synced_revision"]
    (root / "agent.txt").write_text("survives")
    reboot = Manager(manager.settings, manager.provider)
    try:
        result = reboot.recover()
        assert result["adopted"][0]["sandbox_id"] == bid
        assert reboot.store.get_session(sid)["expires_at"] == expiry
        state = reboot.store.get_sync_state(bid)
        assert state["last_synced_revision"] == watermark and state["status"] == "stale"
        assert (root / "agent.txt").read_text() == "survives"
        assert read_vfs(reboot, sid, "0.txt") == b"0"
        reboot.recover()  # chạy lại không reset kho/volume
        assert reboot.store.get_sync_state(bid)["last_synced_revision"] == watermark
    finally:
        reboot.store.close()


@pytest.mark.parametrize("window", ["before_id", "after_id", "before_watermark"])
def test_crash_during_start_recovers_container_by_session_label(manager, monkeypatch, window):
    class PowerLoss(BaseException):
        pass

    sid = manager.create_workspace()["session_id"]
    if window == "before_id":
        monkeypatch.setattr(manager.store, "set_session_sandbox", lambda *a: (_ for _ in ()).throw(PowerLoss()))
    elif window == "after_id":
        # Chỉ gây lỗi sau khi container đã được tạo.
        original = manager.provider.create_sandbox
        def create(*args, **kwargs):
            bid = original(*args, **kwargs)
            monkeypatch.setattr(manager, "resolve_session", lambda *a: (_ for _ in ()).throw(PowerLoss()))
            return bid
        monkeypatch.setattr(manager.provider, "create_sandbox", create)
    else:
        monkeypatch.setattr(manager.store, "upsert_sync_state", lambda *a, **kw: (_ for _ in ()).throw(PowerLoss()))
    with pytest.raises(PowerLoss):
        manager.sandbox_start(sid)
    assert len(manager.provider.list_sandboxes()) == 1
    reboot = Manager(manager.settings, manager.provider)
    try:
        report = reboot.recover()
        assert len(report["adopted"]) == 1 and report["interrupted"] == 1
        assert reboot.store.get_session(sid)["state"] == "RUNNING"
        assert reboot.store.list_stale_running(0) == []
    finally:
        reboot.store.close()


def test_missing_container_resets_session_and_removes_abandoned_volume(manager):
    sid, bid, root = start(manager)
    # Ép trạng thái container mất nhưng volume còn (daemon chết sau remove).
    manager.provider._sandboxes.pop(bid)
    assert root.exists()
    assert manager.recover()["reset"][0]["session_id"] == sid
    assert manager.store.get_session(sid)["sandbox_id"] is None
    assert not root.exists()
    assert manager.recover()["reset"] == []


def test_provider_outage_is_not_treated_as_missing_sandbox(manager, monkeypatch):
    sid, bid, root = start(manager)
    def fail():
        raise RuntimeError("daemon down")
    monkeypatch.setattr(manager.provider, "list_sandboxes", fail)
    with pytest.raises(RuntimeError, match="daemon down"):
        manager.recover()
    assert manager.store.get_session(sid)["sandbox_id"] == bid and root.exists()


def test_ambiguous_or_unreadable_inventory_preserves_resources(manager, monkeypatch):
    sid, bid, root = start(manager)
    duplicate = manager.provider.create_sandbox(sid, "fake", 60)
    assert manager.recover()["errors"]
    assert manager.store.get_session(sid)["sandbox_id"] == bid and root.exists()
    manager.provider._sandboxes.pop(duplicate)
    monkeypatch.setattr(manager.provider, "describe_sandbox", lambda bid: (_ for _ in ()).throw(RuntimeError()))
    assert manager.recover()["errors"]
    assert root.exists()


def test_ttl_pulls_before_cleanup_and_repeated_cycle_is_safe(manager, monkeypatch):
    sid, bid, root = start(manager)
    (root / "agent.txt").write_text("received")
    attach(manager, root, monkeypatch)
    now = datetime.now(UTC) + timedelta(hours=1)
    assert manager.maintenance(now=now)["expired"] == [sid]
    assert read_vfs(manager, sid, "agent.txt") == b"received"
    assert bid not in manager.provider.list_sandboxes() and not root.exists()
    assert manager.store.get_session(sid)["expires_at"] is None
    assert manager.maintenance(now=now)["expired"] == []


@pytest.mark.parametrize("expiry", [None, "", "bad", "2020-01-01T00:00:00"])
def test_invalid_or_missing_expiry_never_triggers_cleanup(manager, expiry):
    sid, bid, root = start(manager)
    manager.store.set_session_expiry(sid, expiry)
    assert not manager.maintenance(now=datetime.now(UTC) + timedelta(days=1))["expired"]
    assert bid in manager.provider.list_sandboxes() and root.exists()


def test_paused_sandbox_survives_ttl_and_recovery(manager):
    sid, bid, root = start(manager)
    manager.sandbox_pause(sid)
    manager.recover()
    assert manager.store.get_session(sid)["state"] == "PAUSED"
    assert not manager.maintenance(now=datetime.now(UTC) + timedelta(days=1))["expired"]
    assert root.exists() and manager.provider.get_sandbox_state(bid) == "paused"


def test_paused_provider_with_running_db_is_protected_from_ttl(manager):
    sid, bid, root = start(manager)
    manager.provider.pause_sandbox(bid)
    assert not manager.maintenance(now=datetime.now(UTC) + timedelta(days=1))["expired"]
    assert manager.store.get_session(sid)["state"] == "RUNNING" and root.exists()


def test_ttl_with_pull_failure_keeps_sandbox_and_volume(manager, monkeypatch):
    _sid, bid, root = start(manager)
    client = attach(manager, root, monkeypatch)
    def fail(**kwargs):
        raise AppError(ErrorCode.agent_unavailable, "offline")
    monkeypatch.setattr(client, "list_files", fail)
    result = manager.maintenance(now=datetime.now(UTC) + timedelta(days=1))
    assert result["errors"] and not result["expired"]
    assert bid in manager.provider.list_sandboxes() and root.exists()


def test_command_lock_defers_ttl_cleanup(manager):
    sid, _bid, root = start(manager)
    entered, release = threading.Event(), threading.Event()
    def worker():
        with manager._session_lock(sid):
            entered.set()
            assert release.wait(5)
    thread = threading.Thread(target=worker)
    thread.start()
    try:
        assert entered.wait(5)
        assert not manager.maintenance(now=datetime.now(UTC) + timedelta(days=1))["expired"]
        assert root.exists()
    finally:
        release.set()
        thread.join(5)


def test_orphan_age_starting_paused_and_switches(manager):
    now = datetime.now(UTC)
    young = manager.provider.create_sandbox("young", "fake", 60)
    old = manager.provider.create_sandbox("old", "fake", 60)
    paused = manager.provider.create_sandbox("paused", "fake", 60)
    manager.provider.pause_sandbox(paused)
    sid = manager.create_workspace()["session_id"]
    manager.store.update_session_state(sid, "STARTING")
    starting = manager.provider.create_sandbox(sid, "fake", 60)
    for bid in (old, paused, starting):
        manager.provider._sandboxes[bid].created_at = (now - timedelta(hours=1)).isoformat()
    manager.settings = replace(manager.settings, orphan_cleanup_enabled=False)
    assert not manager.maintenance(now=now)["orphans"]
    manager.settings = replace(manager.settings, orphan_cleanup_enabled=True)
    assert manager.maintenance(now=now)["orphans"] == [old]
    assert set(manager.provider.list_sandboxes()) == {young, paused, starting}


def test_orphan_volume_cleanup_is_separate_from_active_volume(manager):
    _sid, bid, root = start(manager)
    dangling = manager.provider._volume_dir("dangling")
    dangling.mkdir(parents=True)
    old = (datetime.now(UTC) - timedelta(hours=1)).timestamp()
    os.utime(dangling, (old, old))
    result = manager.maintenance()
    assert result["volumes"] == ["dangling"] and not dangling.exists()
    assert root.exists() and bid in manager.provider.list_sandboxes()


def test_paused_stop_resumes_pulls_and_stops(manager, monkeypatch):
    sid, _bid, root = start(manager)
    (root / "agent.txt").write_text("save before stop")
    attach(manager, root, monkeypatch)
    manager.sandbox_pause(sid)
    manager.sandbox_stop(sid)
    assert read_vfs(manager, sid, "agent.txt") == b"save before stop"
    assert not root.exists()


def test_paused_stop_failure_repauses_and_preserves_volume(manager, monkeypatch):
    sid, bid, root = start(manager)
    client = attach(manager, root, monkeypatch)
    (root / "0.txt").unlink()
    (root / "1.txt").unlink()
    manager.sandbox_pause(sid)
    with pytest.raises(AppError):
        manager.sandbox_stop(sid)
    assert root.exists() and manager.provider.get_sandbox_state(bid) == "paused"
    assert manager.store.get_session(sid)["state"] == "PAUSED"
    assert client is not None


def test_renew_unlimited_sandbox_keeps_unlimited_expiry(manager):
    sid, bid, _ = start(manager, ttl=0)
    assert manager.sandbox_renew(sid, 600)["expires_at"] is None
    assert manager.provider.get_expiry(bid) is None


def test_mass_delete_blocks_all_changes_confirmation_is_snapshot_bound(manager, monkeypatch, caplog):
    sid, _bid, root = start(manager)
    (root / "0.txt").unlink()
    (root / "1.txt").unlink()
    (root / "new.txt").write_text("new")
    attach(manager, root, monkeypatch)
    with pytest.raises(AppError) as blocked:
        manager.sync_pull(sid)
    assert blocked.value.code is ErrorCode.mass_delete_blocked
    assert read_vfs(manager, sid, "0.txt") == b"0"
    with pytest.raises(AppError):
        read_vfs(manager, sid, "new.txt")
    token = blocked.value.details["confirmation_token"]
    (root / "new.txt").write_text("changed after review")
    with pytest.raises(AppError) as changed:
        manager.sync_pull(sid, confirm_deletions=token)
    assert changed.value.details["confirmation_token"] != token
    result = manager.sync_pull(sid, confirm_deletions=changed.value.details["confirmation_token"])
    assert result["warnings"] and len([a for a in result["applied"] if a["kind"] == "delete"]) == 2
    assert read_vfs(manager, sid, "new.txt") == b"changed after review"
    assert "mass delete" in caplog.text
    with sqlite3.connect(Path(manager.settings.data_dir) / "system.sqlite") as db:
        statuses = [r[0] for r in db.execute("SELECT status FROM operations WHERE type = 'sync_pull'")]
        assert statuses == ["failed", "failed", "success"]


@pytest.mark.parametrize("total,deleted,blocked", [(10, 3, False), (10, 4, True), (100, 20, False), (100, 21, True)])
def test_mass_delete_strict_thresholds(manager, monkeypatch, total, deleted, blocked):
    sid, _, root = start(manager, files=total)
    attach(manager, root, monkeypatch)
    for i in range(deleted):
        (root / f"{i}.txt").unlink()
    if blocked:
        with pytest.raises(AppError) as err:
            manager.sync_pull(sid)
        assert err.value.code is ErrorCode.mass_delete_blocked
    else:
        assert len(manager.sync_pull(sid)["applied"]) == deleted


def test_enforce_policy_records_error_response_journal_and_log(manager, monkeypatch, caplog):
    sid, bid, root = start(manager)
    attach(manager, root, monkeypatch)
    manager.settings = replace(manager.settings, policy_mode="enforce", policy_layer2_mode="enforce")
    with pytest.raises(AppError) as blocked:
        manager.command_run(sid, "rm -rf /")
    assert blocked.value.code is ErrorCode.command_blocked and blocked.value.details["policy"]["warnings"]
    assert "BLOCK" in caplog.text
    with sqlite3.connect(Path(manager.settings.data_dir) / "system.sqlite") as db:
        row = db.execute("SELECT status, result_digest, session_id FROM operations WHERE type='command_run'").fetchone()
    assert row[0] == "failed" and row[2] == sid
    assert json.loads(row[1])["error"]["details"]["policy"]["blocked"]
    assert root.exists() and bid in manager.provider.list_sandboxes()


def test_large_blob_quota_failure_keeps_existing_content_and_revision(manager):
    sid, _, _ = start(manager, files=1)
    manager.settings = replace(manager.settings, workspace_quota_bytes=36 * 1024 * 1024)
    _, vfs = manager.resolve_session(sid)
    try:
        data = b"x" * (33 * 1024 * 1024)  # thật sự đi qua ngưỡng sidecar 32 MiB
        written = vfs.write_file("large.bin", data)
        assert written["storage_class"] == "blob"
        revision = vfs.revision
        with pytest.raises(AppError) as quota:
            vfs.write_file("other.bin", b"y" * (4 * 1024 * 1024))
        assert quota.value.code is ErrorCode.quota_exceeded
        assert vfs.revision == revision and vfs.get_file_info("other.bin") is None
        assert hashlib.sha256(vfs.read_file("large.bin")).digest() == hashlib.sha256(data).digest()
    finally:
        vfs.close()


def test_schema_migrates_existing_operation_rows_without_loss(tmp_path):
    db_path = tmp_path / "old.sqlite"
    with sqlite3.connect(db_path) as db:
        db.execute("CREATE TABLE operations (op_id TEXT PRIMARY KEY, request_id TEXT UNIQUE, workspace_id TEXT, "
                   "sandbox_id TEXT, type TEXT, status TEXT, result_digest TEXT, created_at TEXT)")
        db.execute("INSERT INTO operations VALUES ('old', 'req', 'ws', NULL, 'sync', 'success', NULL, '2020')")
    for _ in range(2):
        store = SystemStore(db_path)
        assert store.record_operation("new", "req", "ws", None, "sync")["op_id"] == "old"
        store.close()


def test_restart_after_pull_write_before_baseline_does_not_duplicate_revision(manager, monkeypatch):
    class PowerLoss(BaseException):
        pass

    sid, _bid, root = start(manager)
    (root / "0.txt").write_text("new")
    attach(manager, root, monkeypatch)
    original = VFS.set_synced_sha
    def interrupt(vfs, path, sha):
        raise PowerLoss()
    monkeypatch.setattr(VFS, "set_synced_sha", interrupt)
    with pytest.raises(PowerLoss):
        manager.sync_pull(sid)
    assert read_vfs(manager, sid, "0.txt") == b"new"
    _, vfs = manager.resolve_session(sid)
    revision = vfs.revision
    vfs.close()
    monkeypatch.setattr(VFS, "set_synced_sha", original)
    manager.recover()
    result = manager.sync_pull(sid)
    assert result["applied"] == [{"path": "0.txt", "kind": "mark"}]
    _, vfs = manager.resolve_session(sid)
    try:
        assert vfs.revision == revision
        assert vfs.push_candidates(0) == ([], [])
    finally:
        vfs.close()


def test_cleanup_during_container_creation_protects_unrecorded_id(manager, monkeypatch):
    sid = manager.create_workspace()["session_id"]
    entered, release = threading.Event(), threading.Event()
    created, failures = [], []
    original = manager.provider.create_sandbox
    def create(*args, **kwargs):
        bid = original(*args, **kwargs)
        manager.provider._sandboxes[bid].created_at = (datetime.now(UTC) - timedelta(hours=1)).isoformat()
        created.append(bid)
        entered.set()
        assert release.wait(5)
        return bid
    monkeypatch.setattr(manager.provider, "create_sandbox", create)
    def worker():
        try:
            manager.sandbox_start(sid)
        except Exception as exc:  # noqa: BLE001 — chuyển lỗi worker về thread kiểm thử
            failures.append(exc)
    thread = threading.Thread(target=worker)
    thread.start()
    try:
        assert entered.wait(5)
        row = manager.store.get_session(sid)
        assert row["state"] == "STARTING" and row["sandbox_id"] is None
        assert manager.maintenance()["orphans"] == []
        assert created[0] in manager.provider.list_sandboxes()
    finally:
        release.set()
        thread.join(5)
    assert failures == [] and manager.store.get_session(sid)["state"] == "RUNNING"

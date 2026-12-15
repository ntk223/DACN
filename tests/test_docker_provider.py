"""Provider Docker trên daemon thật — đánh dấu ``docker``; tự bỏ qua khi máy không có Docker/image.

Chạy riêng: ``make test-docker``.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path

import pytest

from sandbox_kit_clone.config import Settings
from sandbox_kit_clone.errors import AppError
from sandbox_kit_clone.manager.manager import Manager

pytestmark = pytest.mark.docker

IMAGE = os.environ.get("SANDBOX_KIT_SANDBOX_IMAGE", Settings().sandbox_image)


class _OwnedSessions(list):
    def append(self, session_id):
        super().append(session_id)
        registry = os.environ.get("SANDBOX_KIT_TEST_ARTIFACT_DIR")
        if registry:
            path = Path(registry) / "owned-sessions.jsonl"
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("a") as log:
                log.write(json.dumps({"session_id": session_id}) + "\n")


def _docker_client():
    try:
        import docker

        client = docker.from_env()
        client.ping()
        client.images.get(IMAGE)
    except Exception as exc:  # noqa: BLE001 — mọi lý do không dùng được Docker đều là skip
        pytest.skip(f"Docker hoặc image {IMAGE} không sẵn sàng: {exc}")
    return client


@pytest.fixture()
def manager(tmp_path: Path):
    client = _docker_client()
    from sandbox_kit_clone.providers.docker import LABEL_SESSION, DockerProvider

    provider = DockerProvider(image=IMAGE, client=client)
    mgr = Manager(Settings(data_dir=str(tmp_path / "data"), provider="docker"), provider)
    sessions: list[str] = _OwnedSessions()
    mgr._test_sessions = sessions  # type: ignore[attr-defined]
    yield mgr
    # Dọn mọi thứ test đã tạo (kể cả khi test fail giữa chừng).
    for c in client.containers.list(all=True, filters={"label": "sandbox-kit=1"}):
        if c.labels.get(LABEL_SESSION) in sessions:
            provider.terminate_sandbox(c.name)
    for sid in sessions:
        provider.cleanup_workspace(sid)


def _workspace(mgr: Manager) -> str:
    ws = mgr.create_workspace("docker-test")
    mgr._test_sessions.append(ws["session_id"])  # type: ignore[attr-defined]
    _w, vfs = mgr.resolve_session(ws["session_id"])
    vfs.write_file("src/app.py", "print('hi')\n")
    vfs.write_file("data/b.bin", bytes(range(256)))
    vfs.close()
    return ws["session_id"]


def test_http_mcp_end_to_end_demo(tmp_path: Path) -> None:
    """Real HTTP MCP → Docker exec → pull/edit/re-exec → stop → durable VFS result."""
    _docker_client().close()
    root = Path(__file__).resolve().parents[1]
    artifacts = os.environ.get("SANDBOX_KIT_TEST_ARTIFACT_DIR")
    output = Path(artifacts) / "mcp-e2e" if artifacts else tmp_path / "e2e"
    result = subprocess.run(
        [sys.executable, str(root / "scripts" / "demo_e2e.py"),
         "--driver", "sdk", "--output-dir", str(output)],
        cwd=root, capture_output=True, text=True, timeout=120, check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    report = json.loads((output / "report.json").read_text())
    assert report["status"] == "PASS" and report["passed"] == report["total"] == 12
    calls = json.loads((output / "tool-calls.json").read_text())
    assert sum(c["tool"] == "command_run" for c in calls) == 2
    assert sum(c["tool"] == "sync_pull" for c in calls) == 2


def test_lifecycle_with_materialized_files(manager: Manager) -> None:
    sid = _workspace(manager)
    started = manager.sandbox_start(sid, ttl_seconds=600, cpu=1, memory=256)
    sandbox_id = started["sandbox_id"]
    provider = manager.provider
    assert started["materialized_files"] == 2 and started["dial_target"].startswith("127.0.0.1:")

    detail = manager.sandbox_detail(sandbox_id)
    assert detail["info"]["state"] == "running" and detail["info"]["memory_mb"] == 256
    assert [f["path"] for f in detail["workspace"]["files"]] == ["data/b.bin", "src/app.py"]
    assert provider.read_workspace_file(sandbox_id, "data/b.bin")["content"] == bytes(range(256))
    limited = provider.list_workspace_files(sandbox_id, limit=1)
    assert limited["total"] == 2 and limited["truncated"] and len(limited["files"]) == 1
    clipped = provider.read_workspace_file(sandbox_id, "data/b.bin", max_bytes=8)
    assert clipped["truncated"] and clipped["content"] == bytes(range(8))
    with pytest.raises(AppError) as missing:
        provider.read_workspace_file(sandbox_id, "missing.txt")
    assert missing.value.code.value == "file_not_found"
    assert isinstance(provider.get_sandbox_diagnostics(sandbox_id, tail=5)["logs"], str)
    assert any(v["session_id"] == sid for v in provider.list_workspace_volumes())

    manager.sandbox_pause(sid)
    assert provider.get_sandbox_state(sandbox_id) == "paused"
    provider.pause_sandbox(sandbox_id)  # provider-level pause is idempotent
    assert provider.get_sandbox_metrics(sandbox_id)["available"] is False
    # Container đang tạm dừng vẫn liệt kê được file (qua archive).
    assert provider.list_workspace_files(sandbox_id)["total"] == 2
    manager.sandbox_resume(sid)
    assert provider.get_sandbox_state(sandbox_id) == "running"
    provider.start_sandbox(sandbox_id)  # already running is also safe
    provider.client.containers.get(sandbox_id).stop(timeout=1)
    provider.start_sandbox(sandbox_id)
    assert provider.get_sandbox_state(sandbox_id) == "running"
    before = provider.get_expiry(sandbox_id)
    manager.sandbox_renew(sid, 120)
    assert (provider.get_expiry(sandbox_id) - before).total_seconds() == 120

    volume = detail["info"]["volume"]
    manager.sandbox_stop(sid)
    assert sandbox_id not in provider.list_sandboxes()
    assert not provider._volume_exists(volume)
    provider.terminate_sandbox(sandbox_id)  # idempotent


def test_command_run_inside_container(manager: Manager) -> None:
    sid = _workspace(manager)
    manager.sandbox_start(sid, ttl_seconds=600)
    r = manager.command_run(sid, "cat src/app.py && whoami && pwd && python3 --version")
    assert r["exit_code"] == 0
    assert r["stdout"].startswith("print('hi')\nroot\n/workspace\nPython 3.12")
    seen: list[bytes] = []
    r = manager.command_run(sid, "echo a; sleep 0.5; echo b >&2", on_output=lambda _s, d: seen.append(d))
    assert seen == [b"a\n", b"b\n"] and r["stderr"] == "b\n"
    r = manager.command_run(sid, "sleep 60", timeout_seconds=1)
    assert r["timed_out"] is True
    # Tạm dừng / tiếp tục: kênh gRPC vẫn dùng lại được.
    manager.sandbox_pause(sid)
    manager.sandbox_resume(sid)
    assert manager.command_run(sid, "echo ok")["stdout"] == "ok\n"
    manager.sandbox_stop(sid)


def test_push_before_command_in_container(manager: Manager) -> None:
    """Gate W2 trên Docker: ghi SAU khi bật → lệnh kế tiếp thấy; xóa trong kho → mất trong sandbox."""
    sid = _workspace(manager)
    manager.sandbox_start(sid, ttl_seconds=600)
    _w, vfs = manager.resolve_session(sid)
    vfs.write_file("src/app.py", "print('bản mới')\n")
    vfs.write_file("docs/n.md", "# mới\n")
    vfs.delete_file("data/b.bin")
    vfs.close()
    r = manager.command_run(sid, "python3 src/app.py && find . -type f | sort")
    assert r["stdout"] == "bản mới\n./docs/n.md\n./src/app.py\n"
    assert (r["sync"]["put"], r["sync"]["deleted"]) == (2, 1)
    assert manager.sandbox_compare(sid)["in_sync"] is True
    manager.sandbox_stop(sid)


def test_orphan_is_listed_and_cleaned(manager: Manager) -> None:
    provider = manager.provider
    for ttl in (0, 60):
        sid = manager.create_workspace(f"orphan-{ttl}")["session_id"]
        manager._test_sessions.append(sid)  # type: ignore[attr-defined]
        orphan = provider.create_sandbox(sid, "", ttl)
        before = provider.get_expiry(orphan)
        provider.renew_sandbox(orphan, 30)
        expiry = provider.get_expiry(orphan)
        if ttl:
            assert (expiry - before).total_seconds() == 30
        else:
            assert before is None and expiry is None
        assert orphan in [o["sandbox_id"] for o in manager.sandbox_overview()["orphans"]]
        manager.terminate_orphan(orphan)
        assert orphan not in provider.list_sandboxes()


def test_network_disabled_sandbox_has_no_agent_endpoint(manager: Manager) -> None:
    from sandbox_kit_clone.providers.docker import DockerProvider

    provider = DockerProvider(IMAGE, network=False, client=manager.provider.client)
    sid = manager.create_workspace("network-disabled")["session_id"]
    manager._test_sessions.append(sid)  # type: ignore[attr-defined]
    bid = provider.create_sandbox(sid, "", 60)
    assert provider.describe_sandbox(bid)["network"] == "none"
    assert provider.get_dial_target(bid) == "" and provider.has_exec_agent(bid) is False


def test_provider_rejects_container_without_ownership_label(manager: Manager) -> None:
    provider = manager.provider
    container = provider.client.containers.create(IMAGE, command=["true"], labels={"sandbox-kit": "helper"})
    try:
        with pytest.raises(AppError) as error:
            provider.get_sandbox_state(container.id)
        assert error.value.code.value == "invalid_request"
        container.reload()  # rejected inspection did not delete the foreign resource
        assert container.status == "created"
    finally:
        container.remove(force=True)


def test_restart_recovers_container_renewal_and_unpulled_file(manager: Manager) -> None:
    """W4/A3: Manager và DockerProvider mới phải nhận nuôi container, không seed lại volume."""
    from sandbox_kit_clone.providers.docker import DockerProvider

    sid = _workspace(manager)
    bid = manager.sandbox_start(sid, ttl_seconds=600)["sandbox_id"]
    manager.sandbox_renew(sid, 900)
    expiry = manager.store.get_session(sid)["expires_at"]
    watermark = manager.store.get_sync_state(bid)["last_synced_revision"]
    assert manager.command_run(sid, "printf survived > result.txt")["exit_code"] == 0
    fresh_provider = DockerProvider(IMAGE)
    reboot = Manager(manager.settings, fresh_provider)
    try:
        recovered = reboot.recover()
        assert any(s["sandbox_id"] == bid for s in recovered["adopted"])
        assert reboot.store.get_session(sid)["expires_at"] == expiry
        assert fresh_provider.get_expiry(bid).isoformat() == expiry
        assert reboot.store.get_sync_state(bid)["last_synced_revision"] == watermark
        reboot.sync_pull(sid)
        _, vfs = reboot.resolve_session(sid)
        try:
            assert vfs.read_file("result.txt") == b"survived"
        finally:
            vfs.close()
        assert reboot.command_run(sid, "cat result.txt")["stdout"] == "survived"
        reboot.sandbox_stop(sid)
    finally:
        reboot.exec_clients.close()
        reboot.store.close()
        fresh_provider.client.close()


def test_sigkill_manager_during_command_does_not_lose_or_replay_changes(manager: Manager) -> None:
    """A3: kill -9 tiến trình điều phối thật giữa lệnh; container/volume nằm ngoài tiến trình."""
    from sandbox_kit_clone.providers.docker import DockerProvider

    sid = _workspace(manager)
    bid = manager.sandbox_start(sid, ttl_seconds=600)["sandbox_id"]
    child_code = """
import sys
from sandbox_kit_clone.config import Settings
from sandbox_kit_clone.manager.manager import Manager
from sandbox_kit_clone.providers.docker import DockerProvider
m = Manager(Settings(data_dir=sys.argv[1], provider="docker"), DockerProvider(sys.argv[2]))
m.command_run(sys.argv[3], "printf once >> executions.txt; printf durable > result.txt; sleep 30")
"""
    env = {**os.environ, "PYTHONPATH": str(Path(__file__).resolve().parents[1] / "src")}
    child = subprocess.Popen([sys.executable, "-c", child_code, manager.settings.data_dir, IMAGE, sid],
                             env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        deadline = time.monotonic() + 15
        while time.monotonic() < deadline:
            try:
                if manager.provider.read_workspace_file(bid, "result.txt")["content"] == b"durable":
                    break
            except AppError:
                pass
            assert child.poll() is None, "Tiến trình điều phối kết thúc trước điểm gây lỗi"
            time.sleep(0.05)
        else:
            pytest.fail("Lệnh trong sandbox chưa đến điểm gây lỗi")
        child.kill()
        child.wait(timeout=5)
        reboot = Manager(manager.settings, DockerProvider(IMAGE, client=manager.provider.client))
        try:
            report = reboot.recover()
            assert report["interrupted"] == 1
            assert reboot.command_run(sid, "cat executions.txt result.txt")["stdout"] == "oncedurable"
            reboot.sync_pull(sid)
            _, vfs = reboot.resolve_session(sid)
            try:
                assert vfs.read_file("result.txt") == b"durable"
                assert vfs.read_file("executions.txt") == b"once"
            finally:
                vfs.close()
            reboot.sandbox_stop(sid)
        finally:
            reboot.exec_clients.close()
            reboot.store.close()
    finally:
        if child.poll() is None:
            child.kill()
        child.wait(timeout=5)


def test_prepare_workspace_recreates_stale_volume(manager: Manager, tmp_path: Path) -> None:
    """Volume cũ còn file lạ (orphan từ lần stop dở) → prepare_workspace xóa hẳn rồi tạo mới.

    Nếu chỉ chép đè, file ma trong volume sẽ sống sót qua lần seed và lấn át nội dung mới.
    """
    from sandbox_kit_clone.providers.docker import LABEL, LABEL_SESSION

    provider = manager.provider
    client = provider.client
    session = "stale-volume-session"
    manager._test_sessions.append(session)  # type: ignore[attr-defined]

    # Giả lập volume cũ còn rác: tạo volume + viết file lạ qua container tạm.
    volume_name = provider._volume_name(session)
    client.volumes.create(name=volume_name, labels={LABEL: "1", LABEL_SESSION: session})
    client.containers.run(
        IMAGE,
        command=[
            "sh",
            "-c",
            (
                "echo ma > /workspace/orphan.txt && mkdir -p /workspace/stale-dir"
                " && echo x > /workspace/stale-dir/old.py"
            ),
        ],
        volumes={volume_name: {"bind": "/workspace", "mode": "rw"}},
        labels={LABEL: "helper"},
        remove=True,
    )

    # Seed từ thư mục host chỉ có đúng 1 file.
    source = tmp_path / "seed"
    source.mkdir()
    (source / "seed.txt").write_text("giong")

    provider.prepare_workspace(session, str(source))

    # Đọc lại toàn bộ file trong volume (qua container tạm): chỉ còn nội dung seed.
    out = client.containers.run(
        IMAGE,
        command=["find", "/workspace", "-type", "f"],
        volumes={volume_name: {"bind": "/workspace", "mode": "rw"}},
        labels={LABEL: "helper"},
        remove=True,
    )
    assert sorted(out.decode().splitlines()) == ["/workspace/seed.txt"]
    # Volume được tạo lại với label đầy đủ (vẫn do provider quản lý, quét dọn thấy được).
    labels = client.volumes.get(volume_name).attrs.get("Labels") or {}
    assert labels.get(LABEL) == "1" and labels.get(LABEL_SESSION) == session


def test_missing_image_is_clear_error(manager: Manager) -> None:
    with pytest.raises(AppError) as exc:
        manager.provider.create_sandbox("x", "sandbox-kit/khong-co:0", 60)
    assert exc.value.code.value == "provider_unavailable" and "make image" in exc.value.message

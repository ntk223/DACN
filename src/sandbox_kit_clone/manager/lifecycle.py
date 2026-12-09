"""W4: phục hồi từ DB + kiểm kê provider; dọn dẹp bảo thủ, không replay lệnh shell."""

from __future__ import annotations

import json
import logging
from datetime import UTC, datetime
from functools import partial
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from sandbox_kit_clone.manager.manager import Manager

log = logging.getLogger(__name__)
ACTIVE = {"STARTING", "RUNNING", "PAUSED"}


class LifecycleMaintenance:
    def __init__(self, manager: Manager) -> None:
        self.manager = manager

    def _inventory(self) -> tuple[dict[str, dict], list[dict]]:
        # Liệt kê thất bại phải nổi lên: lỗi mạng KHÔNG phải bằng chứng sandbox đã chết.
        inventory = {}
        errors = []
        for sandbox_id in self.manager.provider.list_sandboxes():
            try:
                inventory[sandbox_id] = self.manager.provider.describe_sandbox(sandbox_id)
            except Exception as exc:  # noqa: BLE001 — lỗi provider giữ tài nguyên để thử lại
                inventory[sandbox_id] = {}  # vẫn bảo vệ ID đang tồn tại nhưng chưa đọc được
                errors.append({"sandbox_id": sandbox_id, "error": str(exc)})
        return inventory, errors

    def recover(self) -> dict:
        m = self.manager
        if not m.settings.recovery_enabled:
            return {"skipped": "disabled"}
        inventory, errors = self._inventory()
        interrupted = m.store.list_stale_running(0)
        adopted, reset = [], []
        for session in m.store.list_sessions():
            sid = session["session_id"]
            with m._session_lock(sid):
                candidates = [bid for bid, info in inventory.items() if info.get("session_id") == sid]
                bid = session["sandbox_id"]
                if len(candidates) > 1:
                    errors.append({"session_id": sid, "error": "Nhiều sandbox cùng phiên; giữ để kiểm tra"})
                    continue
                if bid in inventory and not inventory[bid]:
                    continue
                bid = candidates[0] if candidates else bid
                if bid in inventory:
                    info = inventory[bid]
                    if info.get("session_id") != sid:
                        errors.append({"session_id": sid, "error": "Nhãn sở hữu sandbox không khớp"})
                        continue
                    state = info.get("state")
                    if state in ("running", "paused"):
                        adopted.append(m._op("sandbox_recover", session["workspace_id"], bid,
                                             partial(self._adopt, session, bid, state)))
                        continue
                    if state not in ("stopped", "created"):
                        continue
                if session["state"] == "STANDBY" and not bid:
                    continue
                if bid not in inventory and any(not info for info in inventory.values()):
                    continue  # không loại trừ được sandbox đang giữ volume của phiên này
                try:
                    reset.append(m._op("sandbox_recover_missing", session["workspace_id"], bid,
                                       partial(self._reset, sid, bid, bid in inventory)))
                except Exception as exc:  # noqa: BLE001 — lỗi provider giữ tài nguyên để thử lại
                    errors.append({"session_id": sid, "error": str(exc)})
        # Chỉ chạy lúc boot: thao tác cũ không còn worker. Không replay command_run/renew tự động.
        for op in interrupted:
            with m._locks_guard:
                if op["op_id"] in m._active_ops:
                    continue
            m.store.finish_operation(op["op_id"], "failed", json.dumps({
                "error": {"code": "interrupted", "message": "Tiến trình bị ngắt; đã đối soát sandbox"},
            }))
        result = {"adopted": adopted, "reset": reset, "interrupted": len(interrupted), "errors": errors}
        log.info("sandbox recovery: %s", result)
        return result

    def _adopt(self, session: dict, bid: str, state: str) -> dict:
        m = self.manager
        expiry = session["expires_at"]
        restore = getattr(m.provider, "restore_expiry", None)
        if callable(restore):
            restore(bid, m._parse_iso(expiry))
        # Giữ watermark và baseline per-file; stale buộc push kiểm tra lại.
        m.store.upsert_sync_state(bid, session["workspace_id"], status="stale")
        m.store.set_session_runtime(session["session_id"], state.upper(), bid, expiry)
        return {"session_id": session["session_id"], "sandbox_id": bid, "state": state.upper()}

    def _reset(self, sid: str, bid: str | None, exists: bool) -> dict:
        m = self.manager
        if exists:
            m.provider.terminate_sandbox(bid)
        cleanup = getattr(m.provider, "cleanup_workspace", None)
        if callable(cleanup):
            cleanup(sid)
        if bid:
            m.exec_clients.drop(bid)
        m.store.set_session_runtime(sid, "STANDBY", None, None)
        return {"session_id": sid, "state": "STANDBY"}

    def run(self, *, sweep_orphans: bool = True, now: datetime | None = None) -> dict:
        m = self.manager
        now = now or datetime.now(UTC)
        result: dict = {"expired": [], "orphans": [], "volumes": [], "errors": []}
        if m.settings.cleanup_enabled:
            for snapshot in m.store.list_sessions():
                sid = snapshot["session_id"]
                lock = m._session_lock(sid)
                if not lock.acquire(blocking=False):
                    continue  # command/sync/start đang chạy; thử lại chu kỳ sau
                try:
                    session = m.store.get_session(sid)
                    expiry = m._parse_iso(session["expires_at"])
                    if session["state"] != "RUNNING" or expiry is None or expiry > now:
                        continue
                    # Hỏi trạng thái thật: PAUSED không bị dọn dù DB lệch; lỗi provider giữ nguyên.
                    state = m.provider.get_sandbox_state(session["sandbox_id"])
                    if state != "running":
                        continue
                    m.sandbox_stop(sid)  # pull trước; lỗi/conflict/mass-delete giữ sandbox và volume
                    result["expired"].append(sid)
                except Exception as exc:  # noqa: BLE001 — lỗi provider giữ tài nguyên để thử lại
                    log.warning("TTL cleanup giữ lại phiên %s: %s", sid, exc)
                    result["errors"].append({"session_id": sid, "error": str(exc)})
                finally:
                    lock.release()
            from sandbox_kit_clone.gateway.gc import gc_staging
            result["staging"] = gc_staging(m.settings, now.timestamp())
        if sweep_orphans and m.settings.orphan_cleanup_enabled:
            self._orphans(now, result)
        for op in m.store.list_stale_running(m.settings.operation_stale_seconds):
            with m._locks_guard:
                if op["op_id"] in m._active_ops:
                    continue
            m.store.finish_operation(op["op_id"], "failed", json.dumps({"error": {"code": "stale_operation"}}))
        return result

    def _old_enough(self, raw: str | None, now: datetime) -> bool:
        created = self.manager._parse_iso(raw)
        return created is not None and (now - created).total_seconds() >= self.manager.settings.orphan_min_age_seconds

    def _orphans(self, now: datetime, result: dict) -> None:
        m = self.manager
        inventory, errors = self._inventory()
        result["errors"].extend(errors)
        for bid, info in inventory.items():
            sid = info.get("session_id")
            if not sid or info.get("state") == "paused" or not self._old_enough(info.get("created_at"), now):
                continue
            lock = m._session_lock(sid)
            if not lock.acquire(blocking=False):
                continue
            try:
                session = m.store.get_session(sid)
                if session and session["state"] in ACTIVE:
                    continue
                # Bảo vệ cả con trỏ DB sai nhãn; dữ liệu không chắc chắn không được tự xóa.
                if any(s["sandbox_id"] == bid and s["state"] in ACTIVE for s in m.store.list_sessions()):
                    continue
                m.terminate_orphan(bid)
                result["orphans"].append(bid)
            except Exception as exc:  # noqa: BLE001 — lỗi provider giữ tài nguyên để thử lại
                result["errors"].append({"sandbox_id": bid, "error": str(exc)})
                log.warning("orphan cleanup %s: %s", bid, exc)
            finally:
                lock.release()
        list_volumes = getattr(m.provider, "list_workspace_volumes", None)
        if not callable(list_volumes):
            return
        for volume in list_volumes():
            sid = volume.get("session_id")
            if not sid or not self._old_enough(volume.get("created_at"), now):
                continue
            lock = m._session_lock(sid)
            if not lock.acquire(blocking=False):
                continue
            try:
                session = m.store.get_session(sid)
                if session and session["state"] in ACTIVE:
                    continue
                # Kiểm kê lại: không xóa volume đang gắn vào bất kỳ container nào.
                current, _ = self._inventory()
                if any(not info or info.get("session_id") == sid for info in current.values()):
                    continue
                m._op("volume_orphan_cleanup", session["workspace_id"] if session else "", None,
                      partial(self._cleanup_volume, sid))
                result["volumes"].append(sid)
            except Exception as exc:  # noqa: BLE001 — lỗi provider giữ tài nguyên để thử lại
                result["errors"].append({"session_id": sid, "error": str(exc)})
            finally:
                lock.release()

    def _cleanup_volume(self, session_id: str) -> dict:
        self.manager.provider.cleanup_workspace(session_id)
        return {"session_id": session_id, "volume_removed": True}

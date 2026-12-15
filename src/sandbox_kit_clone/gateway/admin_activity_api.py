"""Read-only operational activity for the presentation/monitoring UI.

Use the existing operation ledger; no synthetic events and no new logging database.
Expose selected result metadata only, never command environment, file bodies or output.
"""
from __future__ import annotations

import json
from datetime import UTC, datetime

from fastapi import APIRouter, Query, Request

from sandbox_kit_clone.gateway.admin_api import _workspace_labels

admin_activity_router = APIRouter(prefix="/admin/api", include_in_schema=False)

LABELS = {
    "workspace_create": "Tạo workspace", "sandbox_start": "Khởi động sandbox",
    "sandbox_stop": "Dừng sandbox", "sandbox_pause": "Tạm dừng sandbox",
    "sandbox_resume": "Tiếp tục sandbox", "sandbox_renew": "Gia hạn phiên",
    "command_run": "Chạy lệnh", "sync_push": "Đẩy file vào sandbox",
    "sync_pull": "Nhận file về kho", "sandbox_recover": "Khôi phục phiên",
    "sandbox_recover_missing": "Đối chiếu phiên bị gián đoạn",
}


def _digest(raw: str | None) -> dict:
    try:
        value = json.loads(raw or "{}")
        return value if isinstance(value, dict) else {}
    except (ValueError, TypeError):
        return {}


def activity_event(row: dict, names: dict[str, str]) -> dict:
    digest = _digest(row.get("result_digest"))
    error = digest.get("error") or digest.get("error_detail")
    error = error if isinstance(error, dict) else {"message": str(error)} if error else {}
    exit_code = digest.get("exit_code")
    timed_out = digest.get("timed_out") is True
    status = row["status"]
    # A successful RPC can still contain a failed/terminated shell command.
    if status != "running" and (error or timed_out or (exit_code is not None and exit_code != 0)):
        status = "failed"
    kind = row["type"]
    summary = "Đang xử lý" if status == "running" else "Đã hoàn tất"
    if error:
        summary = str(error.get("message") or error.get("code") or "Thao tác không thành công")[:240]
    elif timed_out:
        summary = "Lệnh đã vượt thời gian chờ"
    elif exit_code is not None:
        summary = f"Lệnh kết thúc với mã {exit_code}"
    elif kind == "workspace_create":
        summary = "Workspace và phiên làm việc đã sẵn sàng" if status == "success" else summary
    elif status == "failed":
        summary = "Thao tác không thành công"
    return {
        "id": row["op_id"], "kind": kind, "label": LABELS.get(kind, kind),
        "status": status, "recorded_status": row["status"], "created_at": row["created_at"],
        "workspace_id": row["workspace_id"], "workspace_name": names.get(row["workspace_id"]),
        "session_id": row.get("session_id") or (digest.get("session_id") if kind == "workspace_create" else None),
        "sandbox_id": row.get("sandbox_id") or digest.get("sandbox_id"),
        "summary": summary, "exit_code": exit_code, "timed_out": timed_out,
        "duration_ms": digest.get("duration_ms"), "error_code": error.get("code"),
    }


@admin_activity_router.get("/activity")
def activity(request: Request, limit: int = Query(200, ge=1, le=500)) -> dict:
    manager = request.app.state.manager
    store = manager.store
    with store._lock:
        rows = [dict(r) for r in store._conn.execute(
            "SELECT * FROM operations ORDER BY created_at DESC, op_id DESC LIMIT ?", (limit,),
        ).fetchall()]
        total = store._conn.execute("SELECT COUNT(*) FROM operations").fetchone()[0]
    names = {wid: str(meta["name"]) for wid, meta in _workspace_labels(manager).items() if meta.get("name")}
    events = [activity_event(row, names) for row in rows]
    return {
        "events": events, "workspace_names": names, "total": total, "limit": limit,
        "counts": {s: sum(e["status"] == s for e in events) for s in ["running", "success", "failed"]},
        "updated_at": datetime.now(UTC).isoformat(),
        "scope": "Recent operation ledger: workspace creation, sandbox lifecycle, commands and synchronization",
    }

import { useState } from "react";

import { Button } from "@/components/Button";
import { Modal } from "@/components/Modal";
import { post, putJson } from "@/lib/api";
import type { CreateWorkspaceResponse } from "./types";

const PROGRAM = `import json
from pathlib import Path

MULTIPLIER = 1
data = json.loads(Path("input.json").read_text())
result = {
    "run_id": data["run_id"],
    "total": sum(data["numbers"]) * MULTIPLIER,
    "count": len(data["numbers"]),
}
Path("result.json").write_text(json.dumps(result, indent=2))
print(json.dumps(result, indent=2))
`;

export function PrepareDemoModal({ open, onClose, onPrepared }: {
  open: boolean;
  onClose: () => void;
  onPrepared: (workspaceId: string) => Promise<void>;
}) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const prepare = async () => {
    if (busy) return;
    setBusy(true);
    setError("");
    let created: CreateWorkspaceResponse | null = null;
    try {
      created = await post<CreateWorkspaceResponse>("/admin/api/workspaces", {
        name: `Demo Python ${new Date().toLocaleTimeString("vi-VN", { hour: "2-digit", minute: "2-digit" })}`,
        conflict_policy: "sandbox_wins",
      });
      const url = `/admin/api/workspaces/${encodeURIComponent(created.workspace_id)}/file`;
      await putJson(url, { path: "app.py", content: PROGRAM });
      await putJson(url, { path: "input.json", content: JSON.stringify({ run_id: `demo-${Date.now()}`, numbers: [1,2,3,4,5,6,7,8,9,10] }, null, 2) });
      await onPrepared(created.workspace_id);
      onClose();
    } catch (reason) {
      const message = reason instanceof Error ? reason.message : "Không chuẩn bị được dữ liệu";
      setError(created ? `Workspace ${created.workspace_id} đã được tạo nhưng chuẩn bị chưa hoàn tất. Mở kho file để kiểm tra. ${message}` : message);
    } finally { setBusy(false); }
  };
  return <Modal open={open} title="Chuẩn bị demo Python" onClose={busy ? () => undefined : onClose}>
    <div className="demo-prepare">
      <p>Tạo một workspace mới với hai file, sẵn sàng để bạn trình bày luồng thực thi thật.</p>
      <dl className="kv">
        <div className="kv-pair"><dt>app.py</dt><dd>Đọc dữ liệu, tính tổng và ghi kết quả.</dd></div>
        <div className="kv-pair"><dt>input.json</dt><dd>Dãy số từ 1 đến 10, tổng ban đầu là 55.</dd></div>
      </dl>
      <div className="demo-prepare-hint"><strong>Sau khi chuẩn bị</strong>
        <p>Mở phiên thực thi, bật sandbox và chạy <code>python3 app.py</code>. File <code>result.json</code> sẽ được sinh bởi chương trình.</p>
        <p>Đổi <code>MULTIPLIER = 1</code> thành <code>MULTIPLIER = 2</code> trong kho rồi chạy lại để minh họa tự đồng bộ: kết quả thành 110.</p>
      </div>
      {error && <p className="monitor-error" role="alert">{error}</p>}
      <div className="demo-prepare-actions"><Button disabled={busy} onClick={onClose}>Đóng</Button>
        <Button variant="primary" loading={busy} onClick={() => void prepare()}>Chuẩn bị workspace demo</Button></div>
    </div>
  </Modal>;
}

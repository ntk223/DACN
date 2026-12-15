import { useEffect, useRef, useState } from "react";

import { Card } from "@/components/Card";
import { sandboxApi } from "@/features/sandbox/sandboxApi";
import type { SandboxDetail } from "@/features/sandbox/types";
import { formatBytes } from "@/lib/format";

export function ResourcePanel({ sandboxId, auto }: { sandboxId: string | null; auto: boolean }) {
  const [detail, setDetail] = useState<SandboxDetail | null>(null);
  const [error, setError] = useState("");
  const autoRef = useRef(auto);
  autoRef.current = auto;
  useEffect(() => {
    let disposed = false;
    let busy = false;
    let controller: AbortController | null = null;
    setDetail(null);
    setError("");
    if (!sandboxId) return;
    const load = async () => {
      if (busy || disposed) return;
      busy = true;
      controller = new AbortController();
      const timeout = window.setTimeout(() => controller?.abort(), 10000);
      try {
        const data = await sandboxApi.detail(sandboxId, controller.signal);
        if (!disposed) { setDetail(data); setError(""); }
      } catch (reason) {
        if (!disposed) setError(reason instanceof Error ? reason.message : "Không đọc được tài nguyên");
      } finally { window.clearTimeout(timeout); busy = false; }
    };
    void load();
    const timer = window.setInterval(() => { if (autoRef.current && !document.hidden) void load(); }, 5000);
    return () => { disposed = true; controller?.abort(); window.clearInterval(timer); };
  }, [sandboxId]);
  const metrics = detail?.metrics;
  const memory = metrics?.memory_bytes;
  const limit = metrics?.memory_limit_bytes;
  return <Card title="Tài nguyên sandbox" className="monitor-resource">
    {!sandboxId ? <p className="monitor-muted">Chọn một hoạt động của sandbox đang chạy để xem CPU và bộ nhớ.</p>
      : <>
        <p className="mono monitor-muted">{sandboxId}</p>
        {error && <p className="monitor-error">{error}. Số liệu hiển thị có thể đã cũ.</p>}
        {metrics?.available ? <div className="resource-readings">
          <div><span>CPU</span><strong>{metrics.cpu_percent == null ? "—" : `${metrics.cpu_percent.toFixed(1)}%`}</strong></div>
          <div><span>Bộ nhớ</span><strong>{memory == null ? "—" : formatBytes(memory)}</strong></div>
          {memory != null && limit != null && limit > 0 && <>
            <div className="meter"><div style={{ width: `${Math.min(100, 100 * memory / limit)}%` }} /></div>
            <p className="monitor-muted">Giới hạn bộ nhớ {formatBytes(limit)}</p>
          </>}
          <div><span>Tiến trình</span><strong>{metrics.pids ?? "—"}</strong></div>
        </div> : <p className="monitor-muted">{error ? "Chưa có số liệu mới." : detail ? metrics?.reason || "Provider chưa cung cấp số liệu tài nguyên." : "Đang đọc số liệu thực tế…"}</p>}
      </>}
  </Card>;
}

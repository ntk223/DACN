import { useMemo, useState } from "react";

import { Badge } from "@/components/Badge";
import { Button } from "@/components/Button";
import { Card } from "@/components/Card";
import { StateBadge } from "@/components/StateBadge";
import { IconArrowDown, IconBox, IconSearch, IconTerminal, IconWarn } from "@/components/icons";
import { formatTime } from "@/lib/format";
import { ActivityList } from "./ActivityList";
import { ResourcePanel } from "./ResourcePanel";
import { SnapshotStatus } from "./SnapshotStatus";
import { activityLabel, activityTone, shortId, useSystemSnapshot } from "./useSystemSnapshot";
import "./monitoring.css";

export interface MonitoringPageProps {
  workspaceId?: string;
  onOpenWorkspace: (workspaceId: string) => void;
  onOpenSandbox: (sessionId: string) => void;
}

export function MonitoringPage({ workspaceId = "", onOpenWorkspace, onOpenSandbox }: MonitoringPageProps) {
  const [auto, setAuto] = useState(true);
  const data = useSystemSnapshot(auto);
  const [workspace, setWorkspace] = useState(workspaceId);
  const [status, setStatus] = useState("");
  const [kind, setKind] = useState("");
  const [query, setQuery] = useState("");
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [showAllSessions, setShowAllSessions] = useState(false);
  const [visibleEvents, setVisibleEvents] = useState(12);
  const names = data.activity?.workspace_names ?? {};
  const events = useMemo(() => (data.activity?.events ?? []).filter(event => {
    const haystack = `${event.label} ${event.workspace_name ?? ""} ${event.workspace_id} ${event.summary} ${event.session_id ?? ""}`.toLocaleLowerCase("vi");
    return (!workspace || event.workspace_id === workspace) && (!status || event.status === status)
      && (!kind || (kind === "sandbox" ? event.kind.startsWith("sandbox_") : kind === "sync" ? event.kind.startsWith("sync_") : event.kind === kind))
      && haystack.includes(query.toLocaleLowerCase("vi"));
  }), [data.activity, workspace, status, kind, query]);
  const selected = events.find(event => event.id === selectedId) ?? events[0] ?? null;
  const sessions = data.sandboxes?.sessions ?? [];
  const active = sessions.filter(session => session.state !== "STANDBY" && (!workspace || session.workspace_id === workspace));
  const resourceId = selected ? active.find(s => s.session_id === selected.session_id)?.sandbox_id ?? null
    : active[0]?.sandbox_id ?? null;
  const warnings = sessions.filter(session => session.drift).length + (data.sandboxes?.orphans.length ?? 0);

  return <div className="monitor-page">
    <div className="monitor-heading">
      <p>Theo dõi phiên thực thi, đồng bộ và kết quả thao tác từ nhật ký của hệ thống.</p>
      <Badge tone="default">{data.sandboxes?.provider ? `Provider ${data.sandboxes.provider}` : "Đang xác định provider"}</Badge>
    </div>
    <SnapshotStatus errors={data.errors} updatedAt={data.updatedAt} auto={auto} refreshing={data.refreshing}
      onRefresh={() => void data.refresh(true)} onToggle={() => setAuto(v => !v)} />
    <section className="monitor-metrics" aria-label="Thông số toàn hệ thống">
      <div><span>Sandbox đang chạy</span><strong>{data.sandboxes ? sessions.filter(s => s.state === "RUNNING").length : "—"}</strong><small>Trạng thái phiên hiện tại</small></div>
      <div><span>Sandbox tạm dừng</span><strong>{data.sandboxes ? sessions.filter(s => s.state === "PAUSED").length : "—"}</strong><small>Đang giữ phiên và dữ liệu</small></div>
      <div><span>Thao tác đang xử lý</span><strong>{data.activity?.counts.running ?? "—"}</strong><small>Trong {data.activity?.limit ?? 200} thao tác gần nhất</small></div>
      <div><span>Thao tác không thành công</span><strong className={data.activity?.counts.failed ? "monitor-error" : ""}>{data.activity?.counts.failed ?? "—"}</strong><small>Trong {data.activity?.limit ?? 200} thao tác gần nhất</small></div>
    </section>
    {warnings > 0 && <div className="monitor-alert"><IconWarn /><p>Có {warnings} tín hiệu cần đối chiếu: phiên lệch trạng thái hoặc sandbox không có phiên sở hữu. Mở Quản lý sandbox để kiểm tra.</p></div>}
    <details className="monitor-session-collapse">
      <summary><IconBox /><strong>Phiên đang hoạt động</strong><span>{active.length} phiên{workspace ? " trong workspace đang chọn" : " trên hệ thống"}</span><IconArrowDown size={16} /></summary>
    <Card title="Chi tiết phiên" className="monitor-session-card"
      actions={<span className="monitor-muted">{workspace ? "Trong workspace đang chọn" : "Tất cả workspace"} · {active.length} phiên</span>}>
      {active.length ? <>
        <div className="monitor-table-wrap"><table className="table"><thead><tr>
          <th>Workspace / phiên</th><th>Trạng thái</th><th>Đồng bộ</th><th>Hết hạn</th><th><span className="sr-only">Thao tác</span></th>
        </tr></thead><tbody>{(showAllSessions ? active : active.slice(0, 5)).map(session => <tr key={session.session_id}>
          <td><strong>{names[session.workspace_id] || session.workspace_name || `Workspace ${shortId(session.workspace_id)}`}</strong>
            <span className="monitor-id mono" title={session.session_id}>{shortId(session.session_id)} / {session.sandbox_id ?? "đang khởi tạo"}</span></td>
          <td><StateBadge state={session.drift ? "DRIFT" : session.state} /></td>
          <td>{session.sync ? session.sync.pending_push ? <Badge tone="yellow">{session.sync.pending_push} thay đổi chờ đẩy</Badge>
            : session.sync.status === "synced" ? <Badge tone="green">Đã đồng bộ</Badge>
            : <Badge tone="gray">Chưa xác nhận đồng bộ</Badge> : <span className="monitor-muted">Chưa có số liệu</span>}</td>
          <td>{session.expires_at ? formatTime(session.expires_at) : "Không đặt hạn"}</td>
          <td><Button size="sm" onClick={() => onOpenSandbox(session.session_id)}><IconTerminal size={16} />Mở phiên</Button></td>
        </tr>)}</tbody></table></div>
        {active.length > 5 && <Button size="sm" onClick={() => setShowAllSessions(v => !v)}>{showAllSessions ? "Thu gọn danh sách" : `Xem đủ ${active.length} phiên`}</Button>}
      </> : <p className="monitor-muted">{data.sandboxes ? "Chưa có sandbox đang hoạt động trong phạm vi này. Khởi động một phiên từ trang Chạy lệnh." : "Đang đọc trạng thái sandbox…"}</p>}
    </Card>
    </details>
    <div className="monitor-columns">
      <Card title="Dòng hoạt động" className="monitor-events" actions={<span className="monitor-muted">{Math.min(events.length, visibleEvents)}/{events.length} sự kiện</span>}>
        <div className="monitor-filters">
          <label><span>Workspace</span><select className="select" value={workspace} onChange={e => setWorkspace(e.target.value)}>
            <option value="">Tất cả workspace</option>
            {(data.overview?.workspaces ?? []).map(ws => <option key={ws.id} value={ws.id}>{names[ws.id] || ws.name || `Workspace ${shortId(ws.id)}`}</option>)}
          </select></label>
          <label><span>Kết quả</span><select className="select" value={status} onChange={e => setStatus(e.target.value)}>
            <option value="">Tất cả kết quả</option><option value="running">Đang xử lý</option><option value="success">Hoàn tất</option><option value="failed">Không thành công</option>
          </select></label>
          <label><span>Hoạt động</span><select className="select" value={kind} onChange={e => setKind(e.target.value)}>
            <option value="">Tất cả hoạt động</option><option value="command_run">Chạy lệnh</option><option value="sandbox">Vòng đời sandbox</option><option value="sync">Đồng bộ</option><option value="workspace_create">Tạo workspace</option>
          </select></label>
          <label className="monitor-search"><span>Tìm kiếm</span><div><IconSearch /><input className="input" placeholder="Tên workspace, mã phiên, kết quả…" value={query} onChange={e => setQuery(e.target.value)} /></div></label>
        </div>
        {(workspace || status || kind || query) && <Button variant="ghost" size="sm" onClick={() => { setWorkspace(""); setStatus(""); setKind(""); setQuery(""); setVisibleEvents(12); }}>Xóa bộ lọc</Button>}
        {!data.activity && !data.errors.length ? <p className="monitor-muted">Đang tải nhật ký hoạt động…</p>
          : <ActivityList events={events.slice(0, visibleEvents)} selectedId={selected?.id} onSelect={event => setSelectedId(event.id)} />}
        {events.length > visibleEvents && <Button size="sm" onClick={() => setVisibleEvents(value => value + 12)}>Xem thêm hoạt động</Button>}
        <p className="monitor-footnote">Hiển thị cửa sổ {data.activity?.limit ?? 200} thao tác gần nhất, trong tổng {data.activity?.total ?? "—"} thao tác đã ghi nhận. Nhật ký gồm tạo workspace, vòng đời, chạy lệnh và đồng bộ; không lưu nội dung file hoặc stdout/stderr.</p>
      </Card>
      <aside className="monitor-inspector" aria-label="Chi tiết hoạt động">
        <Card title="Chi tiết được chọn">
          {selected ? <div className="monitor-event-detail">
            <div className="monitor-detail-title"><h3>{selected.label}</h3><Badge tone={activityTone(selected)}>{activityLabel(selected)}</Badge></div>
            <p className={selected.status === "failed" ? "monitor-error" : "monitor-muted"}>{selected.summary}</p>
            <dl className="kv">
              <div className="kv-pair"><dt>Workspace</dt><dd>{selected.workspace_name || shortId(selected.workspace_id)}</dd></div>
              <div className="kv-pair"><dt>Ghi nhận lúc</dt><dd>{formatTime(selected.created_at)}</dd></div>
              {selected.exit_code != null && <div className="kv-pair"><dt>Mã kết thúc</dt><dd className="mono">{selected.exit_code}</dd></div>}
              {selected.duration_ms != null && <div className="kv-pair"><dt>Thời gian chạy</dt><dd>{selected.duration_ms.toLocaleString("vi-VN")} ms</dd></div>}
              {selected.kind === "command_run" && <div className="kv-pair"><dt>Vượt thời gian</dt><dd>{selected.timed_out ? "Có" : selected.status === "running" ? "Đang chạy" : "Không"}</dd></div>}
              {selected.error_code && <div className="kv-pair"><dt>Mã lỗi</dt><dd className="mono">{selected.error_code}</dd></div>}
            </dl>
            <div className="monitor-detail-actions"><Button size="sm" onClick={() => onOpenWorkspace(selected.workspace_id)}>Mở kho file</Button>
              <Button size="sm" variant="primary" disabled={!selected.session_id} onClick={() => selected.session_id && onOpenSandbox(selected.session_id)}>Mở phiên</Button></div>
            <details className="monitor-identifiers"><summary>Mã định danh</summary><dl className="kv">
              <div className="kv-pair"><dt>Operation</dt><dd className="mono">{selected.id}</dd></div>
              <div className="kv-pair"><dt>Session</dt><dd className="mono">{selected.session_id ?? "Không được ghi nhận"}</dd></div>
              <div className="kv-pair"><dt>Sandbox</dt><dd className="mono">{selected.sandbox_id ?? "Chưa có sandbox"}</dd></div>
            </dl></details>
          </div> : <p className="monitor-muted">Chọn một sự kiện để xem kết quả và mở đúng phiên làm việc.</p>}
        </Card>
        <ResourcePanel sandboxId={resourceId} auto={auto} />
      </aside>
    </div>
  </div>;
}

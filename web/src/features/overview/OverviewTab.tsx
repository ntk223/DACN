import { useEffect, useState } from "react";

import { Badge } from "@/components/Badge";
import { Button } from "@/components/Button";
import { Card } from "@/components/Card";
import { StateBadge } from "@/components/StateBadge";
import { ToastStack, useToasts } from "@/components/Toast";
import { IconBox, IconFile, IconFolder, IconGauge, IconPlay, IconPlus } from "@/components/icons";
import { ActivityList } from "@/features/monitoring/ActivityList";
import { SnapshotStatus } from "@/features/monitoring/SnapshotStatus";
import { shortId, useSystemSnapshot } from "@/features/monitoring/useSystemSnapshot";
import { CreateWorkspaceModal } from "@/features/vfs/CreateWorkspaceModal";
import { vfsApi } from "@/features/vfs/vfsApi";
import { sandboxApi } from "@/features/sandbox/sandboxApi";
import { formatBytes } from "@/lib/format";
import "@/features/monitoring/monitoring.css";
import "./demo-overview.css";
import { PrepareDemoModal } from "./PrepareDemoModal";

export interface OverviewTabProps {
  onOpenWorkspace: (workspaceId: string, file?: string) => void;
  onOpenSandbox: (sessionId: string) => void;
  onOpenMonitoring: (workspaceId?: string) => void;
}

export function OverviewTab({ onOpenWorkspace, onOpenSandbox, onOpenMonitoring }: OverviewTabProps) {
  const [auto, setAuto] = useState(true);
  const [createOpen, setCreateOpen] = useState(false);
  const [demoOpen, setDemoOpen] = useState(false);
  const [receiving, setReceiving] = useState(false);
  const [selectedId, setSelectedId] = useState(() => {
    try { return window.localStorage.getItem("sandbox-kit.demo.workspace") ?? ""; } catch { return ""; }
  });
  const data = useSystemSnapshot(auto);
  const { toasts, push } = useToasts();
  const workspaces = [...(data.overview?.workspaces ?? [])].sort((a, b) => b.created_at.localeCompare(a.created_at));
  const names = data.activity?.workspace_names ?? {};
  const selected = workspaces.find(workspace => workspace.id === selectedId) ?? workspaces[0];
  const selectedName = selected ? names[selected.id] || selected.name || `Workspace ${shortId(selected.id)}` : "Chưa chọn workspace";
  const sessions = data.sandboxes?.sessions ?? [];
  const selectedSession = sessions.find(s => s.session_id === selected?.session_id)
    ?? sessions.find(s => s.workspace_id === selected?.id);
  const selectWorkspace = (id: string) => {
    setSelectedId(id);
    try { window.localStorage.setItem("sandbox-kit.demo.workspace", id); } catch { /* selection still works */ }
  };
  useEffect(() => {
    if (!selectedId && data.overview?.workspaces.length) {
      const newest = [...data.overview.workspaces].sort((a, b) => b.created_at.localeCompare(a.created_at))[0];
      if (newest) setSelectedId(newest.id);
    }
  }, [data.overview, selectedId]);
  const fileCount = workspaces.reduce((sum, workspace) => sum + (workspace.file_count ?? 0), 0);
  const receiveResults = async () => {
    if (!selected || receiving) return;
    if (selectedSession?.state === "PAUSED") {
      push("Phiên đang tạm dừng. Tiếp tục sandbox trước khi nhận kết quả.", "warn");
      return;
    }
    setReceiving(true);
    try {
      if (selectedSession?.state === "RUNNING") {
        const result = await sandboxApi.pull(selectedSession.session_id);
        if (result.failures?.length) throw new Error("Có file chưa nhận được về kho. Mở mục Đồng bộ trong phiên để kiểm tra.");
        if (result.conflicts?.length) push("Đã nhận kết quả có xung đột. Kiểm tra nội dung file và chính sách đồng bộ.", "warn");
      }
      const detail = await vfsApi.workspace(selected.id);
      onOpenWorkspace(selected.id, detail.files.some(file => file.path === "result.json") ? "result.json" : undefined);
    } catch (reason) { push(reason instanceof Error ? reason.message : "Không nhận được kết quả", "error"); }
    finally { setReceiving(false); }
  };
  const steps = [
    { title: "Chuẩn bị mã nguồn", copy: "Mở workspace, tạo hoặc chỉnh sửa file trong kho VFS.", icon: <IconFile size={23} />,
      action: "Mở kho file", disabled: !selected, run: () => selected && onOpenWorkspace(selected.id) },
    { title: "Thực thi trong sandbox", copy: "Khởi động phiên, chạy chương trình và đọc output thực tế.", icon: <IconPlay size={23} />,
      action: "Mở phiên thực thi", disabled: !selectedSession, run: () => selectedSession && onOpenSandbox(selectedSession.session_id) },
    { title: "Kiểm tra kết quả", copy: "Nhận file về kho, đối chiếu nội dung và phiên bản đã lưu.", icon: <IconFolder size={23} />,
      action: receiving ? "Đang nhận kết quả…" : "Nhận và xem kết quả", disabled: !selected || receiving || !data.sandboxes, run: () => void receiveResults() },
    { title: "Theo dõi hoạt động", copy: "Quan sát vòng đời, đồng bộ và kết quả các thao tác của phiên.", icon: <IconGauge size={23} />,
      action: "Mở giám sát", disabled: false, run: () => onOpenMonitoring(selected?.id) },
  ];

  return <div className="demo-overview">
    <section className="demo-intro">
      <div className="demo-intro-copy"><div className="demo-product-label"><IconBox size={19} /><span>Không gian vận hành Sandbox</span></div>
        <h2>Từ mã nguồn đến<br />kết quả thực thi.</h2>
        <p>Chọn một workspace và đi qua từng bước. Mọi trạng thái, kết quả và hoạt động được lấy trực tiếp từ hệ thống.</p>
        <div className="demo-intro-actions"><Button variant="primary" onClick={() => setDemoOpen(true)}><IconPlay />Chuẩn bị demo Python</Button>
          <Button onClick={() => setCreateOpen(true)}><IconPlus />Tạo workspace trống</Button></div>
      </div>
      <div className="demo-context">
        <div className="demo-context-heading"><span>Workspace trình diễn</span>{selectedSession && <StateBadge state={selectedSession.state} />}</div>
        <label htmlFor="demo-workspace">Bạn muốn trình bày workspace nào?</label>
        <select id="demo-workspace" className="select" value={selected?.id ?? ""} disabled={!workspaces.length}
          onChange={event => selectWorkspace(event.target.value)}>
          {!workspaces.length && <option value="">Tạo workspace để bắt đầu</option>}
          {workspaces.map(workspace => <option key={workspace.id} value={workspace.id}>{names[workspace.id] || workspace.name || `Workspace ${shortId(workspace.id)}`}</option>)}
        </select>
        <strong>{selectedName}</strong>
        <p>{selected ? `${selected.file_count ?? 0} file trong kho · ${formatBytes(selected.used_bytes ?? 0)} · revision ${selected.revision ?? 0}`
          : "Workspace giữ mã nguồn và kết quả. Sandbox là môi trường thực thi của workspace."}</p>
        {selected && <span className="mono demo-context-id" title={selected.id}>{selected.id}</span>}
      </div>
    </section>

    <SnapshotStatus errors={data.errors} updatedAt={data.updatedAt} auto={auto} refreshing={data.refreshing}
      onRefresh={() => void data.refresh(true)} onToggle={() => setAuto(value => !value)} />

    <section className="demo-journey" aria-label="Bốn bước trình diễn">
      {steps.map((step, index) => <article className="demo-step" key={step.title}>
        <div className="demo-step-top"><span className="demo-step-number">{String(index + 1).padStart(2, "0")}</span>{step.icon}</div>
        <h3>{step.title}</h3><p>{step.copy}</p>
        <Button variant="ghost" size="sm" disabled={step.disabled} onClick={step.run}>{step.action}<span aria-hidden="true">↗</span></Button>
      </article>)}
    </section>

    <section className="monitor-metrics demo-metrics" aria-label="Số liệu hiện tại">
      <div><span>Workspace</span><strong>{data.overview ? workspaces.length : "—"}</strong><small>Không gian mã nguồn độc lập</small></div>
      <div><span>Sandbox đang chạy</span><strong>{data.sandboxes ? sessions.filter(s => s.state === "RUNNING").length : "—"}</strong><small>{data.sandboxes ? `Provider ${data.sandboxes.provider}` : "Đang đọc provider"}</small></div>
      <div><span>File trong kho</span><strong>{data.overview ? fileCount : "—"}</strong><small>Tổng trên các workspace</small></div>
      <div><span>Thao tác đã ghi nhận</span><strong>{data.activity?.total ?? "—"}</strong><small>Vòng đời, lệnh và đồng bộ</small></div>
    </section>

    <div className="demo-workspace-layout">
      <Card title="Workspace của bạn" actions={<Button size="sm" onClick={() => setCreateOpen(true)}><IconPlus />Tạo mới</Button>}>
        {!workspaces.length ? <div className="monitor-empty"><IconFolder size={32} /><strong>{data.overview ? "Sẵn sàng cho lần chạy đầu tiên" : "Đang đọc danh sách workspace…"}</strong>
          <p>Tạo workspace, thêm mã nguồn rồi mở phiên sandbox. Các bước sẽ được ghi lại ở màn Giám sát.</p>
          <Button variant="primary" onClick={() => setCreateOpen(true)}>Tạo workspace</Button></div>
          : <div className="monitor-table-wrap"><table className="table demo-workspace-table"><thead><tr>
            <th>Workspace</th><th>Dữ liệu</th><th>Trạng thái</th><th><span className="sr-only">Thao tác</span></th>
          </tr></thead><tbody>{workspaces.map(workspace => {
            const session = sessions.find(s => s.session_id === workspace.session_id) ?? sessions.find(s => s.workspace_id === workspace.id);
            return <tr key={workspace.id} className={selected?.id === workspace.id ? "demo-workspace-selected" : ""}>
              <td><label className="demo-workspace-choice"><input type="radio" name="demo-workspace-choice" checked={selected?.id === workspace.id} onChange={() => selectWorkspace(workspace.id)} />
                <span><strong>{names[workspace.id] || workspace.name || `Workspace ${shortId(workspace.id)}`}</strong><span className="monitor-id mono">{workspace.id}</span></span></label></td>
              <td><strong>{workspace.file_count ?? 0} file</strong><span className="monitor-id">{formatBytes(workspace.used_bytes ?? 0)} · rev {workspace.revision ?? 0}</span></td>
              <td>{session ? <StateBadge state={session.drift ? "DRIFT" : session.state} /> : <Badge tone="gray">Chưa có phiên</Badge>}</td>
              <td><Button size="sm" onClick={() => onOpenWorkspace(workspace.id)}>Mở file</Button></td>
            </tr>;
          })}</tbody></table></div>}
      </Card>
      <Card title="Vừa diễn ra" className="demo-recent" actions={<Button variant="ghost" size="sm" onClick={() => onOpenMonitoring()}>Xem tất cả</Button>}>
        <ActivityList events={(data.activity?.events ?? []).slice(0, 5)} compact />
      </Card>
    </div>
    <CreateWorkspaceModal open={createOpen} onClose={() => setCreateOpen(false)} onToast={push}
      onCreated={async workspaceId => { selectWorkspace(workspaceId); await data.refresh(true); }} />
    <PrepareDemoModal open={demoOpen} onClose={() => setDemoOpen(false)} onPrepared={async workspaceId => {
      selectWorkspace(workspaceId); await data.refresh(true); push("Demo Python đã sẵn sàng. Mở kho file hoặc phiên thực thi để bắt đầu.", "success");
    }} />
    <ToastStack toasts={toasts} />
  </div>;
}

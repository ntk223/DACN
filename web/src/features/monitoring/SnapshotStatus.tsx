import { Button } from "@/components/Button";
import { IconRefresh, IconWarn } from "@/components/icons";
import { clockTime } from "./useSystemSnapshot";

export function SnapshotStatus({ errors, updatedAt, auto, refreshing, onRefresh, onToggle }: {
  errors: string[];
  updatedAt: number | null;
  auto: boolean;
  refreshing: boolean;
  onRefresh: () => void;
  onToggle: () => void;
}) {
  return <>
    <div className="snapshot-toolbar">
      <span className={`snapshot-indicator${errors.length ? " is-stale" : auto && updatedAt ? " is-live" : ""}`}>
        <span className="status-dot" />
        {errors.length ? "Dữ liệu chưa đầy đủ" : !updatedAt && refreshing ? "Đang kết nối dữ liệu" : auto ? "Tự làm mới mỗi 3 giây" : "Đã tắt tự làm mới"}
      </span>
      <span className="snapshot-time">{updatedAt ? `Đồng bộ lúc ${clockTime(updatedAt)}` : "Đang kết nối dữ liệu…"}</span>
      <div className="snapshot-actions">
        <Button size="sm" aria-pressed={!auto} onClick={onToggle}>{auto ? "Tạm dừng cập nhật" : "Tiếp tục cập nhật"}</Button>
        <Button size="sm" className="btn-icon" title="Làm mới dữ liệu ngay" aria-label="Làm mới dữ liệu ngay"
          loading={refreshing} onClick={onRefresh}><IconRefresh /></Button>
      </div>
    </div>
    {errors.length > 0 && <div className="monitor-alert" role="alert"><IconWarn />
      <div><strong>Một phần dữ liệu chưa kết nối được</strong>
        <p>{errors.join(" · ")}</p><p>Các số liệu cũ được giữ để đối chiếu. Bấm làm mới khi kết nối hoạt động trở lại.</p>
      </div></div>}
  </>;
}

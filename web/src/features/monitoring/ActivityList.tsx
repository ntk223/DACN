import { Badge } from "@/components/Badge";
import { IconCheckCircle, IconClock, IconErrorCircle } from "@/components/icons";
import { activityLabel, activityTone, clockTime, shortId, type ActivityEvent } from "./useSystemSnapshot";

export function ActivityList({ events, selectedId, onSelect, compact = false }: {
  events: ActivityEvent[];
  selectedId?: string;
  onSelect?: (event: ActivityEvent) => void;
  compact?: boolean;
}) {
  if (!events.length) return <div className="monitor-empty"><IconClock size={28} />
    <strong>Chưa có hoạt động phù hợp</strong>
    <p>Tạo workspace hoặc chạy một lệnh để bắt đầu theo dõi. Nếu đang lọc, hãy thử bỏ bộ lọc.</p>
  </div>;
  return <ol className={compact ? "activity-list activity-list--compact" : "activity-list"}>
    {events.map(event => {
      const statusIcon = event.status === "failed" ? <IconErrorCircle />
        : event.status === "running" ? <IconClock /> : <IconCheckCircle />;
      const content = <>
        <span className={`activity-symbol activity-symbol--${event.status}`}>{statusIcon}</span>
        <span className="activity-copy"><strong>{event.label}</strong>
          <span>{event.workspace_name || `Workspace ${shortId(event.workspace_id)}`}</span>
          {!compact && <span className="activity-summary">{event.summary}</span>}
        </span>
        <span className="activity-result"><time dateTime={event.created_at} title={new Date(event.created_at).toLocaleString("vi-VN")}>
          {clockTime(event.created_at)}</time>
          <Badge tone={activityTone(event)}>{activityLabel(event)}</Badge>
        </span>
      </>;
      return <li key={event.id}>{onSelect ? <button type="button"
        className={`activity-row${event.id === selectedId ? " is-selected" : ""}`}
        aria-pressed={event.id === selectedId} onClick={() => onSelect(event)}>{content}</button>
        : <div className="activity-row">{content}</div>}</li>;
    })}
  </ol>;
}

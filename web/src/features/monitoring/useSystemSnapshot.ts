import { useCallback, useEffect, useRef, useState } from "react";

import type { OverviewResponse } from "@/features/overview/types";
import type { Overview } from "@/features/sandbox/types";
import { get } from "@/lib/api";

export interface ActivityEvent {
  id: string;
  kind: string;
  label: string;
  status: "running" | "success" | "failed";
  recorded_status: string;
  created_at: string;
  workspace_id: string;
  workspace_name: string | null;
  session_id: string | null;
  sandbox_id: string | null;
  summary: string;
  exit_code: number | null;
  timed_out: boolean;
  duration_ms: number | null;
  error_code: string | null;
}

export interface ActivitySnapshot {
  events: ActivityEvent[];
  workspace_names: Record<string, string>;
  total: number;
  limit: number;
  counts: Record<"running" | "success" | "failed", number>;
  updated_at: string;
}

/** Preserve last good data on partial outages, avoid overlapping polls and cancel on navigation. */
export function useSystemSnapshot(auto = true) {
  const [overview, setOverview] = useState<OverviewResponse | null>(null);
  const [sandboxes, setSandboxes] = useState<Overview | null>(null);
  const [activity, setActivity] = useState<ActivitySnapshot | null>(null);
  const [errors, setErrors] = useState<string[]>([]);
  const [refreshing, setRefreshing] = useState(false);
  const [updatedAt, setUpdatedAt] = useState<number | null>(null);
  const request = useRef<AbortController | null>(null);

  const refresh = useCallback(async (force = false) => {
    if (request.current && !request.current.signal.aborted) {
      if (!force) return;
      request.current.abort();
    }
    const controller = new AbortController();
    request.current = controller;
    let timedOut = false;
    const timeout = window.setTimeout(() => { timedOut = true; controller.abort(); }, 10000);
    setRefreshing(true);
    try {
      const options = { signal: controller.signal };
      const results = await Promise.allSettled([
        get<OverviewResponse>("/admin/api/overview", options),
        get<Overview>("/admin/api/sandboxes", options),
        get<ActivitySnapshot>("/admin/api/activity", options),
      ]);
      if (request.current !== controller) return;
      const [workspaces, runtime, operations] = results;
      if (workspaces.status === "fulfilled") setOverview(workspaces.value);
      if (runtime.status === "fulfilled") setSandboxes(runtime.value);
      if (operations.status === "fulfilled") setActivity(operations.value);
      const labels = ["Kho file", "Sandbox", "Nhật ký"];
      const failures = results.flatMap((result, i) => result.status === "rejected"
        ? [`${labels[i]}: ${timedOut ? "Đã quá thời gian chờ 10 giây" : result.reason instanceof Error ? result.reason.message : "Không kết nối được"}`] : []);
      setErrors(failures);
      if (failures.length === 0) setUpdatedAt(Date.now());
    } finally {
      window.clearTimeout(timeout);
      if (request.current === controller) { request.current = null; setRefreshing(false); }
    }
  }, []);

  useEffect(() => {
    void refresh();
    return () => { request.current?.abort(); request.current = null; };
  }, [refresh]);

  useEffect(() => {
    if (!auto) return;
    const timer = window.setInterval(() => {
      if (!document.hidden) void refresh();
    }, 3000);
    return () => window.clearInterval(timer);
  }, [auto, refresh]);

  return { overview, sandboxes, activity, errors, updatedAt, refreshing, refresh };
}

export const activityTone = (event: ActivityEvent) => event.status === "failed" ? "red"
  : event.status === "running" ? "default" : "green";
export const activityLabel = (event: ActivityEvent) => event.status === "failed" ? "Không thành công"
  : event.status === "running" ? "Đang xử lý" : "Hoàn tất";
export const shortId = (value: string) => value.slice(0, 8);
export const clockTime = (value: string | number) => new Date(value).toLocaleTimeString("vi-VN", {
  hour: "2-digit", minute: "2-digit", second: "2-digit",
});

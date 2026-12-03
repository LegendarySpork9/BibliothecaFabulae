import client from "./client";

export interface SystemLog {
  id: number;
  log_level: string;
  source_site: string | null;
  event_type: string;
  message: string;
  details: string | null;
  created_at: string | null;
}

export interface SystemLogListResponse {
  items: SystemLog[];
  total: number;
}

export async function getSystemLogs(params?: {
  log_level?: string;
  source_site?: string;
  event_type?: string;
  search?: string;
  limit?: number;
  offset?: number;
}): Promise<SystemLogListResponse> {
  const response = await client.get("/system-logs", { params });

  return response.data;
}

export async function purgeSystemLogs(
  retentionDays: number
): Promise<{ purged: number }> {
  const response = await client.delete("/system-logs/purge", {
    data: { retention_days: retentionDays },
  });

  return response.data;
}

export async function getLogStats(): Promise<{
  by_level: Record<string, number>;
  by_event_type: Record<string, number>;
}> {
  const response = await client.get("/system-logs/stats");

  return response.data;
}

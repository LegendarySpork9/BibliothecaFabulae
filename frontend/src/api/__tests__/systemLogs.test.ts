import { describe, expect, it, vi } from "vitest";

vi.mock("../client", () => ({
  default: { get: vi.fn(), post: vi.fn(), delete: vi.fn() },
}));

import client from "../client";
import {
  getLogStats,
  getSystemLogs,
  purgeSystemLogs,
} from "../systemLogs";

describe("systemLogs API", () => {
  it("getSystemLogs calls GET /system-logs with no params", async () => {
    vi.mocked(client.get).mockResolvedValueOnce({
      data: { items: [], total: 0 },
    });

    const result = await getSystemLogs();

    expect(client.get).toHaveBeenCalledWith("/system-logs", {
      params: undefined,
    });
    expect(result).toEqual({ items: [], total: 0 });
  });

  it("getSystemLogs calls GET /system-logs with filter params", async () => {
    vi.mocked(client.get).mockResolvedValueOnce({
      data: { items: [], total: 0 },
    });

    const params = {
      log_level: "ERROR",
      event_type: "import",
      search: "timeout",
      limit: 25,
      offset: 0,
    };
    await getSystemLogs(params);

    expect(client.get).toHaveBeenCalledWith("/system-logs", { params });
  });

  it("purgeSystemLogs calls DELETE /system-logs/purge with retention_days in data", async () => {
    vi.mocked(client.delete).mockResolvedValueOnce({
      data: { purged: 100 },
    });

    const result = await purgeSystemLogs(30);

    expect(client.delete).toHaveBeenCalledWith("/system-logs/purge", {
      data: { retention_days: 30 },
    });
    expect(result).toEqual({ purged: 100 });
  });

  it("getLogStats calls GET /system-logs/stats", async () => {
    const stats = {
      by_level: { ERROR: 5, INFO: 100 },
      by_event_type: { import: 50, download: 55 },
    };
    vi.mocked(client.get).mockResolvedValueOnce({ data: stats });

    const result = await getLogStats();

    expect(client.get).toHaveBeenCalledWith("/system-logs/stats");
    expect(result).toEqual(stats);
  });
});

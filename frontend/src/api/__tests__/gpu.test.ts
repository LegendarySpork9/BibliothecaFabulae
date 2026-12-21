import { describe, expect, it, vi } from "vitest";

vi.mock("../client", () => ({
  default: { get: vi.fn(), post: vi.fn(), patch: vi.fn() },
}));

import client from "../client";
import {
  checkGPUHealth,
  getGPUConfig,
  getGPUQueue,
  processGPUQueue,
  updateGPUConfig,
} from "../gpu";

describe("gpu API", () => {
  it("getGPUConfig calls GET /gpu/config", async () => {
    const config = { mode: "local", worker_url: null };

    vi.mocked(client.get).mockResolvedValueOnce({ data: config });

    const result = await getGPUConfig();

    expect(client.get).toHaveBeenCalledWith("/gpu/config");
    expect(result).toEqual(config);
  });

  it("updateGPUConfig calls PATCH /gpu/config with data", async () => {
    const data = { mode: "remote", worker_url: "http://worker:8000" };
    const updated = { ...data, api_key: null };

    vi.mocked(client.patch).mockResolvedValueOnce({ data: updated });

    const result = await updateGPUConfig(data);

    expect(client.patch).toHaveBeenCalledWith("/gpu/config", data);
    expect(result).toEqual(updated);
  });

  it("checkGPUHealth calls POST /gpu/health-check", async () => {
    const health = { status: "ok", gpu_name: "RTX 3090" };

    vi.mocked(client.post).mockResolvedValueOnce({ data: health });

    const result = await checkGPUHealth();

    expect(client.post).toHaveBeenCalledWith("/gpu/health-check");
    expect(result).toEqual(health);
  });

  it("getGPUQueue calls GET /gpu/queue", async () => {
    const queue = [{ id: 1, status: "pending" }];

    vi.mocked(client.get).mockResolvedValueOnce({ data: queue });

    const result = await getGPUQueue();

    expect(client.get).toHaveBeenCalledWith("/gpu/queue");
    expect(result).toEqual(queue);
  });

  it("processGPUQueue calls POST /gpu/queue/process", async () => {
    const response = { message: "Processing", pending_count: 3 };

    vi.mocked(client.post).mockResolvedValueOnce({ data: response });

    const result = await processGPUQueue();

    expect(client.post).toHaveBeenCalledWith("/gpu/queue/process");
    expect(result).toEqual(response);
  });
});

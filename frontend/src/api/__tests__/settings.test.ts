import { describe, expect, it, vi } from "vitest";

vi.mock("../client", () => ({
  default: {
    get: vi.fn(),
    post: vi.fn(),
    patch: vi.fn(),
    put: vi.fn(),
    delete: vi.fn(),
  },
}));

import client from "../client";
import {
  getSettings,
  updateGraphApi,
  updateSmtp,
  testGraphApi,
  testSmtp,
  updateBackup,
  updateRememberDevice,
  updateStoragePath,
  updateTheme,
} from "../settings";

describe("settings API", () => {
  it("getSettings calls GET /settings", async () => {
    const data = { storage_path: "/data", theme: "dark" };
    vi.mocked(client.get).mockResolvedValueOnce({ data });

    const result = await getSettings();
    expect(client.get).toHaveBeenCalledWith("/settings");
    expect(result).toEqual(data);
  });

  it("updateStoragePath calls PATCH /settings/storage", async () => {
    const data = { storage_path: "/new" };
    vi.mocked(client.patch).mockResolvedValueOnce({ data });

    const result = await updateStoragePath("/new");
    expect(client.patch).toHaveBeenCalledWith("/settings/storage", { storage_path: "/new" });
    expect(result).toEqual(data);
  });

  it("updateTheme calls PATCH /settings/theme", async () => {
    const data = { theme: "light" };
    vi.mocked(client.patch).mockResolvedValueOnce({ data });

    const result = await updateTheme("light");
    expect(client.patch).toHaveBeenCalledWith("/settings/theme", { theme: "light" });
    expect(result).toEqual(data);
  });

  it("updateSmtp calls PATCH /settings/smtp", async () => {
    const input = {
      smtp_host: "smtp.example.com",
      smtp_port: 587,
      smtp_username: "user",
      smtp_password: "pass",
      smtp_use_tls: true,
      smtp_from_address: "from@example.com",
      smtp_to_address: "to@example.com",
    };
    vi.mocked(client.patch).mockResolvedValueOnce({ data: { configured: true } });

    const result = await updateSmtp(input);
    expect(client.patch).toHaveBeenCalledWith("/settings/smtp", input);
    expect(result).toEqual({ configured: true });
  });

  it("testSmtp calls POST /settings/smtp/test", async () => {
    const data = { success: true, message: "Connection successful" };
    vi.mocked(client.post).mockResolvedValueOnce({ data });

    const result = await testSmtp();
    expect(client.post).toHaveBeenCalledWith("/settings/smtp/test");
    expect(result).toEqual(data);
  });

  it("updateGraphApi calls PATCH /settings/graph-api", async () => {
    const input = {
      graph_tenant_id: "tenant-123",
      graph_client_id: "client-456",
      graph_client_secret: "secret",
      graph_sender_address: "sender@example.com",
    };
    vi.mocked(client.patch).mockResolvedValueOnce({ data: { configured: true } });

    const result = await updateGraphApi(input);
    expect(client.patch).toHaveBeenCalledWith("/settings/graph-api", input);
    expect(result).toEqual({ configured: true });
  });

  it("updateGraphApi omits secret when not provided", async () => {
    const input = {
      graph_tenant_id: "tenant-123",
      graph_client_id: "client-456",
      graph_sender_address: "sender@example.com",
    };
    vi.mocked(client.patch).mockResolvedValueOnce({ data: { configured: true } });

    const result = await updateGraphApi(input);
    expect(client.patch).toHaveBeenCalledWith("/settings/graph-api", input);
    expect(result).toEqual({ configured: true });
  });

  it("testGraphApi calls POST /settings/graph-api/test", async () => {
    const data = { success: true, message: "Token acquired successfully" };
    vi.mocked(client.post).mockResolvedValueOnce({ data });

    const result = await testGraphApi();
    expect(client.post).toHaveBeenCalledWith("/settings/graph-api/test");
    expect(result).toEqual(data);
  });

  it("updateBackup calls PATCH /settings/backup", async () => {
    const input = { backup_location: "/backups", backup_schedule: "daily" };
    vi.mocked(client.patch).mockResolvedValueOnce({ data: input });

    const result = await updateBackup(input);
    expect(client.patch).toHaveBeenCalledWith("/settings/backup", input);
    expect(result).toEqual(input);
  });

  it("updateRememberDevice calls PATCH /settings/remember-device", async () => {
    vi.mocked(client.patch).mockResolvedValueOnce({ data: { remember_device_days: 14 } });

    const result = await updateRememberDevice(14);
    expect(client.patch).toHaveBeenCalledWith("/settings/remember-device", { days: 14 });
    expect(result).toEqual({ remember_device_days: 14 });
  });
});

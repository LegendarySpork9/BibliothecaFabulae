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
  addTrackedTag,
  archiveDiscovery,
  bulkArchive,
  bulkDismiss,
  deleteTrackedTag,
  dismissDiscovery,
  getDiscoveries,
  getDiscoveryStats,
  getPollStatus,
  getScannerConfig,
  getScannerConfigSnippet,
  getScannerSites,
  getTrackedTags,
  triggerPoll,
  updateScannerConfig,
  updateTrackedTag,
} from "../scanner";

describe("scanner API", () => {
  it("getScannerConfig calls GET /scanner/config", async () => {
    const data = { config_path: "/path", config_exists: true, storage_mode: "sqlite", sqlite_path: "/db" };
    vi.mocked(client.get).mockResolvedValueOnce({ data });

    const result = await getScannerConfig();
    expect(client.get).toHaveBeenCalledWith("/scanner/config");
    expect(result).toEqual(data);
  });

  it("updateScannerConfig calls PATCH /scanner/config", async () => {
    const data = { config_path: "/new/path", config_exists: false, storage_mode: null, sqlite_path: null };
    vi.mocked(client.patch).mockResolvedValueOnce({ data });

    const result = await updateScannerConfig("/new/path");
    expect(client.patch).toHaveBeenCalledWith("/scanner/config", { scanner_config_path: "/new/path" });
    expect(result).toEqual(data);
  });

  it("getScannerConfigSnippet calls GET /scanner/config/snippet", async () => {
    const data = { snippet: {}, snippet_json: "{}", db_path: "/db" };
    vi.mocked(client.get).mockResolvedValueOnce({ data });

    const result = await getScannerConfigSnippet();
    expect(client.get).toHaveBeenCalledWith("/scanner/config/snippet");
    expect(result).toEqual(data);
  });

  it("getScannerSites calls GET /scanner/sites", async () => {
    const sites = [{ key: "ao3", name: "AO3", tier: 1, tier_label: "Stable", tag_format: "A/B", tag_help: "" }];
    vi.mocked(client.get).mockResolvedValueOnce({ data: sites });

    const result = await getScannerSites();
    expect(client.get).toHaveBeenCalledWith("/scanner/sites");
    expect(result).toEqual(sites);
  });

  it("getTrackedTags calls GET /scanner/tags", async () => {
    const tags = [{ index: 0, site: "ao3", tag: "A/B", track_from: "", display_name: "" }];
    vi.mocked(client.get).mockResolvedValueOnce({ data: tags });

    const result = await getTrackedTags();
    expect(client.get).toHaveBeenCalledWith("/scanner/tags");
    expect(result).toEqual(tags);
  });

  it("addTrackedTag calls POST /scanner/tags", async () => {
    const tag = { index: 0, site: "ao3", tag: "X/Y", track_from: "2026-01-01", display_name: "" };
    vi.mocked(client.post).mockResolvedValueOnce({ data: tag });

    const input = { site: "ao3", tag: "X/Y", track_from: "2026-01-01" };
    const result = await addTrackedTag(input);
    expect(client.post).toHaveBeenCalledWith("/scanner/tags", input);
    expect(result).toEqual(tag);
  });

  it("updateTrackedTag calls PUT /scanner/tags/:index", async () => {
    const updated = { index: 0, site: "ao3", tag: "A/B", track_from: "2025-01-01", display_name: "" };
    vi.mocked(client.put).mockResolvedValueOnce({ data: updated });

    const result = await updateTrackedTag(0, { track_from: "2025-01-01" });
    expect(client.put).toHaveBeenCalledWith("/scanner/tags/0", { track_from: "2025-01-01" });
    expect(result).toEqual(updated);
  });

  it("deleteTrackedTag calls DELETE /scanner/tags/:index", async () => {
    vi.mocked(client.delete).mockResolvedValueOnce({});

    await deleteTrackedTag(0);
    expect(client.delete).toHaveBeenCalledWith("/scanner/tags/0");
  });

  it("getDiscoveries calls GET /scanner/discoveries with params", async () => {
    const data = { items: [], total: 0 };
    vi.mocked(client.get).mockResolvedValueOnce({ data });

    const params = { tag: "ao3:A/B", show_archived: true, limit: 10, offset: 0 };
    const result = await getDiscoveries(params);
    expect(client.get).toHaveBeenCalledWith("/scanner/discoveries", { params });
    expect(result).toEqual(data);
  });

  it("archiveDiscovery calls POST /scanner/discoveries/:id/archive", async () => {
    const data = { discovery_id: 1, fic_id: 10, title: "Test" };
    vi.mocked(client.post).mockResolvedValueOnce({ data });

    const result = await archiveDiscovery(1);
    expect(client.post).toHaveBeenCalledWith("/scanner/discoveries/1/archive");
    expect(result).toEqual(data);
  });

  it("dismissDiscovery calls POST /scanner/discoveries/:id/dismiss", async () => {
    vi.mocked(client.post).mockResolvedValueOnce({});

    await dismissDiscovery(1);
    expect(client.post).toHaveBeenCalledWith("/scanner/discoveries/1/dismiss");
  });

  it("bulkArchive calls POST /scanner/discoveries/bulk-archive", async () => {
    const data = { archived: 2, errors: [] };
    vi.mocked(client.post).mockResolvedValueOnce({ data });

    const result = await bulkArchive([1, 2]);
    expect(client.post).toHaveBeenCalledWith("/scanner/discoveries/bulk-archive", { ids: [1, 2] });
    expect(result).toEqual(data);
  });

  it("bulkDismiss calls POST /scanner/discoveries/bulk-dismiss", async () => {
    const data = { dismissed: 2 };
    vi.mocked(client.post).mockResolvedValueOnce({ data });

    const result = await bulkDismiss([1, 2]);
    expect(client.post).toHaveBeenCalledWith("/scanner/discoveries/bulk-dismiss", { ids: [1, 2] });
    expect(result).toEqual(data);
  });

  it("getDiscoveryStats calls GET /scanner/discoveries/stats", async () => {
    const stats = [{ scanner_tag: "ao3:A/B", total: 5, pending: 1, archived: 2, dismissed: 1, new: 1 }];
    vi.mocked(client.get).mockResolvedValueOnce({ data: stats });

    const result = await getDiscoveryStats();
    expect(client.get).toHaveBeenCalledWith("/scanner/discoveries/stats");
    expect(result).toEqual(stats);
  });

  it("getPollStatus calls GET /scanner/poll/status", async () => {
    const data = { is_running: true };
    vi.mocked(client.get).mockResolvedValueOnce({ data });

    const result = await getPollStatus();
    expect(client.get).toHaveBeenCalledWith("/scanner/poll/status");
    expect(result).toEqual(data);
  });

  it("triggerPoll calls POST /scanner/poll", async () => {
    const data = { new_discoveries: 3, enriched: 2 };
    vi.mocked(client.post).mockResolvedValueOnce({ data });

    const result = await triggerPoll();
    expect(client.post).toHaveBeenCalledWith("/scanner/poll");
    expect(result).toEqual(data);
  });
});

import { describe, expect, it, vi } from "vitest";

vi.mock("../client", () => ({
  default: { get: vi.fn(), post: vi.fn() },
}));

import client from "../client";
import {
  approveGameVoice,
  approveGameVoiceBatch,
  cleanupGameExtracts,
  getGameVoiceSources,
  getScanProgress,
  previewGameVoice,
  scanGameDirectory,
  searchGameClips,
} from "../gameVoices";

describe("gameVoices API", () => {
  it("scanGameDirectory calls POST /game-voices/scan with directory", async () => {
    const scanResult = { total_clips: 42, sources: [{ name: "Skyrim", clip_count: 42, type: "fuz" }] };

    vi.mocked(client.post).mockResolvedValueOnce({ data: scanResult });

    const result = await scanGameDirectory("C:\\Games\\Skyrim");

    expect(client.post).toHaveBeenCalledWith("/game-voices/scan", {
      directory: "C:\\Games\\Skyrim",
    });
    expect(result).toEqual(scanResult);
  });

  it("getScanProgress calls GET /game-voices/scan/progress", async () => {
    const progress = {
      in_progress: true,
      current: "scanning",
      containers_done: 5,
      containers_total: 10,
      clips_found: 25,
    };

    vi.mocked(client.get).mockResolvedValueOnce({ data: progress });

    const result = await getScanProgress();

    expect(client.get).toHaveBeenCalledWith("/game-voices/scan/progress");
    expect(result).toEqual(progress);
  });

  it("getGameVoiceSources calls GET /game-voices/sources", async () => {
    const sources = {
      sources: [{ name: "Skyrim", clip_count: 42, type: "fuz" }],
      total_clips: 42,
    };

    vi.mocked(client.get).mockResolvedValueOnce({ data: sources });

    const result = await getGameVoiceSources();

    expect(client.get).toHaveBeenCalledWith("/game-voices/sources");
    expect(result).toEqual(sources);
  });

  it("searchGameClips calls GET /game-voices/search with params", async () => {
    const searchResult = {
      total: 10,
      page: 1,
      page_size: 20,
      total_pages: 1,
      clips: [{ index: 0, path: "/clip.wav", filename: "clip.wav", relative_path: "clip.wav", parent_folder: "/", duration_seconds: 2.5, source: "Skyrim" }],
    };

    const params = { q: "dragon", source: "Skyrim", page: 1, page_size: 20 };

    vi.mocked(client.get).mockResolvedValueOnce({ data: searchResult });

    const result = await searchGameClips(params);

    expect(client.get).toHaveBeenCalledWith("/game-voices/search", { params });
    expect(result).toEqual(searchResult);
  });

  it("cleanupGameExtracts calls POST /game-voices/cleanup", async () => {
    vi.mocked(client.post).mockResolvedValueOnce({ data: null });

    await cleanupGameExtracts();

    expect(client.post).toHaveBeenCalledWith("/game-voices/cleanup");
  });

  it("previewGameVoice calls GET /game-voices/preview/:index with responseType blob", async () => {
    const blob = new Blob(["audio"], { type: "audio/wav" });

    vi.mocked(client.get).mockResolvedValueOnce({ data: blob });

    const result = await previewGameVoice(3);

    expect(client.get).toHaveBeenCalledWith("/game-voices/preview/3", {
      responseType: "blob",
    });
    expect(result).toBe(blob);
  });

  it("approveGameVoice calls POST /game-voices/approve with body", async () => {
    vi.mocked(client.post).mockResolvedValueOnce({ data: null });

    await approveGameVoice(3, "Dragon Voice", 5);

    expect(client.post).toHaveBeenCalledWith("/game-voices/approve", {
      index: 3,
      name: "Dragon Voice",
      existing_profile_id: 5,
    });
  });

  it("approveGameVoice sends null when no existingProfileId", async () => {
    vi.mocked(client.post).mockResolvedValueOnce({ data: null });

    await approveGameVoice(3, "Dragon Voice");

    expect(client.post).toHaveBeenCalledWith("/game-voices/approve", {
      index: 3,
      name: "Dragon Voice",
      existing_profile_id: null,
    });
  });

  it("approveGameVoiceBatch calls POST /game-voices/approve-batch with body", async () => {
    const response = { profile_id: 1, clips_added: 3 };

    vi.mocked(client.post).mockResolvedValueOnce({ data: response });

    const result = await approveGameVoiceBatch([0, 1, 2], "Batch Voice", 5);

    expect(client.post).toHaveBeenCalledWith("/game-voices/approve-batch", {
      indices: [0, 1, 2],
      name: "Batch Voice",
      existing_profile_id: 5,
    });
    expect(result).toEqual(response);
  });

  it("approveGameVoiceBatch sends null when no existingProfileId", async () => {
    const response = { profile_id: 2, clips_added: 2 };

    vi.mocked(client.post).mockResolvedValueOnce({ data: response });

    const result = await approveGameVoiceBatch([0, 1], "New Voice");

    expect(client.post).toHaveBeenCalledWith("/game-voices/approve-batch", {
      indices: [0, 1],
      name: "New Voice",
      existing_profile_id: null,
    });
    expect(result).toEqual(response);
  });
});

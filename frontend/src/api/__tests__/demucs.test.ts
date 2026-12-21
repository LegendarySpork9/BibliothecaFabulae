import { describe, expect, it, vi } from "vitest";

vi.mock("../client", () => ({
  default: { get: vi.fn(), post: vi.fn() },
}));

import client from "../client";
import {
  approveIsolatedClip,
  isolateVocals,
  previewClip,
  searchClips,
} from "../demucs";

describe("demucs API", () => {
  it("searchClips calls POST /demucs/search with body", async () => {
    const clips = [{ path: "/audio/clip.wav", filename: "clip.wav", duration_seconds: 3.5, sample_rate: 44100 }];

    vi.mocked(client.post).mockResolvedValueOnce({ data: clips });

    const result = await searchClips("clip", ["/audio"]);

    expect(client.post).toHaveBeenCalledWith("/demucs/search", {
      query: "clip",
      search_paths: ["/audio"],
    });
    expect(result).toEqual(clips);
  });

  it("searchClips defaults searchPaths to empty array", async () => {
    vi.mocked(client.post).mockResolvedValueOnce({ data: [] });

    await searchClips("test");

    expect(client.post).toHaveBeenCalledWith("/demucs/search", {
      query: "test",
      search_paths: [],
    });
  });

  it("previewClip calls GET /demucs/preview with params and responseType blob", async () => {
    const blob = new Blob(["audio"], { type: "audio/wav" });

    vi.mocked(client.get).mockResolvedValueOnce({ data: blob });

    const result = await previewClip("/audio/clip.wav");

    expect(client.get).toHaveBeenCalledWith("/demucs/preview", {
      params: { path: "/audio/clip.wav" },
      responseType: "blob",
    });
    expect(result).toBe(blob);
  });

  it("isolateVocals calls POST /demucs/isolate with body", async () => {
    const response = { job_id: "abc-123", status: "queued" };

    vi.mocked(client.post).mockResolvedValueOnce({ data: response });

    const result = await isolateVocals("/audio/clip.wav");

    expect(client.post).toHaveBeenCalledWith("/demucs/isolate", {
      file_path: "/audio/clip.wav",
    });
    expect(result).toEqual(response);
  });

  it("approveIsolatedClip calls POST /demucs/approve with body", async () => {
    vi.mocked(client.post).mockResolvedValueOnce({ data: null });

    await approveIsolatedClip("abc-123", "My Voice", 5);

    expect(client.post).toHaveBeenCalledWith("/demucs/approve", {
      job_id: "abc-123",
      name: "My Voice",
      existing_profile_id: 5,
    });
  });

  it("approveIsolatedClip sends null when no existingProfileId", async () => {
    vi.mocked(client.post).mockResolvedValueOnce({ data: null });

    await approveIsolatedClip("abc-123", "New Voice");

    expect(client.post).toHaveBeenCalledWith("/demucs/approve", {
      job_id: "abc-123",
      name: "New Voice",
      existing_profile_id: null,
    });
  });
});

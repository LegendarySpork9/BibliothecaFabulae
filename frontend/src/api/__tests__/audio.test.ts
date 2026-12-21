import { describe, expect, it, vi } from "vitest";

vi.mock("../client", () => ({
  default: { get: vi.fn(), post: vi.fn(), patch: vi.fn(), delete: vi.fn() },
}));

import client from "../client";
import {
  clearAllAudioCache,
  deleteChapterAudio,
  deleteFicAudio,
  getAudioCacheSummary,
  getAudioFileBlob,
  getAudioStorage,
  getCharacterReadiness,
  getChapterAudioCache,
  getJobStatus,
  getVoices,
  previewVoice,
  startGeneration,
  updateAudioStorage,
} from "../audio";

describe("audio API", () => {
  it("getVoices calls GET /audio/voices with no params", async () => {
    const voices = [{ ShortName: "en-US-GuyNeural" }];
    vi.mocked(client.get).mockResolvedValueOnce({ data: voices });

    const result = await getVoices();

    expect(client.get).toHaveBeenCalledWith("/audio/voices", {
      params: undefined,
    });
    expect(result).toEqual(voices);
  });

  it("getVoices calls GET /audio/voices with filter params", async () => {
    vi.mocked(client.get).mockResolvedValueOnce({ data: [] });

    const params = { locale: "en-US", gender: "Male", search: "guy" };
    await getVoices(params);

    expect(client.get).toHaveBeenCalledWith("/audio/voices", { params });
  });

  it("previewVoice calls GET /audio/voices/preview/:shortName with blob responseType", async () => {
    const blob = new Blob(["audio"]);
    vi.mocked(client.get).mockResolvedValueOnce({ data: blob });

    const result = await previewVoice("en-US-GuyNeural");

    expect(client.get).toHaveBeenCalledWith(
      "/audio/voices/preview/en-US-GuyNeural",
      { responseType: "blob" },
    );
    expect(result).toBe(blob);
  });

  it("startGeneration calls POST /audio/generate", async () => {
    const payload = {
      fic_id: 1,
      chapter_id: 2,
      voice_short_name: "en-US-GuyNeural",
    };
    vi.mocked(client.post).mockResolvedValueOnce({
      data: { job_id: 10, status: "queued" },
    });

    const result = await startGeneration(payload);

    expect(client.post).toHaveBeenCalledWith("/audio/generate", payload);
    expect(result).toEqual({ job_id: 10, status: "queued" });
  });

  it("getJobStatus calls GET /audio/jobs/:jobId", async () => {
    const job = { id: 10, status: "complete" };
    vi.mocked(client.get).mockResolvedValueOnce({ data: job });

    const result = await getJobStatus(10);

    expect(client.get).toHaveBeenCalledWith("/audio/jobs/10");
    expect(result).toEqual(job);
  });

  it("getChapterAudioCache calls GET /audio/cache/:ficId/:chapterId with default audioType", async () => {
    const cache = { cached: true, paragraph_count: 5 };
    vi.mocked(client.get).mockResolvedValueOnce({ data: cache });

    const result = await getChapterAudioCache(1, 2);

    expect(client.get).toHaveBeenCalledWith("/audio/cache/1/2", {
      params: { audio_type: "basic" },
    });
    expect(result).toEqual(cache);
  });

  it("getChapterAudioCache passes custom audioType", async () => {
    vi.mocked(client.get).mockResolvedValueOnce({ data: {} });

    await getChapterAudioCache(1, 2, "character");

    expect(client.get).toHaveBeenCalledWith("/audio/cache/1/2", {
      params: { audio_type: "character" },
    });
  });

  it("getAudioFileBlob calls GET /audio/file/:ficId/:chapterId/:paragraphIndex", async () => {
    const blob = new Blob(["audio-data"]);
    vi.mocked(client.get).mockResolvedValueOnce({ data: blob });

    const result = await getAudioFileBlob(1, 2, 3);

    expect(client.get).toHaveBeenCalledWith("/audio/file/1/2/3", {
      params: { audio_type: "basic" },
      responseType: "blob",
    });
    expect(result).toBe(blob);
  });

  it("getAudioFileBlob passes custom audioType", async () => {
    vi.mocked(client.get).mockResolvedValueOnce({ data: new Blob() });

    await getAudioFileBlob(1, 2, 3, "character");

    expect(client.get).toHaveBeenCalledWith("/audio/file/1/2/3", {
      params: { audio_type: "character" },
      responseType: "blob",
    });
  });

  it("deleteFicAudio calls DELETE /audio/cache/fic/:ficId with no audioType", async () => {
    vi.mocked(client.delete).mockResolvedValueOnce({ data: { deleted: 10 } });

    const result = await deleteFicAudio(1);

    expect(client.delete).toHaveBeenCalledWith("/audio/cache/fic/1", {
      params: undefined,
    });
    expect(result).toEqual({ deleted: 10 });
  });

  it("deleteFicAudio passes audioType param", async () => {
    vi.mocked(client.delete).mockResolvedValueOnce({ data: { deleted: 5 } });

    const result = await deleteFicAudio(1, "character");

    expect(client.delete).toHaveBeenCalledWith("/audio/cache/fic/1", {
      params: { audio_type: "character" },
    });
    expect(result).toEqual({ deleted: 5 });
  });

  it("deleteChapterAudio calls DELETE /audio/cache/:ficId/:chapterId", async () => {
    vi.mocked(client.delete).mockResolvedValueOnce({ data: null });

    await deleteChapterAudio(1, 2);

    expect(client.delete).toHaveBeenCalledWith("/audio/cache/1/2", {
      params: { audio_type: "basic" },
    });
  });

  it("deleteChapterAudio passes custom audioType", async () => {
    vi.mocked(client.delete).mockResolvedValueOnce({ data: null });

    await deleteChapterAudio(1, 2, "character");

    expect(client.delete).toHaveBeenCalledWith("/audio/cache/1/2", {
      params: { audio_type: "character" },
    });
  });

  it("getAudioStorage calls GET /audio/storage", async () => {
    const storage = { used_mb: 50, max_budget_mb: 500 };
    vi.mocked(client.get).mockResolvedValueOnce({ data: storage });

    const result = await getAudioStorage();

    expect(client.get).toHaveBeenCalledWith("/audio/storage");
    expect(result).toEqual(storage);
  });

  it("updateAudioStorage calls PATCH /audio/storage", async () => {
    vi.mocked(client.patch).mockResolvedValueOnce({ data: null });

    const config = { max_budget_mb: 1000 };
    await updateAudioStorage(config);

    expect(client.patch).toHaveBeenCalledWith("/audio/storage", config);
  });

  it("clearAllAudioCache calls DELETE /audio/cache", async () => {
    vi.mocked(client.delete).mockResolvedValueOnce({ data: { deleted: 42 } });

    const result = await clearAllAudioCache();

    expect(client.delete).toHaveBeenCalledWith("/audio/cache");
    expect(result).toEqual({ deleted: 42 });
  });

  it("getAudioCacheSummary calls GET /audio/cache/summary", async () => {
    const summary = [{ fic_id: 1, total_files: 10 }];
    vi.mocked(client.get).mockResolvedValueOnce({ data: summary });

    const result = await getAudioCacheSummary();

    expect(client.get).toHaveBeenCalledWith("/audio/cache/summary");
    expect(result).toEqual(summary);
  });

  it("getCharacterReadiness calls GET /audio/character-readiness/:ficId/:chapterId", async () => {
    const readiness = { ready: true, characters: [] };
    vi.mocked(client.get).mockResolvedValueOnce({ data: readiness });

    const result = await getCharacterReadiness(1, 2);

    expect(client.get).toHaveBeenCalledWith(
      "/audio/character-readiness/1/2",
    );
    expect(result).toEqual(readiness);
  });
});

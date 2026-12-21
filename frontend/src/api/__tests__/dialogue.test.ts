import { describe, expect, it, vi } from "vitest";

vi.mock("../client", () => ({
  default: { get: vi.fn(), post: vi.fn(), patch: vi.fn(), delete: vi.fn() },
}));

import client from "../client";
import {
  bulkUpdateAttributions,
  createSpeakerAlias,
  deleteSpeakerAlias,
  getChapterAttributions,
  getChapterNlpStatus,
  getSpeakerAliases,
  getUnresolvedSpeakers,
  getVoiceConfig,
  processChapterDialogue,
  processFicDialogue,
  updateAttribution,
  updateCharacterGender,
  updateVoiceConfig,
} from "../dialogue";

describe("dialogue API", () => {
  it("processChapterDialogue calls POST /dialogue/process/:chapterId with default force=false", async () => {
    const status = { chapter_id: 5, status: "complete" };
    vi.mocked(client.post).mockResolvedValueOnce({ data: status });

    const result = await processChapterDialogue(5);

    expect(client.post).toHaveBeenCalledWith(
      "/dialogue/process/5",
      null,
      { params: { force: false } },
    );
    expect(result).toEqual(status);
  });

  it("processChapterDialogue passes force=true", async () => {
    vi.mocked(client.post).mockResolvedValueOnce({ data: {} });

    await processChapterDialogue(5, true);

    expect(client.post).toHaveBeenCalledWith(
      "/dialogue/process/5",
      null,
      { params: { force: true } },
    );
  });

  it("processFicDialogue calls POST /dialogue/process/fic/:ficId", async () => {
    const result_data = {
      fic_id: 1,
      total_chapters: 10,
      processed: 10,
      failed: 0,
    };
    vi.mocked(client.post).mockResolvedValueOnce({ data: result_data });

    const result = await processFicDialogue(1);

    expect(client.post).toHaveBeenCalledWith(
      "/dialogue/process/fic/1",
      null,
      { params: { force: false } },
    );
    expect(result).toEqual(result_data);
  });

  it("processFicDialogue passes force=true", async () => {
    vi.mocked(client.post).mockResolvedValueOnce({ data: {} });

    await processFicDialogue(1, true);

    expect(client.post).toHaveBeenCalledWith(
      "/dialogue/process/fic/1",
      null,
      { params: { force: true } },
    );
  });

  it("getChapterAttributions calls GET /dialogue/attributions/:chapterId", async () => {
    const attributions = [
      { paragraph_index: 0, segment_type: "dialogue", speaker_name: "Alice" },
    ];
    vi.mocked(client.get).mockResolvedValueOnce({ data: attributions });

    const result = await getChapterAttributions(5);

    expect(client.get).toHaveBeenCalledWith("/dialogue/attributions/5");
    expect(result).toEqual(attributions);
  });

  it("updateAttribution calls PATCH /dialogue/attributions/:chapterId/:paragraphIndex", async () => {
    const data = { segment_type: "dialogue", speaker_name: "Bob" };
    const updated = { ...data, paragraph_index: 3 };
    vi.mocked(client.patch).mockResolvedValueOnce({ data: updated });

    const result = await updateAttribution(5, 3, data);

    expect(client.patch).toHaveBeenCalledWith(
      "/dialogue/attributions/5/3",
      data,
    );
    expect(result).toEqual(updated);
  });

  it("bulkUpdateAttributions calls PATCH /dialogue/attributions/:chapterId with updates array", async () => {
    const updates = [
      { paragraph_index: 0, segment_type: "narration" },
      { paragraph_index: 1, segment_type: "dialogue", speaker_name: "Alice" },
    ];
    vi.mocked(client.patch).mockResolvedValueOnce({ data: { updated: 2 } });

    const result = await bulkUpdateAttributions(5, updates);

    expect(client.patch).toHaveBeenCalledWith("/dialogue/attributions/5", {
      updates,
    });
    expect(result).toEqual({ updated: 2 });
  });

  it("getChapterNlpStatus calls GET /dialogue/status/:chapterId", async () => {
    const status = { chapter_id: 5, status: "complete" };
    vi.mocked(client.get).mockResolvedValueOnce({ data: status });

    const result = await getChapterNlpStatus(5);

    expect(client.get).toHaveBeenCalledWith("/dialogue/status/5");
    expect(result).toEqual(status);
  });

  it("getVoiceConfig calls GET /audio/voice-config when no ficId", async () => {
    const config = { narrator_voice: "en-US-GuyNeural" };
    vi.mocked(client.get).mockResolvedValueOnce({ data: config });

    const result = await getVoiceConfig();

    expect(client.get).toHaveBeenCalledWith("/audio/voice-config");
    expect(result).toEqual(config);
  });

  it("getVoiceConfig calls GET /audio/voice-config/:ficId when ficId provided", async () => {
    vi.mocked(client.get).mockResolvedValueOnce({ data: {} });

    await getVoiceConfig(42);

    expect(client.get).toHaveBeenCalledWith("/audio/voice-config/42");
  });

  it("updateVoiceConfig calls PATCH /audio/voice-config when no ficId", async () => {
    const data = { narrator_voice: "en-US-JennyNeural" };
    vi.mocked(client.patch).mockResolvedValueOnce({ data });

    const result = await updateVoiceConfig(data);

    expect(client.patch).toHaveBeenCalledWith("/audio/voice-config", data);
    expect(result).toEqual(data);
  });

  it("updateVoiceConfig calls PATCH /audio/voice-config/:ficId when ficId provided", async () => {
    const data = { male_voice: "en-US-GuyNeural" };
    vi.mocked(client.patch).mockResolvedValueOnce({ data });

    await updateVoiceConfig(data, 42);

    expect(client.patch).toHaveBeenCalledWith("/audio/voice-config/42", data);
  });

  it("getUnresolvedSpeakers calls GET /dialogue/unresolved-speakers/:chapterId", async () => {
    const speakers = ["Unknown Speaker", "???"];
    vi.mocked(client.get).mockResolvedValueOnce({ data: speakers });

    const result = await getUnresolvedSpeakers(5);

    expect(client.get).toHaveBeenCalledWith(
      "/dialogue/unresolved-speakers/5",
    );
    expect(result).toEqual(speakers);
  });

  it("getSpeakerAliases calls GET /dialogue/speaker-aliases", async () => {
    const aliases = [
      { id: 1, speaker_name: "Al", character_id: 10, character_name: "Alice" },
    ];
    vi.mocked(client.get).mockResolvedValueOnce({ data: aliases });

    const result = await getSpeakerAliases();

    expect(client.get).toHaveBeenCalledWith("/dialogue/speaker-aliases");
    expect(result).toEqual(aliases);
  });

  it("createSpeakerAlias calls POST /dialogue/speaker-aliases", async () => {
    vi.mocked(client.post).mockResolvedValueOnce({ data: null });

    await createSpeakerAlias("Al", 10);

    expect(client.post).toHaveBeenCalledWith("/dialogue/speaker-aliases", {
      speaker_name: "Al",
      character_id: 10,
    });
  });

  it("deleteSpeakerAlias calls DELETE /dialogue/speaker-aliases/:aliasId", async () => {
    vi.mocked(client.delete).mockResolvedValueOnce({ data: null });

    await deleteSpeakerAlias(1);

    expect(client.delete).toHaveBeenCalledWith("/dialogue/speaker-aliases/1");
  });

  it("updateCharacterGender calls PATCH /fics/characters/:characterId", async () => {
    const updated = { id: 10, name: "Alice", gender: "female" };
    vi.mocked(client.patch).mockResolvedValueOnce({ data: updated });

    const result = await updateCharacterGender(10, "female");

    expect(client.patch).toHaveBeenCalledWith("/fics/characters/10", {
      gender: "female",
    });
    expect(result).toEqual(updated);
  });

  it("updateCharacterGender passes null gender", async () => {
    vi.mocked(client.patch).mockResolvedValueOnce({
      data: { id: 10, name: "Alice", gender: null },
    });

    const result = await updateCharacterGender(10, null);

    expect(client.patch).toHaveBeenCalledWith("/fics/characters/10", {
      gender: null,
    });
    expect(result).toEqual({ id: 10, name: "Alice", gender: null });
  });
});

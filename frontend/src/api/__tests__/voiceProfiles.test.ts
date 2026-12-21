import { describe, expect, it, vi } from "vitest";

vi.mock("../client", () => ({
  default: { get: vi.fn(), post: vi.fn(), patch: vi.fn(), delete: vi.fn() },
}));

import client from "../client";
import {
  addClipToProfile,
  assignVoiceToCharacter,
  deleteVoiceProfile,
  getAllCharacterVoices,
  getClipAudioBlob,
  getFicCharacterVoices,
  getProfileClipBlob,
  getVoiceProfile,
  listVoiceProfiles,
  removeCharacterVoice,
  removeClipFromProfile,
  updateVoiceProfile,
  uploadVoiceProfile,
  validateClip,
} from "../voiceProfiles";

describe("voiceProfiles API", () => {
  it("listVoiceProfiles calls GET /voice-profiles", async () => {
    const profiles = [{ id: 1, name: "Narrator" }];

    vi.mocked(client.get).mockResolvedValueOnce({ data: profiles });

    const result = await listVoiceProfiles();

    expect(client.get).toHaveBeenCalledWith("/voice-profiles");
    expect(result).toEqual(profiles);
  });

  it("uploadVoiceProfile calls POST /voice-profiles/upload with FormData", async () => {
    const profile = { id: 1, name: "Narrator" };
    const file = new File(["audio"], "clip.wav", { type: "audio/wav" });

    vi.mocked(client.post).mockResolvedValueOnce({ data: profile });

    const result = await uploadVoiceProfile("Narrator", file);

    expect(client.post).toHaveBeenCalledWith(
      "/voice-profiles/upload",
      expect.any(FormData),
      { headers: { "Content-Type": "multipart/form-data" } },
    );
    expect(result).toEqual(profile);
  });

  it("getVoiceProfile calls GET /voice-profiles/:id", async () => {
    const profile = { id: 5, name: "Hero" };

    vi.mocked(client.get).mockResolvedValueOnce({ data: profile });

    const result = await getVoiceProfile(5);

    expect(client.get).toHaveBeenCalledWith("/voice-profiles/5");
    expect(result).toEqual(profile);
  });

  it("updateVoiceProfile calls PATCH /voice-profiles/:id with data", async () => {
    const data = { name: "Updated", temperature: 0.8 };
    const updated = { id: 5, ...data };

    vi.mocked(client.patch).mockResolvedValueOnce({ data: updated });

    const result = await updateVoiceProfile(5, data);

    expect(client.patch).toHaveBeenCalledWith("/voice-profiles/5", data);
    expect(result).toEqual(updated);
  });

  it("deleteVoiceProfile calls DELETE /voice-profiles/:id", async () => {
    vi.mocked(client.delete).mockResolvedValueOnce({ data: null });

    await deleteVoiceProfile(5);

    expect(client.delete).toHaveBeenCalledWith("/voice-profiles/5");
  });

  it("getProfileClipBlob calls GET /voice-profiles/:id/clip with responseType blob", async () => {
    const blob = new Blob(["audio"], { type: "audio/wav" });

    vi.mocked(client.get).mockResolvedValueOnce({ data: blob });

    const result = await getProfileClipBlob(5);

    expect(client.get).toHaveBeenCalledWith("/voice-profiles/5/clip", {
      responseType: "blob",
    });
    expect(result).toBe(blob);
  });

  it("addClipToProfile calls POST /voice-profiles/:id/clips with FormData", async () => {
    const profile = { id: 5, name: "Hero", clips: [] };
    const file = new File(["audio"], "clip.wav", { type: "audio/wav" });

    vi.mocked(client.post).mockResolvedValueOnce({ data: profile });

    const result = await addClipToProfile(5, file);

    expect(client.post).toHaveBeenCalledWith(
      "/voice-profiles/5/clips",
      expect.any(FormData),
      { headers: { "Content-Type": "multipart/form-data" } },
    );
    expect(result).toEqual(profile);
  });

  it("removeClipFromProfile calls DELETE /voice-profiles/:id/clips/:clipId", async () => {
    const profile = { id: 5, name: "Hero", clips: [] };

    vi.mocked(client.delete).mockResolvedValueOnce({ data: profile });

    const result = await removeClipFromProfile(5, 3);

    expect(client.delete).toHaveBeenCalledWith("/voice-profiles/5/clips/3");
    expect(result).toEqual(profile);
  });

  it("getClipAudioBlob calls GET /voice-profiles/:id/clips/:clipId/audio with responseType blob", async () => {
    const blob = new Blob(["audio"], { type: "audio/wav" });

    vi.mocked(client.get).mockResolvedValueOnce({ data: blob });

    const result = await getClipAudioBlob(5, 3);

    expect(client.get).toHaveBeenCalledWith(
      "/voice-profiles/5/clips/3/audio",
      { responseType: "blob" },
    );
    expect(result).toBe(blob);
  });

  it("validateClip calls POST /voice-profiles/validate-clip with FormData", async () => {
    const validation = { valid: true, duration_seconds: 5.2 };
    const file = new File(["audio"], "clip.wav", { type: "audio/wav" });

    vi.mocked(client.post).mockResolvedValueOnce({ data: validation });

    const result = await validateClip(file);

    expect(client.post).toHaveBeenCalledWith(
      "/voice-profiles/validate-clip",
      expect.any(FormData),
      { headers: { "Content-Type": "multipart/form-data" } },
    );
    expect(result).toEqual(validation);
  });

  it("getFicCharacterVoices calls GET /dialogue/characters/:ficId/voices", async () => {
    const voices = [{ character_id: 1, voice_profile_id: 2 }];

    vi.mocked(client.get).mockResolvedValueOnce({ data: voices });

    const result = await getFicCharacterVoices(10);

    expect(client.get).toHaveBeenCalledWith("/dialogue/characters/10/voices");
    expect(result).toEqual(voices);
  });

  it("getAllCharacterVoices calls GET /dialogue/characters/all", async () => {
    const voices = [{ character_id: 1, voice_profile_id: 2 }];

    vi.mocked(client.get).mockResolvedValueOnce({ data: voices });

    const result = await getAllCharacterVoices();

    expect(client.get).toHaveBeenCalledWith("/dialogue/characters/all");
    expect(result).toEqual(voices);
  });

  it("assignVoiceToCharacter calls POST /dialogue/characters/:charId/voice with body", async () => {
    vi.mocked(client.post).mockResolvedValueOnce({ data: null });

    await assignVoiceToCharacter(7, 2);

    expect(client.post).toHaveBeenCalledWith("/dialogue/characters/7/voice", {
      voice_profile_id: 2,
    });
  });

  it("removeCharacterVoice calls DELETE /dialogue/characters/:charId/voice", async () => {
    vi.mocked(client.delete).mockResolvedValueOnce({ data: null });

    await removeCharacterVoice(7);

    expect(client.delete).toHaveBeenCalledWith("/dialogue/characters/7/voice");
  });
});

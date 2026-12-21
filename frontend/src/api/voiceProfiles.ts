import client from "./client";

import type { CharacterVoiceAssignment, VoiceProfile } from "../types";

export async function listVoiceProfiles(): Promise<VoiceProfile[]> {
  const response = await client.get("/voice-profiles");
  return response.data;
}

export async function uploadVoiceProfile(
  name: string,
  file: File,
): Promise<VoiceProfile> {
  const formData = new FormData();
  formData.append("name", name);
  formData.append("file", file);
  const response = await client.post("/voice-profiles/upload", formData, {
    headers: { "Content-Type": "multipart/form-data" },
  });
  return response.data;
}

export async function getVoiceProfile(id: number): Promise<VoiceProfile> {
  const response = await client.get(`/voice-profiles/${id}`);
  return response.data;
}

export async function updateVoiceProfile(
  id: number,
  data: {
    name?: string;
    temperature?: number;
    repetition_penalty?: number;
    top_k?: number;
    top_p?: number;
    speed?: number;
    gpt_cond_len?: number;
    cleanup_voice?: boolean;
    seed?: number | null;
  },
): Promise<VoiceProfile> {
  const response = await client.patch(`/voice-profiles/${id}`, data);
  return response.data;
}

export async function deleteVoiceProfile(id: number): Promise<void> {
  await client.delete(`/voice-profiles/${id}`);
}

export async function getProfileClipBlob(id: number): Promise<Blob> {
  const response = await client.get(`/voice-profiles/${id}/clip`, {
    responseType: "blob",
  });
  return response.data;
}

export async function addClipToProfile(
  profileId: number,
  file: File,
): Promise<VoiceProfile> {
  const formData = new FormData();
  formData.append("file", file);
  const response = await client.post(
    `/voice-profiles/${profileId}/clips`,
    formData,
    { headers: { "Content-Type": "multipart/form-data" } },
  );
  return response.data;
}

export async function removeClipFromProfile(
  profileId: number,
  clipId: number,
): Promise<VoiceProfile> {
  const response = await client.delete(
    `/voice-profiles/${profileId}/clips/${clipId}`,
  );
  return response.data;
}

export async function getClipAudioBlob(
  profileId: number,
  clipId: number,
): Promise<Blob> {
  const response = await client.get(
    `/voice-profiles/${profileId}/clips/${clipId}/audio`,
    { responseType: "blob" },
  );
  return response.data;
}

export async function validateClip(
  file: File,
): Promise<{ valid: boolean; duration_seconds?: number; error?: string }> {
  const formData = new FormData();
  formData.append("file", file);
  const response = await client.post("/voice-profiles/validate-clip", formData, {
    headers: { "Content-Type": "multipart/form-data" },
  });
  return response.data;
}

export async function getFicCharacterVoices(
  ficId: number,
): Promise<CharacterVoiceAssignment[]> {
  const response = await client.get(`/dialogue/characters/${ficId}/voices`);
  return response.data;
}

export async function getAllCharacterVoices(): Promise<
  CharacterVoiceAssignment[]
> {
  const response = await client.get("/dialogue/characters/all");
  return response.data;
}

export async function assignVoiceToCharacter(
  characterId: number,
  voiceProfileId: number,
): Promise<void> {
  await client.post(`/dialogue/characters/${characterId}/voice`, {
    voice_profile_id: voiceProfileId,
  });
}

export async function removeCharacterVoice(
  characterId: number,
): Promise<void> {
  await client.delete(`/dialogue/characters/${characterId}/voice`);
}

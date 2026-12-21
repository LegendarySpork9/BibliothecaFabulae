import client from "./client";

import type {
  ChapterNlpStatus,
  DialogueAttribution,
  GenderedVoiceConfig,
} from "../types";

export async function processChapterDialogue(
  chapterId: number,
  force: boolean = false,
): Promise<ChapterNlpStatus> {
  const response = await client.post(
    `/dialogue/process/${chapterId}`,
    null,
    { params: { force } },
  );
  return response.data;
}

export async function processFicDialogue(
  ficId: number,
  force: boolean = false,
): Promise<{ fic_id: number; total_chapters: number; processed: number; failed: number }> {
  const response = await client.post(
    `/dialogue/process/fic/${ficId}`,
    null,
    { params: { force } },
  );
  return response.data;
}

export async function getChapterAttributions(
  chapterId: number,
): Promise<DialogueAttribution[]> {
  const response = await client.get(`/dialogue/attributions/${chapterId}`);
  return response.data;
}

export async function updateAttribution(
  chapterId: number,
  paragraphIndex: number,
  data: {
    segment_type: string;
    speaker_name?: string | null;
    character_id?: number | null;
  },
): Promise<DialogueAttribution> {
  const response = await client.patch(
    `/dialogue/attributions/${chapterId}/${paragraphIndex}`,
    data,
  );
  return response.data;
}

export async function bulkUpdateAttributions(
  chapterId: number,
  updates: Array<{
    paragraph_index: number;
    segment_type: string;
    speaker_name?: string | null;
    character_id?: number | null;
  }>,
): Promise<{ updated: number }> {
  const response = await client.patch(
    `/dialogue/attributions/${chapterId}`,
    { updates },
  );
  return response.data;
}

export async function getChapterNlpStatus(
  chapterId: number,
): Promise<ChapterNlpStatus> {
  const response = await client.get(`/dialogue/status/${chapterId}`);
  return response.data;
}

export async function getVoiceConfig(
  ficId?: number,
): Promise<GenderedVoiceConfig> {
  const url = ficId != null ? `/audio/voice-config/${ficId}` : "/audio/voice-config";
  const response = await client.get(url);
  return response.data;
}

export async function updateVoiceConfig(
  data: {
    narrator_voice?: string;
    male_voice?: string;
    female_voice?: string;
    unknown_voice?: string;
  },
  ficId?: number,
): Promise<GenderedVoiceConfig> {
  const url = ficId != null ? `/audio/voice-config/${ficId}` : "/audio/voice-config";
  const response = await client.patch(url, data);
  return response.data;
}

export async function getUnresolvedSpeakers(
  chapterId: number,
): Promise<string[]> {
  const response = await client.get(
    `/dialogue/unresolved-speakers/${chapterId}`,
  );
  return response.data;
}

export async function getSpeakerAliases(): Promise<
  Array<{
    id: number;
    speaker_name: string;
    character_id: number;
    character_name: string;
  }>
> {
  const response = await client.get("/dialogue/speaker-aliases");
  return response.data;
}

export async function createSpeakerAlias(
  speakerName: string,
  characterId: number,
): Promise<void> {
  await client.post("/dialogue/speaker-aliases", {
    speaker_name: speakerName,
    character_id: characterId,
  });
}

export async function deleteSpeakerAlias(aliasId: number): Promise<void> {
  await client.delete(`/dialogue/speaker-aliases/${aliasId}`);
}

export async function updateCharacterGender(
  characterId: number,
  gender: string | null,
): Promise<{ id: number; name: string; gender: string | null }> {
  const response = await client.patch(`/fics/characters/${characterId}`, {
    gender,
  });
  return response.data;
}

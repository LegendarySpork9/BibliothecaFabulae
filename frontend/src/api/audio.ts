import client from "./client";

import type {
  AudioCacheInfo,
  AudioCacheSummary,
  AudioJob,
  AudioStorageInfo,
  CharacterReadiness,
  EdgeTTSVoice,
} from "../types";

export async function getVoices(params?: {
  locale?: string;
  gender?: string;
  search?: string;
}): Promise<EdgeTTSVoice[]> {
  const response = await client.get("/audio/voices", { params });
  return response.data;
}

export async function previewVoice(shortName: string): Promise<Blob> {
  const response = await client.get(
    `/audio/voices/preview/${encodeURIComponent(shortName)}`,
    { responseType: "blob" },
  );
  return response.data;
}

export async function startGeneration(data: {
  fic_id: number;
  chapter_id: number;
  voice_short_name: string;
  audio_type?: string;
}): Promise<
  { job_id: number; status: string } | { status: "cached"; cache_id: number }
> {
  const response = await client.post("/audio/generate", data);
  return response.data;
}

export async function getJobStatus(jobId: number): Promise<AudioJob> {
  const response = await client.get(`/audio/jobs/${jobId}`);
  return response.data;
}

export async function getChapterAudioCache(
  ficId: number,
  chapterId: number,
  audioType: string = "basic",
): Promise<AudioCacheInfo> {
  const response = await client.get(`/audio/cache/${ficId}/${chapterId}`, {
    params: { audio_type: audioType },
  });
  return response.data;
}

export async function getAudioFileBlob(
  ficId: number,
  chapterId: number,
  paragraphIndex: number,
  audioType: string = "basic",
): Promise<Blob> {
  const response = await client.get(
    `/audio/file/${ficId}/${chapterId}/${paragraphIndex}`,
    { params: { audio_type: audioType }, responseType: "blob" },
  );
  return response.data;
}

export async function deleteFicAudio(
  ficId: number,
  audioType?: string,
): Promise<{ deleted: number }> {
  const response = await client.delete(`/audio/cache/fic/${ficId}`, {
    params: audioType ? { audio_type: audioType } : undefined,
  });
  return response.data;
}

export async function deleteChapterAudio(
  ficId: number,
  chapterId: number,
  audioType: string = "basic",
): Promise<void> {
  await client.delete(`/audio/cache/${ficId}/${chapterId}`, {
    params: { audio_type: audioType },
  });
}

export async function getAudioStorage(): Promise<AudioStorageInfo> {
  const response = await client.get("/audio/storage");
  return response.data;
}

export async function updateAudioStorage(config: {
  max_budget_mb?: number;
  cache_ttl_days?: number;
  favourite_retention_permanent?: boolean;
}): Promise<void> {
  await client.patch("/audio/storage", config);
}

export async function clearAllAudioCache(): Promise<{ deleted: number }> {
  const response = await client.delete("/audio/cache");
  return response.data;
}

export async function getAudioCacheSummary(): Promise<AudioCacheSummary[]> {
  const response = await client.get("/audio/cache/summary");
  return response.data;
}

export async function getCharacterReadiness(
  ficId: number,
  chapterId: number,
): Promise<CharacterReadiness> {
  const response = await client.get(
    `/audio/character-readiness/${ficId}/${chapterId}`,
  );
  return response.data;
}

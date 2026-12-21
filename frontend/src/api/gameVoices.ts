import client from "./client";

export interface GameVoiceClip {
  index: number;
  path: string;
  filename: string;
  relative_path: string;
  parent_folder: string;
  duration_seconds: number | null;
  source: string;
}

export interface GameVoiceSource {
  name: string;
  clip_count: number;
  type: string;
}

export interface ScanResult {
  total_clips: number;
  sources: GameVoiceSource[];
}

export interface ScanProgress {
  in_progress: boolean;
  current: string;
  containers_done: number;
  containers_total: number;
  clips_found: number;
}

export interface SearchResult {
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
  clips: GameVoiceClip[];
}

export async function scanGameDirectory(
  directory: string,
): Promise<ScanResult> {
  const response = await client.post("/game-voices/scan", { directory });
  return response.data;
}

export async function getScanProgress(): Promise<ScanProgress> {
  const response = await client.get("/game-voices/scan/progress");
  return response.data;
}

export async function getGameVoiceSources(): Promise<{
  sources: GameVoiceSource[];
  total_clips: number;
}> {
  const response = await client.get("/game-voices/sources");
  return response.data;
}

export async function searchGameClips(params: {
  q?: string;
  source?: string;
  min_duration?: number;
  max_duration?: number;
  page?: number;
  page_size?: number;
}): Promise<SearchResult> {
  const response = await client.get("/game-voices/search", { params });
  return response.data;
}

export async function cleanupGameExtracts(): Promise<void> {
  await client.post("/game-voices/cleanup");
}

export async function previewGameVoice(index: number): Promise<Blob> {
  const response = await client.get(`/game-voices/preview/${index}`, {
    responseType: "blob",
  });
  return response.data;
}

export async function approveGameVoice(
  index: number,
  name: string,
  existingProfileId?: number,
): Promise<void> {
  await client.post("/game-voices/approve", {
    index,
    name,
    existing_profile_id: existingProfileId ?? null,
  });
}

export async function approveGameVoiceBatch(
  indices: number[],
  name: string,
  existingProfileId?: number,
): Promise<{ profile_id: number; clips_added: number }> {
  const response = await client.post("/game-voices/approve-batch", {
    indices,
    name,
    existing_profile_id: existingProfileId ?? null,
  });
  return response.data;
}

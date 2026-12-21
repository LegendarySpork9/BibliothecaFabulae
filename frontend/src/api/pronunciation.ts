import client from "./client";

export interface PronunciationOverride {
  id: number;
  word: string;
  replacement: string;
  case_sensitive: boolean;
  created_at: string | null;
}

export async function listOverrides(): Promise<PronunciationOverride[]> {
  const response = await client.get("/pronunciation");
  return response.data;
}

export async function createOverride(data: {
  word: string;
  replacement: string;
  case_sensitive?: boolean;
}): Promise<PronunciationOverride> {
  const response = await client.post("/pronunciation", data);
  return response.data;
}

export async function updateOverride(
  id: number,
  data: { replacement?: string; case_sensitive?: boolean },
): Promise<PronunciationOverride> {
  const response = await client.patch(`/pronunciation/${id}`, data);
  return response.data;
}

export async function deleteOverride(id: number): Promise<void> {
  await client.delete(`/pronunciation/${id}`);
}

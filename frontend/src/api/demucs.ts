import client from "./client";

export interface ClipSearchResult {
  path: string;
  filename: string;
  duration_seconds: number | null;
  sample_rate: number | null;
}

export interface IsolationResult {
  job_id?: string;
  status: string;
  output_path?: string;
  error?: string;
}

export async function searchClips(
  query: string,
  searchPaths: string[] = [],
): Promise<ClipSearchResult[]> {
  const response = await client.post("/demucs/search", {
    query,
    search_paths: searchPaths,
  });
  return response.data;
}

export async function previewClip(filePath: string): Promise<Blob> {
  const response = await client.get("/demucs/preview", {
    params: { path: filePath },
    responseType: "blob",
  });
  return response.data;
}

export async function isolateVocals(
  filePath: string,
): Promise<{ job_id: string; status: string }> {
  const response = await client.post("/demucs/isolate", {
    file_path: filePath,
  });
  return response.data;
}

export async function getIsolationResult(
  jobId: string,
): Promise<Blob | IsolationResult> {
  const response = await client.get(`/demucs/result/${jobId}`, {
    responseType: "blob",
  });
  if (String(response.headers["content-type"] ?? "").includes("audio")) {
    return response.data as Blob;
  }
  const text = await (response.data as Blob).text();
  return JSON.parse(text) as IsolationResult;
}

export async function approveIsolatedClip(
  jobId: string,
  name: string,
  existingProfileId?: number,
): Promise<void> {
  await client.post("/demucs/approve", {
    job_id: jobId,
    name,
    existing_profile_id: existingProfileId ?? null,
  });
}

export async function extractClipSegment(
  filePath: string,
  startSeconds: number,
  endSeconds: number,
  name: string,
  existingProfileId?: number,
  isolate?: boolean,
): Promise<void> {
  await client.post("/demucs/extract-segment", {
    file_path: filePath,
    start_seconds: startSeconds,
    end_seconds: endSeconds,
    name,
    existing_profile_id: existingProfileId ?? null,
    isolate: isolate ?? false,
  });
}

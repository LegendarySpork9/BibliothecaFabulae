import client from "./client";

export interface ScannerConfig {
  config_path: string | null;
  config_exists: boolean;
  storage_mode: string | null;
  sqlite_path: string | null;
  db_accessible: boolean;
  db_resolved_path: string | null;
  db_error: string | null;
}

export interface ScannableSite {
  key: string;
  name: string;
  tier: number;
  tier_label: string;
  tag_format: string;
  tag_help: string;
}

export interface TrackedTag {
  index: number;
  site: string;
  tag: string;
  track_from: string;
  display_name: string;
}

export interface ScannerDiscovery {
  id: number;
  scanner_tag: string;
  source_site: string;
  source_id: string;
  source_url: string;
  title: string | null;
  authors: string[];
  summary: string | null;
  word_count: number | null;
  chapter_count: string | null;
  is_complete: boolean | null;
  rating: string | null;
  is_restricted: boolean;
  date_posted: string | null;
  is_archived: boolean;
  is_dismissed: boolean;
  archived_fic_id: number | null;
  enrichment_status: string;
  enrichment_error: string | null;
  created_at: string | null;
}

export interface DiscoveryStats {
  scanner_tag: string;
  total: number;
  pending: number;
  archived: number;
  dismissed: number;
  new: number;
}

export async function getScannerConfig(): Promise<ScannerConfig> {
  const response = await client.get("/scanner/config");

  return response.data;
}

export async function updateScannerConfig(
  configPath: string
): Promise<ScannerConfig> {
  const response = await client.patch("/scanner/config", {
    scanner_config_path: configPath,
  });

  return response.data;
}

export async function getScannerConfigSnippet(): Promise<{
  snippet: object;
  snippet_json: string;
  db_path: string;
}> {
  const response = await client.get("/scanner/config/snippet");

  return response.data;
}

export async function getScannerSites(): Promise<ScannableSite[]> {
  const response = await client.get("/scanner/sites");

  return response.data;
}

export async function getTrackedTags(): Promise<TrackedTag[]> {
  const response = await client.get("/scanner/tags");

  return response.data;
}

export async function addTrackedTag(data: {
  site: string;
  tag: string;
  track_from: string;
  display_name?: string;
}): Promise<TrackedTag> {
  const response = await client.post("/scanner/tags", data);

  return response.data;
}

export async function updateTrackedTag(
  index: number,
  data: { track_from?: string; display_name?: string }
): Promise<TrackedTag> {
  const response = await client.put(`/scanner/tags/${index}`, data);

  return response.data;
}

export async function deleteTrackedTag(index: number): Promise<void> {
  await client.delete(`/scanner/tags/${index}`);
}

export async function getDiscoveries(params: {
  tag?: string;
  show_archived?: boolean;
  show_dismissed?: boolean;
  limit?: number;
  offset?: number;
}): Promise<{ items: ScannerDiscovery[]; total: number }> {
  const response = await client.get("/scanner/discoveries", { params });

  return response.data;
}

export async function getDiscoveryStats(): Promise<DiscoveryStats[]> {
  const response = await client.get("/scanner/discoveries/stats");

  return response.data;
}

export async function archiveDiscovery(
  id: number
): Promise<{ discovery_id: number; fic_id: number; title: string }> {
  const response = await client.post(`/scanner/discoveries/${id}/archive`);

  return response.data;
}

export async function dismissDiscovery(id: number): Promise<void> {
  await client.post(`/scanner/discoveries/${id}/dismiss`);
}

export async function bulkArchive(
  ids: number[]
): Promise<{ archived: number; errors: Array<{ discovery_id: number; error: string }> }> {
  const response = await client.post("/scanner/discoveries/bulk-archive", {
    ids,
  });

  return response.data;
}

export async function bulkDismiss(
  ids: number[]
): Promise<{ dismissed: number }> {
  const response = await client.post("/scanner/discoveries/bulk-dismiss", {
    ids,
  });

  return response.data;
}

export async function getPollStatus(): Promise<{ is_running: boolean }> {
  const response = await client.get("/scanner/poll/status");

  return response.data;
}

export async function triggerPoll(): Promise<{
  new_discoveries: number;
  enriched: number;
}> {
  const response = await client.post("/scanner/poll");

  return response.data;
}

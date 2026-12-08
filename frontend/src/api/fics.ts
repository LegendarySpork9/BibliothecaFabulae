import type {
  ChapterContent,
  ChapterSummary,
  DownloadJobsResponse,
  Fic,
  FicListResponse,
  SearchResponse,
  SupportedSiteInfo,
} from "../types/fic";

import client from "./client";

export async function getFics(params?: {
  source_site?: string;
  is_complete?: boolean;
  is_favourite?: boolean;
  is_source_available?: boolean;
  import_method?: string;
  text_search?: string;
  author_ids?: string;
  fandom_ids?: string;
  relationship_ids?: string;
  character_ids?: string;
  tag_ids?: string;
  rating?: string;
  warnings?: string;
  categories?: string;
  reading_status?: string;
  collection_id?: number;
  bookmark_rec?: boolean;
  sort?: string;
  limit?: number;
  offset?: number;
}): Promise<FicListResponse> {
  const response = await client.get("/fics", { params });

  return response.data;
}

export interface FilterOption {
  id: number;
  name: string;
  count: number;
  tag_type?: string;
}

export interface FilterOptions {
  authors: FilterOption[];
  fandoms: FilterOption[];
  relationships: FilterOption[];
  characters: FilterOption[];
  tags: FilterOption[];
  ratings: { value: string; count: number }[];
  sources: { value: string; count: number }[];
}

export async function getFilterOptions(
  params?: Record<string, string | undefined>
): Promise<FilterOptions> {
  const response = await client.get("/fics/filter-options", { params });

  return response.data;
}

export async function getFic(id: number): Promise<Fic> {
  const response = await client.get(`/fics/${id}`);

  return response.data;
}

export async function getChapters(ficId: number): Promise<ChapterSummary[]> {
  const response = await client.get(`/fics/${ficId}/chapters`);

  return response.data;
}

export async function getChapterContent(
  ficId: number,
  chapterId: number
): Promise<ChapterContent> {
  const response = await client.get(`/fics/${ficId}/chapters/${chapterId}`);

  return response.data;
}

export async function deleteFic(id: number): Promise<void> {
  await client.delete(`/fics/${id}`);
}

export async function importFic(
  url: string
): Promise<{ status: string; message: string }> {
  const response = await client.post("/fics/import", { url });

  return response.data;
}

export async function getSupportedSites(): Promise<SupportedSiteInfo[]> {
  const response = await client.get("/fics/sites");

  return response.data;
}

export async function getDownloads(params?: {
  status?: string;
  source_site?: string;
  limit?: number;
  offset?: number;
}): Promise<DownloadJobsResponse> {
  const response = await client.get("/fics/downloads", { params });

  return response.data;
}

export async function clearCompletedDownloads(): Promise<{ cleared: number }> {
  const response = await client.delete("/fics/downloads/completed");

  return response.data;
}

export async function clearAllDownloads(): Promise<{ cleared: number }> {
  const response = await client.delete("/fics/downloads");

  return response.data;
}

export async function getUpdateStatus(): Promise<{
  bulk_running: boolean;
  checking_fic_ids: number[];
}> {
  const response = await client.get("/fics/update-status");

  return response.data;
}

export async function checkFicUpdate(
  ficId: number
): Promise<{ status: string; message: string }> {
  const response = await client.post(`/fics/${ficId}/check-update`);

  return response.data;
}

export async function checkAllFicUpdates(): Promise<{
  status: string;
  message: string;
}> {
  const response = await client.post("/fics/check-updates");

  return response.data;
}

export async function saveReadingPosition(
  ficId: number,
  position: { chapter_index: number; paragraph_index: number; char_offset: number }
): Promise<void> {
  await client.patch(`/fics/${ficId}/reading-position`, position);
}

export async function getReadingPosition(
  ficId: number
): Promise<{
  chapter_index: number | null;
  paragraph_index: number | null;
  char_offset: number | null;
  reading_status: string;
}> {
  const response = await client.get(`/fics/${ficId}/reading-position`);

  return response.data;
}

export async function clearReadingPosition(ficId: number): Promise<void> {
  await client.delete(`/fics/${ficId}/reading-position`);
}

export async function toggleFavourite(
  ficId: number
): Promise<{ is_favourite: boolean }> {
  const response = await client.patch(`/fics/${ficId}/favourite`);

  return response.data;
}

export async function downloadEpub(ficId: number, title?: string): Promise<void> {
  const response = await client.get(`/fics/${ficId}/epub`, {
    responseType: "blob",
  });

  const blob = response.data;
  const safeName = title
    ? title.replace(/[^\w\s\-]/g, "").trim().substring(0, 100)
    : `fic-${ficId}`;
  const filename = `${safeName}.epub`;

  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  a.click();
  URL.revokeObjectURL(url);
}

export interface PdfExportOptions {
  page_size: string;
  margin_top_mm: number;
  margin_bottom_mm: number;
  margin_inner_mm: number;
  margin_outer_mm: number;
  font_family: string;
  font_size_pt: number;
}

export async function downloadPdf(
  ficId: number,
  options: PdfExportOptions,
  title?: string,
): Promise<void> {
  const response = await client.post(`/fics/${ficId}/pdf`, options, {
    responseType: "blob",
    timeout: 120000,
  });

  const blob = response.data;
  const safeName = title
    ? title.replace(/[^\w\s\-]/g, "").trim().substring(0, 100)
    : `fic-${ficId}`;
  const filename = `${safeName}.pdf`;

  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  a.click();
  URL.revokeObjectURL(url);
}

export async function searchFicContent(params: {
  q: string;
  limit?: number;
  offset?: number;
}): Promise<SearchResponse> {
  const response = await client.get("/fics/search/content", { params });

  return response.data;
}

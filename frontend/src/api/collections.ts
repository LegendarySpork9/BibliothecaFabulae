import client from "./client";

import type { FicListResponse } from "../types/fic";

export interface CollectionMetadata {
  creator?: string;
  description?: string;
  word_count?: number;
  work_count?: number;
  is_complete?: boolean;
  bookmarks?: number;
  date_begun?: string;
  date_updated?: string;
}

export interface Collection {
  id: number;
  name: string;
  description: string | null;
  sort_order: number;
  collection_type: string;
  source_site: string | null;
  source_id: string | null;
  source_url: string | null;
  metadata: CollectionMetadata | null;
  filter_rule: string | null;
  cover_image_url: string | null;
  fic_count: number;
  is_favourite: boolean;
  created_at: string | null;
}

export async function getCollections(
  collectionType?: string
): Promise<Collection[]> {
  const response = await client.get("/collections", {
    params: collectionType ? { collection_type: collectionType } : undefined,
  });

  return response.data;
}

export async function getCollection(id: number): Promise<Collection> {
  const response = await client.get(`/collections/${id}`);

  return response.data;
}

export async function createCollection(
  name: string,
  description?: string,
  collectionType: string = "user",
  filterRule?: string
): Promise<Collection> {
  const response = await client.post("/collections", {
    name,
    description,
    collection_type: collectionType,
    filter_rule: filterRule,
  });

  return response.data;
}

export async function updateCollection(
  id: number,
  data: { name?: string; description?: string; filter_rule?: string }
): Promise<Collection> {
  const response = await client.patch(`/collections/${id}`, data);

  return response.data;
}

export async function deleteCollection(id: number): Promise<void> {
  await client.delete(`/collections/${id}`);
}

export async function addFicToCollection(
  collectionId: number,
  ficId: number
): Promise<void> {
  await client.post(`/collections/${collectionId}/fics/${ficId}`);
}

export async function removeFicFromCollection(
  collectionId: number,
  ficId: number
): Promise<void> {
  await client.delete(`/collections/${collectionId}/fics/${ficId}`);
}

export async function uploadCollectionCover(
  collectionId: number,
  file: File
): Promise<{ cover_image_url: string }> {
  const form = new FormData();
  form.append("file", file);

  const response = await client.post(
    `/collections/${collectionId}/cover`,
    form,
    { headers: { "Content-Type": "multipart/form-data" } }
  );

  return response.data;
}

export async function deleteCollectionCover(
  collectionId: number
): Promise<void> {
  await client.delete(`/collections/${collectionId}/cover`);
}

export async function toggleCollectionFavourite(
  collectionId: number
): Promise<{ is_favourite: boolean }> {
  const response = await client.patch(
    `/collections/${collectionId}/favourite`
  );

  return response.data;
}

export async function getCollectionFics(
  collectionId: number,
  params?: { sort?: string; limit?: number; offset?: number }
): Promise<FicListResponse> {
  const response = await client.get(`/collections/${collectionId}/fics`, {
    params,
  });

  return response.data;
}

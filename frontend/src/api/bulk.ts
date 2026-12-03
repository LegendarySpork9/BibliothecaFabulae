import client from "./client";

export async function bulkSetFavourite(
  ficIds: number[],
  value: boolean
): Promise<{ updated: number }> {
  const response = await client.post("/bulk/favourite", {
    fic_ids: ficIds,
    value,
  });

  return response.data;
}

export async function bulkAddTag(
  ficIds: number[],
  tagId: number
): Promise<{ updated: number }> {
  const response = await client.post("/bulk/tag/add", {
    fic_ids: ficIds,
    tag_id: tagId,
  });

  return response.data;
}

export async function bulkRemoveTag(
  ficIds: number[],
  tagId: number
): Promise<{ updated: number }> {
  const response = await client.post("/bulk/tag/remove", {
    fic_ids: ficIds,
    tag_id: tagId,
  });

  return response.data;
}

export async function bulkAddToCollection(
  ficIds: number[],
  collectionId: number
): Promise<{ updated: number }> {
  const response = await client.post("/bulk/collection/add", {
    fic_ids: ficIds,
    collection_id: collectionId,
  });

  return response.data;
}

export async function bulkRemoveFromCollection(
  ficIds: number[],
  collectionId: number
): Promise<{ updated: number }> {
  const response = await client.post("/bulk/collection/remove", {
    fic_ids: ficIds,
    collection_id: collectionId,
  });

  return response.data;
}

export async function bulkDeleteFics(
  ficIds: number[]
): Promise<{ deleted: number }> {
  const response = await client.post("/bulk/delete", { fic_ids: ficIds });

  return response.data;
}

export async function bulkDownloadEpub(ficIds: number[]): Promise<Blob> {
  const response = await client.post(
    "/bulk/epub-download",
    { fic_ids: ficIds },
    { responseType: "blob" }
  );

  return response.data;
}

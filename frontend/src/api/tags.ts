import client from "./client";

export interface Tag {
  id: number;
  name: string;
  tag_type: string;
}

export async function getTags(tagType?: string): Promise<Tag[]> {
  const response = await client.get("/tags", {
    params: tagType ? { tag_type: tagType } : undefined,
  });

  return response.data;
}

export async function createTag(name: string): Promise<Tag> {
  const response = await client.post("/tags", { name });

  return response.data;
}

export async function deleteTag(tagId: number): Promise<void> {
  await client.delete(`/tags/${tagId}`);
}

export async function addTagToFic(
  ficId: number,
  tagId: number
): Promise<void> {
  await client.post(`/tags/fics/${ficId}/tags/${tagId}`);
}

export async function removeTagFromFic(
  ficId: number,
  tagId: number
): Promise<void> {
  await client.delete(`/tags/fics/${ficId}/tags/${tagId}`);
}

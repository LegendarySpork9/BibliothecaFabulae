import client from "./client";

export interface SavedFilter {
  id: number;
  name: string;
  filter_data: string;
  created_at: string | null;
}

export async function getSavedFilters(): Promise<SavedFilter[]> {
  const response = await client.get("/saved-filters");

  return response.data;
}

export async function createSavedFilter(
  name: string,
  filterData: string
): Promise<SavedFilter> {
  const response = await client.post("/saved-filters", {
    name,
    filter_data: filterData,
  });

  return response.data;
}

export async function updateSavedFilter(
  id: number,
  data: { name?: string; filter_data?: string }
): Promise<SavedFilter> {
  const response = await client.patch(`/saved-filters/${id}`, data);

  return response.data;
}

export async function deleteSavedFilter(id: number): Promise<void> {
  await client.delete(`/saved-filters/${id}`);
}

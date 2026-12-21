import { describe, expect, it, vi } from "vitest";

vi.mock("../client", () => ({
  default: { get: vi.fn(), post: vi.fn(), patch: vi.fn(), delete: vi.fn() },
}));

import client from "../client";
import {
  createSavedFilter,
  deleteSavedFilter,
  getSavedFilters,
  updateSavedFilter,
} from "../savedFilters";

describe("savedFilters API", () => {
  it("getSavedFilters calls GET /saved-filters", async () => {
    const filters = [
      { id: 1, name: "Favourites", filter_data: "{}", created_at: null },
    ];
    vi.mocked(client.get).mockResolvedValueOnce({ data: filters });

    const result = await getSavedFilters();

    expect(client.get).toHaveBeenCalledWith("/saved-filters");
    expect(result).toEqual(filters);
  });

  it("createSavedFilter calls POST /saved-filters", async () => {
    const created = {
      id: 2,
      name: "Completed",
      filter_data: '{"is_complete":true}',
      created_at: "2026-01-01",
    };
    vi.mocked(client.post).mockResolvedValueOnce({ data: created });

    const result = await createSavedFilter(
      "Completed",
      '{"is_complete":true}',
    );

    expect(client.post).toHaveBeenCalledWith("/saved-filters", {
      name: "Completed",
      filter_data: '{"is_complete":true}',
    });
    expect(result).toEqual(created);
  });

  it("updateSavedFilter calls PATCH /saved-filters/:id", async () => {
    const updated = {
      id: 1,
      name: "Renamed",
      filter_data: "{}",
      created_at: null,
    };
    vi.mocked(client.patch).mockResolvedValueOnce({ data: updated });

    const result = await updateSavedFilter(1, { name: "Renamed" });

    expect(client.patch).toHaveBeenCalledWith("/saved-filters/1", {
      name: "Renamed",
    });
    expect(result).toEqual(updated);
  });

  it("updateSavedFilter can update filter_data", async () => {
    vi.mocked(client.patch).mockResolvedValueOnce({ data: {} });

    await updateSavedFilter(1, { filter_data: '{"source_site":"ao3"}' });

    expect(client.patch).toHaveBeenCalledWith("/saved-filters/1", {
      filter_data: '{"source_site":"ao3"}',
    });
  });

  it("deleteSavedFilter calls DELETE /saved-filters/:id", async () => {
    vi.mocked(client.delete).mockResolvedValueOnce({ data: null });

    await deleteSavedFilter(1);

    expect(client.delete).toHaveBeenCalledWith("/saved-filters/1");
  });
});

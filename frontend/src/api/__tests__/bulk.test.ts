import { describe, expect, it, vi } from "vitest";

vi.mock("../client", () => ({
  default: { post: vi.fn() },
}));

import client from "../client";
import { bulkAddTag, bulkDeleteFics, bulkSetFavourite } from "../bulk";

describe("bulk API", () => {
  it("bulkSetFavourite sends correct body to POST /bulk/favourite", async () => {
    vi.mocked(client.post).mockResolvedValueOnce({ data: { updated: 3 } });

    const result = await bulkSetFavourite([1, 2, 3], true);

    expect(client.post).toHaveBeenCalledWith("/bulk/favourite", {
      fic_ids: [1, 2, 3],
      value: true,
    });
    expect(result).toEqual({ updated: 3 });
  });

  it("bulkSetFavourite sends false value correctly", async () => {
    vi.mocked(client.post).mockResolvedValueOnce({ data: { updated: 2 } });

    await bulkSetFavourite([4, 5], false);

    expect(client.post).toHaveBeenCalledWith("/bulk/favourite", {
      fic_ids: [4, 5],
      value: false,
    });
  });

  it("bulkAddTag sends correct body to POST /bulk/tag/add", async () => {
    vi.mocked(client.post).mockResolvedValueOnce({ data: { updated: 2 } });

    const result = await bulkAddTag([1, 2], 7);

    expect(client.post).toHaveBeenCalledWith("/bulk/tag/add", {
      fic_ids: [1, 2],
      tag_id: 7,
    });
    expect(result).toEqual({ updated: 2 });
  });

  it("bulkDeleteFics sends correct body to POST /bulk/delete", async () => {
    vi.mocked(client.post).mockResolvedValueOnce({ data: { deleted: 4 } });

    const result = await bulkDeleteFics([10, 11, 12, 13]);

    expect(client.post).toHaveBeenCalledWith("/bulk/delete", {
      fic_ids: [10, 11, 12, 13],
    });
    expect(result).toEqual({ deleted: 4 });
  });
});

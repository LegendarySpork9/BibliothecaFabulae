import { describe, expect, it, vi } from "vitest";

vi.mock("../client", () => ({
  default: { get: vi.fn(), post: vi.fn(), delete: vi.fn() },
}));

import client from "../client";
import {
  addTagToFic,
  createTag,
  deleteTag,
  getTags,
  removeTagFromFic,
} from "../tags";

describe("tags API", () => {
  it("getTags calls GET /tags with no params", async () => {
    vi.mocked(client.get).mockResolvedValueOnce({ data: [] });

    const result = await getTags();

    expect(client.get).toHaveBeenCalledWith("/tags", { params: undefined });
    expect(result).toEqual([]);
  });

  it("getTags calls GET /tags with tag_type param", async () => {
    vi.mocked(client.get).mockResolvedValueOnce({ data: [] });

    await getTags("user_defined");

    expect(client.get).toHaveBeenCalledWith("/tags", {
      params: { tag_type: "user_defined" },
    });
  });

  it("createTag sends correct body to POST /tags", async () => {
    const mockTag = { id: 3, name: "dragons", tag_type: "user_defined" };

    vi.mocked(client.post).mockResolvedValueOnce({ data: mockTag });

    const result = await createTag("dragons");

    expect(client.post).toHaveBeenCalledWith("/tags", { name: "dragons" });
    expect(result).toEqual(mockTag);
  });

  it("deleteTag calls DELETE /tags/:tagId", async () => {
    vi.mocked(client.delete).mockResolvedValueOnce({ data: null });

    await deleteTag(3);

    expect(client.delete).toHaveBeenCalledWith("/tags/3");
  });

  it("addTagToFic calls POST /tags/fics/:ficId/tags/:tagId", async () => {
    vi.mocked(client.post).mockResolvedValueOnce({ data: null });

    await addTagToFic(42, 3);

    expect(client.post).toHaveBeenCalledWith("/tags/fics/42/tags/3");
  });

  it("removeTagFromFic calls DELETE /tags/fics/:ficId/tags/:tagId", async () => {
    vi.mocked(client.delete).mockResolvedValueOnce({ data: null });

    await removeTagFromFic(42, 3);

    expect(client.delete).toHaveBeenCalledWith("/tags/fics/42/tags/3");
  });
});

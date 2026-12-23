import { describe, expect, it, vi } from "vitest";

vi.mock("../client", () => ({
  default: { get: vi.fn(), post: vi.fn(), patch: vi.fn(), delete: vi.fn() },
}));

import client from "../client";
import {
  createCollection,
  deleteCollection,
  getCollection,
  getCollections,
  toggleCollectionFavourite,
  updateCollection,
} from "../collections";

describe("collections API", () => {
  it("getCollections calls GET /collections with no params", async () => {
    vi.mocked(client.get).mockResolvedValueOnce({ data: [] });

    const result = await getCollections();

    expect(client.get).toHaveBeenCalledWith("/collections", {
      params: undefined,
    });
    expect(result).toEqual([]);
  });

  it("getCollections calls GET /collections with collection_type param", async () => {
    vi.mocked(client.get).mockResolvedValueOnce({ data: [] });

    await getCollections("user");

    expect(client.get).toHaveBeenCalledWith("/collections", {
      params: { collection_type: "user" },
    });
  });

  it("getCollection calls GET /collections/:id", async () => {
    const mockCollection = { id: 7, name: "My Favourites" };

    vi.mocked(client.get).mockResolvedValueOnce({ data: mockCollection });

    const result = await getCollection(7);

    expect(client.get).toHaveBeenCalledWith("/collections/7");
    expect(result).toEqual(mockCollection);
  });

  it("createCollection sends correct body to POST /collections", async () => {
    const mockCollection = { id: 1, name: "Epic Fantasy" };

    vi.mocked(client.post).mockResolvedValueOnce({ data: mockCollection });

    const result = await createCollection("Epic Fantasy", "My favourite epics");

    expect(client.post).toHaveBeenCalledWith("/collections", {
      name: "Epic Fantasy",
      description: "My favourite epics",
      collection_type: "user",
      filter_rule: undefined,
    });
    expect(result).toEqual(mockCollection);
  });

  it("deleteCollection calls DELETE /collections/:id", async () => {
    vi.mocked(client.delete).mockResolvedValueOnce({ data: null });

    await deleteCollection(7);

    expect(client.delete).toHaveBeenCalledWith("/collections/7");
  });

  it("toggleCollectionFavourite calls PATCH /collections/:id/favourite", async () => {
    vi.mocked(client.patch).mockResolvedValueOnce({
      data: { is_favourite: true },
    });

    const result = await toggleCollectionFavourite(7);

    expect(client.patch).toHaveBeenCalledWith("/collections/7/favourite");
    expect(result).toEqual({ is_favourite: true });
  });

  it("createCollection sends smart collection params", async () => {
    const mockCollection = { id: 2, name: "Smart Col" };
    vi.mocked(client.post).mockResolvedValueOnce({ data: mockCollection });

    const rule = '{"is_complete":"true"}';
    const result = await createCollection("Smart Col", "Auto", "smart", rule);

    expect(client.post).toHaveBeenCalledWith("/collections", {
      name: "Smart Col",
      description: "Auto",
      collection_type: "smart",
      filter_rule: rule,
    });
    expect(result).toEqual(mockCollection);
  });

  it("updateCollection sends filter_rule", async () => {
    const mockCollection = { id: 3, name: "Updated" };
    vi.mocked(client.patch).mockResolvedValueOnce({ data: mockCollection });

    const rule = '{"rating":"Explicit"}';
    await updateCollection(3, { filter_rule: rule });

    expect(client.patch).toHaveBeenCalledWith("/collections/3", {
      filter_rule: rule,
    });
  });
});

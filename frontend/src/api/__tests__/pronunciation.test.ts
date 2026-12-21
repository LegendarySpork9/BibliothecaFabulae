import { describe, expect, it, vi } from "vitest";

vi.mock("../client", () => ({
  default: { get: vi.fn(), post: vi.fn(), patch: vi.fn(), delete: vi.fn() },
}));

import client from "../client";
import {
  createOverride,
  deleteOverride,
  listOverrides,
  updateOverride,
} from "../pronunciation";

describe("pronunciation API", () => {
  it("listOverrides calls GET /pronunciation", async () => {
    const overrides = [
      { id: 1, word: "Hermione", replacement: "Her-my-oh-nee", case_sensitive: true, created_at: null },
    ];

    vi.mocked(client.get).mockResolvedValueOnce({ data: overrides });

    const result = await listOverrides();

    expect(client.get).toHaveBeenCalledWith("/pronunciation");
    expect(result).toEqual(overrides);
  });

  it("createOverride calls POST /pronunciation with data", async () => {
    const data = { word: "Hermione", replacement: "Her-my-oh-nee", case_sensitive: true };
    const created = { id: 1, ...data, created_at: "2024-01-01T00:00:00" };

    vi.mocked(client.post).mockResolvedValueOnce({ data: created });

    const result = await createOverride(data);

    expect(client.post).toHaveBeenCalledWith("/pronunciation", data);
    expect(result).toEqual(created);
  });

  it("updateOverride calls PATCH /pronunciation/:id with data", async () => {
    const data = { replacement: "Her-MY-oh-nee" };
    const updated = { id: 1, word: "Hermione", ...data, case_sensitive: true, created_at: null };

    vi.mocked(client.patch).mockResolvedValueOnce({ data: updated });

    const result = await updateOverride(1, data);

    expect(client.patch).toHaveBeenCalledWith("/pronunciation/1", data);
    expect(result).toEqual(updated);
  });

  it("deleteOverride calls DELETE /pronunciation/:id", async () => {
    vi.mocked(client.delete).mockResolvedValueOnce({ data: null });

    await deleteOverride(1);

    expect(client.delete).toHaveBeenCalledWith("/pronunciation/1");
  });
});

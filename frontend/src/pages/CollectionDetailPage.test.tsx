import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";

vi.mock("../api/collections", () => ({
  getCollection: vi.fn().mockResolvedValue({
    id: 7,
    name: "Epic Fantasy Reads",
    description: "My favourite epic fantasy fics",
    sort_order: 0,
    collection_type: "user",
    source_site: null,
    source_id: null,
    source_url: null,
    metadata: null,
    cover_image_url: null,
    fic_count: 2,
    is_favourite: false,
    created_at: null,
  }),
  getCollectionFics: vi.fn().mockResolvedValue({ items: [], total: 0 }),
  deleteCollection: vi.fn().mockResolvedValue(undefined),
  updateCollection: vi.fn().mockResolvedValue({}),
  uploadCollectionCover: vi.fn().mockResolvedValue({ cover_image_url: "" }),
  toggleCollectionFavourite: vi.fn().mockResolvedValue({ is_favourite: true }),
  removeFicFromCollection: vi.fn().mockResolvedValue(undefined),
}));

vi.mock("../hooks/useToast", () => ({
  useToast: () => ({
    showToast: vi.fn(),
  }),
}));

import { CollectionDetailPage } from "./CollectionDetailPage";
import { ToastContext } from "../contexts/ToastContext";

const toastValue = {
  showToast: () => {},
};

function renderPage() {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });

  return render(
    <QueryClientProvider client={queryClient}>
      <ToastContext.Provider value={toastValue}>
        <MemoryRouter initialEntries={["/collections/7"]}>
          <Routes>
            <Route
              path="/collections/:collectionId"
              element={<CollectionDetailPage />}
            />
          </Routes>
        </MemoryRouter>
      </ToastContext.Provider>
    </QueryClientProvider>
  );
}

describe("CollectionDetailPage", () => {
  it("renders the collection name", async () => {
    renderPage();

    expect(await screen.findByText("Epic Fantasy Reads")).toBeInTheDocument();
  });

  it("renders the collection description", async () => {
    renderPage();

    expect(
      await screen.findByText("My favourite epic fantasy fics")
    ).toBeInTheDocument();
  });

  it("renders back button link", async () => {
    renderPage();

    const backLink = await screen.findByRole("link", { name: "" });
    expect(backLink).toBeInTheDocument();
  });

  it("renders empty state when no fics", async () => {
    renderPage();

    expect(
      await screen.findByText("This collection is empty.")
    ).toBeInTheDocument();
  });
});

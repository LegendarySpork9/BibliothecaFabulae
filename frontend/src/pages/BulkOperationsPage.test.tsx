import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";

vi.mock("../api/fics", () => ({
  getFics: vi.fn().mockResolvedValue({ items: [], total: 0 }),
  getFilterOptions: vi.fn().mockResolvedValue({
    authors: [],
    fandoms: [],
    relationships: [],
    characters: [],
    tags: [],
    ratings: [],
    sources: [],
  }),
}));

vi.mock("../api/tags", () => ({
  getTags: vi.fn().mockResolvedValue([]),
}));

vi.mock("../api/collections", () => ({
  getCollections: vi.fn().mockResolvedValue([]),
}));

vi.mock("../api/bulk", () => ({
  bulkSetFavourite: vi.fn(),
  bulkAddTag: vi.fn(),
  bulkAddToCollection: vi.fn(),
  bulkDeleteFics: vi.fn(),
  bulkDownloadEpub: vi.fn(),
}));

import { BulkOperationsPage } from "./BulkOperationsPage";
import { ToastContext } from "../contexts/ToastContext";

const toastValue = { showToast: vi.fn() };

function renderPage() {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });

  return render(
    <QueryClientProvider client={queryClient}>
      <ToastContext.Provider value={toastValue}>
        <MemoryRouter>
          <BulkOperationsPage />
        </MemoryRouter>
      </ToastContext.Provider>
    </QueryClientProvider>
  );
}

describe("BulkOperationsPage", () => {
  it("renders Bulk Operations heading", () => {
    renderPage();

    expect(screen.getByText("Bulk Operations")).toBeInTheDocument();
  });

  it("renders filter toggle button", () => {
    renderPage();

    expect(screen.getByRole("button", { name: /filters/i })).toBeInTheDocument();
  });

  it("renders Favourite action button", () => {
    renderPage();

    expect(screen.getByRole("button", { name: /^favourite$/i })).toBeInTheDocument();
  });

  it("renders Add Tag action button", () => {
    renderPage();

    expect(screen.getByRole("button", { name: /add tag/i })).toBeInTheDocument();
  });

  it("renders Add to Collection action button", () => {
    renderPage();

    expect(screen.getByRole("button", { name: /add to collection/i })).toBeInTheDocument();
  });

  it("renders Delete action button", () => {
    renderPage();

    expect(screen.getByRole("button", { name: /^delete$/i })).toBeInTheDocument();
  });

  it("shows empty state when no fics", async () => {
    renderPage();

    expect(
      await screen.findByText("No fics in your library.")
    ).toBeInTheDocument();
  });
});

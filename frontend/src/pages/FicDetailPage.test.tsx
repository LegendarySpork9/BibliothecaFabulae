import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";

vi.mock("../api/fics", () => ({
  getFic: vi.fn().mockResolvedValue({
    id: 42,
    title: "The Last Dragon",
    authors: [{ name: "Dragon Writer" }],
    source_site: "ao3",
    is_complete: true,
    is_favourite: false,
    is_source_available: true,
    chapters: [
      { id: 1, chapter_number: 1, title: "Prologue", word_count: 500 },
      { id: 2, chapter_number: 2, title: "Chapter One", word_count: 3000 },
    ],
    fandoms: [{ name: "Dragon Age" }],
    relationships: [],
    characters: [],
    tags: [],
    collections: [],
    rating: "Teen And Up Audiences",
    warnings: null,
    summary: "A story about dragons.",
    language: "en",
    word_count: 3500,
    chapter_count: 2,
    reading_status: null,
    reading_chapter_index: null,
    epub_path: null,
    source_url: "https://archiveofourown.org/works/42",
    date_published: "2026-01-01",
    date_updated: "2026-06-01",
    date_archived: "2026-06-15",
    date_last_synced: null,
    categories: null,
    bookmark_rec: false,
  }),
  getUpdateStatus: vi.fn().mockResolvedValue({
    bulk_running: false,
    checking_fic_ids: [],
  }),
  checkFicUpdate: vi.fn(),
  deleteFic: vi.fn(),
  toggleFavourite: vi.fn(),
  downloadEpub: vi.fn(),
  getChapterContent: vi.fn().mockResolvedValue({
    id: 1,
    chapter_number: 1,
    title: "Prologue",
    word_count: 500,
    content: "<p>Once upon a time...</p>",
  }),
}));

vi.mock("../api/collections", () => ({
  getCollections: vi.fn().mockResolvedValue([]),
}));

vi.mock("../api/tags", () => ({
  getTags: vi.fn().mockResolvedValue([]),
}));

import { FicDetailPage } from "./FicDetailPage";
import { ToastContext } from "../contexts/ToastContext";

const toastValue = { showToast: vi.fn() };

function renderPage() {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });

  return render(
    <QueryClientProvider client={queryClient}>
      <ToastContext.Provider value={toastValue}>
        <MemoryRouter initialEntries={["/library/42"]}>
          <Routes>
            <Route path="/library/:ficId" element={<FicDetailPage />} />
          </Routes>
        </MemoryRouter>
      </ToastContext.Provider>
    </QueryClientProvider>
  );
}

describe("FicDetailPage", () => {
  it("renders fic title", async () => {
    renderPage();

    expect(await screen.findByText("The Last Dragon")).toBeInTheDocument();
  });

  it("renders author name", async () => {
    renderPage();

    expect(await screen.findByText(/Dragon Writer/)).toBeInTheDocument();
  });

  it("renders Read button", async () => {
    renderPage();

    expect(
      await screen.findByRole("link", { name: /read/i })
    ).toBeInTheDocument();
  });

  it("renders favourite heart button", async () => {
    renderPage();

    expect(
      await screen.findByTitle(/add to favourites|remove from favourites/i)
    ).toBeInTheDocument();
  });
});

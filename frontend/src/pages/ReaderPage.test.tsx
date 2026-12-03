import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";

vi.mock("../api/fics", () => ({
  getFic: vi.fn().mockResolvedValue({
    id: 1,
    title: "A Test Fic",
    authors: [{ name: "Author One" }],
    source_site: "ao3",
    is_complete: true,
    is_favourite: false,
    is_source_available: true,
    chapters: [
      { id: 10, chapter_number: 1, title: "Chapter One", word_count: 1000 },
    ],
    fandoms: [],
    relationships: [],
    characters: [],
    tags: [],
    collections: [],
    rating: null,
    warnings: null,
    summary: null,
    language: null,
    word_count: 1000,
    chapter_count: 1,
    reading_status: null,
    reading_chapter_index: null,
    epub_path: null,
    source_url: "https://archiveofourown.org/works/1",
    date_published: null,
    date_updated: null,
    date_archived: "2026-01-01",
    date_last_synced: null,
    categories: null,
    bookmark_rec: false,
  }),
  getReadingPosition: vi.fn().mockResolvedValue(null),
  getChapterContent: vi.fn().mockResolvedValue({
    id: 10,
    chapter_number: 1,
    title: "Chapter One",
    word_count: 1000,
    content: "<p>Test content here.</p>",
  }),
  clearReadingPosition: vi.fn().mockResolvedValue(undefined),
  saveReadingPosition: vi.fn().mockResolvedValue(undefined),
}));

vi.mock("../hooks/useReadingPosition", () => ({
  useReadingPosition: vi.fn(),
}));

import { ReaderPage } from "./ReaderPage";

function renderPage() {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });

  return render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter initialEntries={["/library/1/read"]}>
        <Routes>
          <Route path="/library/:ficId/read" element={<ReaderPage />} />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>
  );
}

describe("ReaderPage", () => {
  it("renders loading state initially", () => {
    renderPage();

    const spinner = document.querySelector(".animate-spin");
    expect(spinner).toBeInTheDocument();
  });

  it("renders fic title once data loads", async () => {
    renderPage();

    expect(await screen.findByText("A Test Fic")).toBeInTheDocument();
  });
});

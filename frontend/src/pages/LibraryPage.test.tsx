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
  getUpdateStatus: vi.fn().mockResolvedValue({
    bulk_running: false,
    checking_fic_ids: [],
  }),
  checkAllFicUpdates: vi.fn(),
  importFic: vi.fn(),
}));

import { LibraryPage } from "./LibraryPage";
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
          <LibraryPage />
        </MemoryRouter>
      </ToastContext.Provider>
    </QueryClientProvider>
  );
}

describe("LibraryPage", () => {
  it("renders library heading", () => {
    renderPage();

    expect(screen.getByText("Library")).toBeInTheDocument();
  });

  it("renders Import button", () => {
    renderPage();

    expect(screen.getByRole("button", { name: /import/i })).toBeInTheDocument();
  });

  it("renders sort dropdown", () => {
    renderPage();

    expect(
      screen.getByRole("combobox")
    ).toBeInTheDocument();
  });

  it("renders Newest First as default sort option", () => {
    renderPage();

    const select = screen.getByRole("combobox");
    expect(select).toHaveValue("-date_archived");
  });

  it("renders filters toggle button", () => {
    renderPage();

    expect(screen.getByRole("button", { name: /filters/i })).toBeInTheDocument();
  });

  it("shows empty state when library is empty", async () => {
    renderPage();

    expect(
      await screen.findByText(/your library is empty/i)
    ).toBeInTheDocument();
  });
});

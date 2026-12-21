import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

vi.mock("../../api/fics", () => ({
  getFilterOptions: vi.fn().mockResolvedValue({
    sources: [],
    authors: [],
    fandoms: [],
    relationships: [],
    characters: [],
    tags: [],
    ratings: [],
  }),
}));

vi.mock("../../api/savedFilters", () => ({
  getSavedFilters: vi.fn().mockResolvedValue([]),
  createSavedFilter: vi.fn().mockResolvedValue({}),
  deleteSavedFilter: vi.fn().mockResolvedValue({}),
}));

import { ToastContext } from "../../contexts/ToastContext";
import { EMPTY_FILTERS, FilterPanel } from "./FilterPanel";

function renderPanel() {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });

  return render(
    <QueryClientProvider client={queryClient}>
      <ToastContext.Provider value={{ showToast: vi.fn() }}>
        <FilterPanel
          filters={{ ...EMPTY_FILTERS }}
          onChange={vi.fn()}
          onClose={vi.fn()}
        />
      </ToastContext.Provider>
    </QueryClientProvider>
  );
}

describe("FilterPanel", () => {
  it("renders the Filters heading", () => {
    renderPanel();

    expect(screen.getByText("Filters")).toBeInTheDocument();
  });

  it("renders Apply Filters and Clear All buttons", () => {
    renderPanel();

    expect(screen.getByText("Apply Filters")).toBeInTheDocument();
    expect(screen.getByText("Clear All")).toBeInTheDocument();
  });

  it("renders filter section titles", () => {
    renderPanel();

    expect(screen.getByText("Text Search")).toBeInTheDocument();
    expect(screen.getByText("Source Site")).toBeInTheDocument();
    expect(screen.getByText("Rating")).toBeInTheDocument();
    expect(screen.getByText("Status")).toBeInTheDocument();
  });
});

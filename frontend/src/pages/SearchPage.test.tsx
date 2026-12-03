import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";

vi.mock("../api/fics", () => ({
  searchFicContent: vi.fn().mockResolvedValue({ items: [], total: 0 }),
}));

import { SearchPage } from "./SearchPage";

function renderPage() {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });

  return render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter>
        <SearchPage />
      </MemoryRouter>
    </QueryClientProvider>
  );
}

describe("SearchPage", () => {
  it("renders Search heading", () => {
    renderPage();

    expect(screen.getByRole("heading", { name: "Search" })).toBeInTheDocument();
  });

  it("renders search input with placeholder", () => {
    renderPage();

    expect(
      screen.getByPlaceholderText("Search for a scene, quote, or keyword...")
    ).toBeInTheDocument();
  });

  it("renders search submit button", () => {
    renderPage();

    expect(screen.getByRole("button", { name: "Search" })).toBeInTheDocument();
  });

  it("renders description text", () => {
    renderPage();

    expect(
      screen.getByText("Search across all chapter content")
    ).toBeInTheDocument();
  });
});

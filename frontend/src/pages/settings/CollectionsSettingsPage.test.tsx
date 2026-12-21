import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";

vi.mock("../../api/collections", () => ({
  getCollections: vi.fn().mockResolvedValue([]),
  createCollection: vi.fn().mockResolvedValue({}),
  deleteCollection: vi.fn().mockResolvedValue(undefined),
}));

import { CollectionsSettingsPage } from "./CollectionsSettingsPage";

function renderPage() {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });

  return render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter>
        <CollectionsSettingsPage />
      </MemoryRouter>
    </QueryClientProvider>
  );
}

describe("CollectionsSettingsPage", () => {
  it("renders User Collections heading", async () => {
    renderPage();

    expect(
      await screen.findByText("User Collections")
    ).toBeInTheDocument();
  });

  it("shows empty state for user collections", async () => {
    renderPage();

    expect(
      await screen.findByText("No user collections yet.")
    ).toBeInTheDocument();
  });

  it("renders create form with input and button", async () => {
    renderPage();

    expect(
      await screen.findByPlaceholderText("Collection name...")
    ).toBeInTheDocument();
    expect(screen.getByText("Create")).toBeInTheDocument();
  });
});

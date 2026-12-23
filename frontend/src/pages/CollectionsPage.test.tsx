import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";

vi.mock("../api/collections", () => ({
  getCollections: vi.fn().mockResolvedValue([
    {
      id: 1,
      name: "AO3 Bookmarks",
      description: null,
      sort_order: 0,
      collection_type: "source",
      source_site: "ao3",
      source_id: null,
      source_url: null,
      metadata: null,
      filter_rule: null,
      cover_image_url: null,
      fic_count: 5,
      is_favourite: false,
      created_at: null,
    },
    {
      id: 2,
      name: "My Favourites",
      description: null,
      sort_order: 1,
      collection_type: "user",
      source_site: null,
      source_id: null,
      source_url: null,
      metadata: null,
      filter_rule: null,
      cover_image_url: null,
      fic_count: 3,
      is_favourite: false,
      created_at: null,
    },
    {
      id: 3,
      name: "Complete Epics",
      description: "All complete fics",
      sort_order: 0,
      collection_type: "smart",
      source_site: null,
      source_id: null,
      source_url: null,
      metadata: null,
      filter_rule: '{"is_complete":"true"}',
      cover_image_url: null,
      fic_count: 10,
      is_favourite: false,
      created_at: null,
    },
  ]),
  toggleCollectionFavourite: vi.fn().mockResolvedValue({ is_favourite: true }),
}));

vi.mock("../hooks/useToast", () => ({
  useToast: () => ({
    showToast: vi.fn(),
  }),
}));

import { CollectionsPage } from "./CollectionsPage";

function renderPage() {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });

  return render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter>
        <CollectionsPage />
      </MemoryRouter>
    </QueryClientProvider>
  );
}

describe("CollectionsPage", () => {
  it("renders Collections heading", () => {
    renderPage();

    expect(screen.getByText("Collections")).toBeInTheDocument();
  });

  it("renders New Collection button", () => {
    renderPage();

    expect(screen.getByText("New Collection")).toBeInTheDocument();
  });

  it("renders source collection name", async () => {
    renderPage();

    expect(await screen.findByText("AO3 Bookmarks")).toBeInTheDocument();
  });

  it("renders user collection name", async () => {
    renderPage();

    expect(await screen.findByText("My Favourites")).toBeInTheDocument();
  });

  it("renders source badge for source collection", async () => {
    renderPage();

    expect(await screen.findByText("AO3")).toBeInTheDocument();
  });

  it("renders User badge for user collection", async () => {
    renderPage();

    expect(await screen.findByText("User")).toBeInTheDocument();
  });

  it("renders smart collection name", async () => {
    renderPage();

    expect(await screen.findByText("Complete Epics")).toBeInTheDocument();
  });

  it("renders Smart badge for smart collection", async () => {
    renderPage();

    expect(await screen.findByText("Smart")).toBeInTheDocument();
  });

  it("renders Smart Collections section heading", async () => {
    renderPage();

    expect(await screen.findByText("Smart Collections")).toBeInTheDocument();
  });
});

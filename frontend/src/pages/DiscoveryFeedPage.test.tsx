import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";

vi.mock("../api/scanner", () => ({
  getDiscoveries: vi.fn().mockResolvedValue({
    items: [
      {
        id: 1,
        scanner_tag: "ao3:A/B",
        source_site: "ao3",
        source_id: "12345",
        source_url: "https://archiveofourown.org/works/12345",
        title: "Test Discovery",
        authors: ["Author One"],
        summary: "A test work",
        word_count: 50000,
        chapter_count: "10/?",
        is_complete: false,
        rating: "Teen",
        is_restricted: false,
        date_posted: "2026-12-01T00:00:00",
        is_archived: false,
        is_dismissed: false,
        archived_fic_id: null,
        enrichment_status: "enriched",
        enrichment_error: null,
        created_at: "2026-12-20T00:00:00",
      },
    ],
    total: 1,
  }),
  getDiscoveryStats: vi.fn().mockResolvedValue([
    { scanner_tag: "ao3:A/B", total: 1, pending: 0, archived: 0, dismissed: 0, new: 1 },
  ]),
  archiveDiscovery: vi.fn(),
  dismissDiscovery: vi.fn(),
  triggerPoll: vi.fn().mockResolvedValue({ new_discoveries: 0, enriched: 0 }),
  bulkArchive: vi.fn(),
  bulkDismiss: vi.fn(),
}));

import { DiscoveryFeedPage } from "./DiscoveryFeedPage";

function renderPage() {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });

  return render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter>
        <DiscoveryFeedPage />
      </MemoryRouter>
    </QueryClientProvider>
  );
}

describe("DiscoveryFeedPage", () => {
  it("renders the page title", () => {
    renderPage();
    expect(screen.getByText("New Works Feed")).toBeInTheDocument();
  });

  it("renders the poll now button", () => {
    renderPage();
    expect(screen.getByText("Poll Now")).toBeInTheDocument();
  });

  it("renders discovery items", async () => {
    renderPage();
    expect(await screen.findByText("Test Discovery")).toBeInTheDocument();
    expect(await screen.findByText("by Author One")).toBeInTheDocument();
  });
});

import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";

vi.mock("../api/scanner", () => ({
  getScannerConfig: vi.fn().mockResolvedValue({
    config_path: "/path/config.json",
    config_exists: true,
    storage_mode: "sqlite",
    sqlite_path: "/db/bf.db",
  }),
  getTrackedTags: vi.fn().mockResolvedValue([
    { index: 0, site: "ao3", tag: "Character A/Character B", track_from: "2026-01-01T00:00:00Z", display_name: "" },
    { index: 1, site: "wattpad", tag: "drarry", track_from: "2026-06-01T00:00:00Z", display_name: "Drarry" },
  ]),
  getScannerSites: vi.fn().mockResolvedValue([
    { key: "ao3", name: "AO3", tier: 1, tier_label: "Stable", tag_format: "A/B", tag_help: "" },
  ]),
  deleteTrackedTag: vi.fn(),
  addTrackedTag: vi.fn(),
}));

import { TrackedTagsPage } from "./TrackedTagsPage";

function renderPage() {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });

  return render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter>
        <TrackedTagsPage />
      </MemoryRouter>
    </QueryClientProvider>
  );
}

describe("TrackedTagsPage", () => {
  it("renders the page title", () => {
    renderPage();
    expect(screen.getByText("Tracked Tags")).toBeInTheDocument();
  });

  it("renders the add tag button", () => {
    renderPage();
    expect(screen.getByText("Add Tag")).toBeInTheDocument();
  });

  it("renders tracked tags", async () => {
    renderPage();
    expect(await screen.findByText("Character A/Character B")).toBeInTheDocument();
    expect(await screen.findByText("Drarry")).toBeInTheDocument();
  });
});

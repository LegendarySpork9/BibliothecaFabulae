import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";

vi.mock("../api/fics", () => ({
  getDownloads: vi.fn().mockResolvedValue({
    items: [],
    total: 0,
    avg_seconds_per_chapter: {},
  }),
  clearCompletedDownloads: vi.fn().mockResolvedValue({ cleared: 0 }),
  clearAllDownloads: vi.fn().mockResolvedValue({ cleared: 0 }),
}));

import { DownloadsPage } from "./DownloadsPage";

function renderPage() {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });

  return render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter>
        <DownloadsPage />
      </MemoryRouter>
    </QueryClientProvider>
  );
}

describe("DownloadsPage", () => {
  it("renders Downloads heading", async () => {
    renderPage();

    expect(await screen.findByText("Downloads")).toBeInTheDocument();
  });

  it("shows empty state when no downloads", async () => {
    renderPage();

    expect(await screen.findByText("No downloads yet.")).toBeInTheDocument();
  });

  it("renders status filter buttons", async () => {
    renderPage();

    expect(await screen.findByText("All")).toBeInTheDocument();
    expect(screen.getByText("Queued")).toBeInTheDocument();
    expect(screen.getByText("Downloading")).toBeInTheDocument();
    expect(screen.getByText("Complete")).toBeInTheDocument();
    expect(screen.getByText("Failed")).toBeInTheDocument();
  });
});

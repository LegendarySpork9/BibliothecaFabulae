import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

vi.mock("../api/fics", () => ({
  getSupportedSites: vi.fn().mockResolvedValue([]),
}));

import { SitesPage } from "./SitesPage";

function renderPage() {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });

  return render(
    <QueryClientProvider client={queryClient}>
      <SitesPage />
    </QueryClientProvider>
  );
}

describe("SitesPage", () => {
  it("renders Supported Sites heading", async () => {
    renderPage();

    expect(
      await screen.findByText("Supported Sites")
    ).toBeInTheDocument();
  });

  it("shows search input", async () => {
    renderPage();

    expect(
      await screen.findByPlaceholderText("Search sites...")
    ).toBeInTheDocument();
  });

  it("shows empty state when no sites match", async () => {
    renderPage();

    expect(await screen.findByText("No sites found.")).toBeInTheDocument();
  });
});

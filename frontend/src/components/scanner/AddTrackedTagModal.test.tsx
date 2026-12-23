import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";

vi.mock("../../api/scanner", () => ({
  getScannerSites: vi.fn().mockResolvedValue([
    { key: "ao3", name: "AO3", tier: 1, tier_label: "Stable", tag_format: "A/B", tag_help: "Use AO3 format" },
    { key: "wattpad", name: "Wattpad", tier: 2, tier_label: "Experimental", tag_format: "tag", tag_help: "Freeform" },
  ]),
  addTrackedTag: vi.fn(),
}));

import { AddTrackedTagModal } from "./AddTrackedTagModal";

function renderModal(open = true) {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });

  return render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter>
        <AddTrackedTagModal open={open} onClose={vi.fn()} />
      </MemoryRouter>
    </QueryClientProvider>
  );
}

describe("AddTrackedTagModal", () => {
  it("renders nothing when closed", () => {
    const { container } = renderModal(false);
    expect(container.innerHTML).toBe("");
  });

  it("renders site selection when open", async () => {
    renderModal();
    expect(screen.getByText("Add Tracked Tag")).toBeInTheDocument();
    expect(await screen.findByText("AO3")).toBeInTheDocument();
    expect(await screen.findByText("Wattpad")).toBeInTheDocument();
  });

  it("shows tier badges", async () => {
    renderModal();
    expect(await screen.findByText("Stable")).toBeInTheDocument();
    expect(await screen.findByText("Experimental")).toBeInTheDocument();
  });
});

import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

vi.mock("../../api/sources", () => ({
  getSources: vi.fn().mockResolvedValue([]),
}));

vi.mock("../../api/sync", () => ({
  getSyncState: vi.fn().mockResolvedValue({}),
  triggerSync: vi.fn().mockResolvedValue({}),
  cancelSync: vi.fn().mockResolvedValue({}),
}));

vi.mock("../../components/sources/SyncStatusCard", () => ({
  SyncStatusCard: () => null,
}));

import { SyncSettingsPage } from "./SyncSettingsPage";

function renderPage() {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });

  return render(
    <QueryClientProvider client={queryClient}>
      <SyncSettingsPage />
    </QueryClientProvider>
  );
}

describe("SyncSettingsPage", () => {
  it("renders description text", async () => {
    renderPage();

    expect(
      await screen.findByText(
        "View sync status and trigger manual syncs for your configured sources."
      )
    ).toBeInTheDocument();
  });

  it("shows empty state when no enabled sources", async () => {
    renderPage();

    expect(
      await screen.findByText(
        "No enabled sources. Enable a source in the Sources settings to sync bookmarks."
      )
    ).toBeInTheDocument();
  });
});

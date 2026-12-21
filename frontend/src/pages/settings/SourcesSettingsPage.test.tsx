import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

vi.mock("../../api/sources", () => ({
  getSources: vi.fn().mockResolvedValue([]),
  getSupportedSites: vi.fn().mockResolvedValue([]),
  createSource: vi.fn().mockResolvedValue({}),
  deleteSource: vi.fn().mockResolvedValue(undefined),
  updateSource: vi.fn().mockResolvedValue({}),
  updateSourceAuth: vi.fn().mockResolvedValue({}),
  updateSourceConfig: vi.fn().mockResolvedValue({}),
  validateSourceAuth: vi.fn().mockResolvedValue({}),
}));

vi.mock("../../components/sources/AddSourceModal", () => ({
  AddSourceModal: () => null,
}));

vi.mock("../../components/sources/EditConfigModal", () => ({
  EditConfigModal: () => null,
}));

vi.mock("../../components/sources/EditSourceAuthModal", () => ({
  EditSourceAuthModal: () => null,
}));

vi.mock("../../components/sources/SourceCard", () => ({
  SourceCard: () => null,
}));

import { SourcesSettingsPage } from "./SourcesSettingsPage";

function renderPage() {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });

  return render(
    <QueryClientProvider client={queryClient}>
      <SourcesSettingsPage />
    </QueryClientProvider>
  );
}

describe("SourcesSettingsPage", () => {
  it("renders description text", async () => {
    renderPage();

    expect(
      await screen.findByText(
        "Configure source sites for downloading and syncing fanfiction."
      )
    ).toBeInTheDocument();
  });

  it("renders Add Source button", async () => {
    renderPage();

    expect(await screen.findByText("Add Source")).toBeInTheDocument();
  });

  it("shows empty state when no sources", async () => {
    renderPage();

    expect(
      await screen.findByText(
        "No sources configured yet. Add a source to get started."
      )
    ).toBeInTheDocument();
  });
});

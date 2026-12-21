import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

vi.mock("../../api/dialogue", () => ({
  getSpeakerAliases: vi.fn().mockResolvedValue([]),
  deleteSpeakerAlias: vi.fn().mockResolvedValue(undefined),
}));

vi.mock("../../hooks/useToast", () => ({
  useToast: () => ({
    showToast: vi.fn(),
  }),
}));

import { SpeakerAliasesPage } from "./SpeakerAliasesPage";

function renderPage() {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });

  return render(
    <QueryClientProvider client={queryClient}>
      <SpeakerAliasesPage />
    </QueryClientProvider>
  );
}

describe("SpeakerAliasesPage", () => {
  it("renders Speaker Aliases heading", async () => {
    renderPage();

    expect(
      await screen.findByText("Speaker Aliases")
    ).toBeInTheDocument();
  });

  it("shows empty state when no aliases", async () => {
    renderPage();

    expect(
      await screen.findByText(
        "No speaker aliases yet. Create them in the reader's attribution panel."
      )
    ).toBeInTheDocument();
  });

  it("has search input", async () => {
    renderPage();

    await screen.findByText("Speaker Aliases");

    expect(
      screen.getByPlaceholderText("Filter by alias or character name...")
    ).toBeInTheDocument();
  });
});

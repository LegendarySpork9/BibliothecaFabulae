import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

vi.mock("../../api/pronunciation", () => ({
  listOverrides: vi.fn().mockResolvedValue([]),
  createOverride: vi.fn().mockResolvedValue({}),
  deleteOverride: vi.fn().mockResolvedValue(undefined),
}));

vi.mock("../../hooks/useToast", () => ({
  useToast: () => ({
    showToast: vi.fn(),
  }),
}));

import { PronunciationPage } from "./PronunciationPage";

function renderPage() {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });

  return render(
    <QueryClientProvider client={queryClient}>
      <PronunciationPage />
    </QueryClientProvider>
  );
}

describe("PronunciationPage", () => {
  it("renders Pronunciation Overrides heading", async () => {
    renderPage();

    expect(
      await screen.findByText("Pronunciation Overrides")
    ).toBeInTheDocument();
  });

  it("shows Word and Pronounce as input fields", async () => {
    renderPage();

    await screen.findByText("Pronunciation Overrides");

    expect(screen.getByPlaceholderText("e.g. Kara")).toBeInTheDocument();
    expect(screen.getByPlaceholderText("e.g. Karah")).toBeInTheDocument();
  });

  it("shows empty state when no overrides", async () => {
    renderPage();

    expect(
      await screen.findByText(
        "No pronunciation overrides yet. Add one above when XTTS mispronounces a word."
      )
    ).toBeInTheDocument();
  });
});

import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { MemoryRouter } from "react-router-dom";

vi.mock("../api/voiceProfiles", () => ({
  getAllCharacterVoices: vi.fn().mockResolvedValue([]),
  listVoiceProfiles: vi.fn().mockResolvedValue([]),
  assignVoiceToCharacter: vi.fn().mockResolvedValue(undefined),
  removeCharacterVoice: vi.fn().mockResolvedValue(undefined),
}));

vi.mock("../api/dialogue", () => ({
  updateCharacterGender: vi.fn().mockResolvedValue({}),
}));

vi.mock("../hooks/useToast", () => ({
  useToast: () => ({
    showToast: vi.fn(),
  }),
}));

import { CharactersPage } from "./CharactersPage";

function renderPage() {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });

  return render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter>
        <CharactersPage />
      </MemoryRouter>
    </QueryClientProvider>
  );
}

describe("CharactersPage", () => {
  it("renders Characters heading", async () => {
    renderPage();

    expect(await screen.findByText("Characters")).toBeInTheDocument();
  });

  it("shows search input", async () => {
    renderPage();

    await screen.findByText("Characters");

    expect(
      screen.getByPlaceholderText("Search characters...")
    ).toBeInTheDocument();
  });

  it("shows empty state when no characters", async () => {
    renderPage();

    expect(
      await screen.findByText("No characters in your library yet.")
    ).toBeInTheDocument();
  });
});

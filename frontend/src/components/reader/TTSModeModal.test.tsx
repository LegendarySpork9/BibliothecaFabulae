import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";

vi.mock("../../api/audio", () => ({
  getCharacterReadiness: vi.fn().mockResolvedValue({
    gpu_available: false,
    gpu_status: "offline",
    mode: "disabled",
    characters_in_chapter: [],
    profiles_needed: 0,
    profiles_assigned: 0,
    can_generate: false,
    reason: "not_configured",
  }),
  getVoices: vi.fn().mockResolvedValue([]),
  previewVoice: vi.fn().mockResolvedValue(new Blob()),
}));

import { TTSModeModal } from "./TTSModeModal";

const noop = () => {};

function renderModal(overrides: Partial<Parameters<typeof TTSModeModal>[0]> = {}) {
  const defaults = {
    isCached: false,
    isGenderedCached: false,
    isCharacterCached: false,
    edgeVoice: "en-US-GuyNeural",
    onEdgeVoiceChange: noop,
    onSelectBrowser: noop,
    onSelectServer: noop,
    onRegenerateServer: noop,
    onSelectGendered: noop,
    onRegenerateGendered: noop,
    onSelectCharacter: noop,
    onRegenerateCharacter: noop,
    onClose: noop,
    genderedNarrator: "en-US-GuyNeural",
    genderedMale: "en-US-GuyNeural",
    genderedFemale: "en-US-JennyNeural",
    onGenderedNarratorChange: noop,
    onGenderedMaleChange: noop,
    onGenderedFemaleChange: noop,
    ficId: 1,
    chapterId: 10,
    ...overrides,
  };

  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });

  return render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter>
        <TTSModeModal {...defaults} />
      </MemoryRouter>
    </QueryClientProvider>
  );
}

describe("TTSModeModal", () => {
  it("renders all 4 mode columns", async () => {
    renderModal();

    expect(await screen.findByText("Browser TTS")).toBeInTheDocument();
    expect(screen.getByText("Basic")).toBeInTheDocument();
    expect(screen.getByText("Gendered")).toBeInTheDocument();
    expect(screen.getByText("Character Voices")).toBeInTheDocument();
  });

  it("shows 'Not configured' badge when character voice is disabled", async () => {
    renderModal();

    expect(await screen.findByText("Not configured")).toBeInTheDocument();
  });

  it("shows experimental quality warning text", async () => {
    renderModal();

    expect(
      await screen.findByText(
        /Experimental — quality varies/
      )
    ).toBeInTheDocument();
  });

  it("renders close button", async () => {
    renderModal();

    expect(await screen.findByText("Text-to-Speech")).toBeInTheDocument();
    const closeButton = screen.getByRole("button", { name: "" });
    expect(closeButton).toBeInTheDocument();
  });
});

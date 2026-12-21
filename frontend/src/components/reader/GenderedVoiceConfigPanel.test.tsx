import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

vi.mock("../../api/audio", () => ({
  getVoices: vi.fn().mockResolvedValue([]),
  previewVoice: vi.fn().mockResolvedValue(new Blob()),
}));

import { GenderedVoiceConfigPanel } from "./GenderedVoiceConfigPanel";

function renderPanel() {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });

  return render(
    <QueryClientProvider client={queryClient}>
      <GenderedVoiceConfigPanel
        narratorVoice=""
        maleVoice=""
        femaleVoice=""
        onNarratorChange={vi.fn()}
        onMaleChange={vi.fn()}
        onFemaleChange={vi.fn()}
      />
    </QueryClientProvider>
  );
}

describe("GenderedVoiceConfigPanel", () => {
  it("renders the Narrator voice label", () => {
    renderPanel();

    expect(screen.getByText("Narrator voice")).toBeInTheDocument();
  });

  it("renders the Male dialogue voice label", () => {
    renderPanel();

    expect(screen.getByText("Male dialogue voice")).toBeInTheDocument();
  });

  it("renders the Female dialogue voice label", () => {
    renderPanel();

    expect(screen.getByText("Female dialogue voice")).toBeInTheDocument();
  });
});

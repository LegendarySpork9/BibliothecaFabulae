import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

vi.mock("../../api/audio", () => ({
  getVoices: vi.fn().mockResolvedValue([
    {
      short_name: "en-US-GuyNeural",
      friendly_name: "Guy",
      locale: "en-US",
      gender: "Male",
    },
    {
      short_name: "en-US-JennyNeural",
      friendly_name: "Jenny",
      locale: "en-US",
      gender: "Female",
    },
  ]),
  previewVoice: vi.fn().mockResolvedValue(new Blob()),
}));

import { VoiceSelector } from "./VoiceSelector";

function renderSelector(overrides: Partial<Parameters<typeof VoiceSelector>[0]> = {}) {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });

  const defaults = {
    value: "en-US-GuyNeural",
    onChange: vi.fn(),
    ...overrides,
  };

  return render(
    <QueryClientProvider client={queryClient}>
      <VoiceSelector {...defaults} />
    </QueryClientProvider>
  );
}

describe("VoiceSelector", () => {
  it("renders with compact mode", async () => {
    renderSelector({ compact: true });

    const select = await screen.findByRole("combobox");
    expect(select).toBeInTheDocument();
  });

  it("shows current voice value in compact mode", async () => {
    renderSelector({ compact: true, value: "en-US-GuyNeural" });

    const select = await screen.findByRole("combobox");
    expect(select).toHaveValue("en-US-GuyNeural");
  });
});

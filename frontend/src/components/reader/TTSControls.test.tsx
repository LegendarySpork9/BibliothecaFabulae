import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

vi.mock("../../api/audio", () => ({
  getVoices: vi.fn().mockResolvedValue([]),
  previewVoice: vi.fn().mockResolvedValue(new Blob()),
}));

import { TTSControls } from "./TTSControls";

import type { UseTTSReturn } from "../../hooks/useTTS";

const noop = () => {};

function makeTTS(overrides: Partial<UseTTSReturn> = {}): UseTTSReturn {
  return {
    isSupported: true,
    isPlaying: false,
    isPaused: false,
    currentParagraph: 0,
    availableVoices: [],
    play: noop,
    pause: noop,
    resume: noop,
    stop: noop,
    skipForward: noop,
    skipBackward: noop,
    ...overrides,
  };
}

function renderControls(overrides: Partial<Parameters<typeof TTSControls>[0]> = {}) {
  const defaults = {
    tts: makeTTS(),
    voiceURI: null,
    rate: 1,
    onVoiceChange: noop,
    onRateChange: noop,
    onClose: noop,
    ...overrides,
  };

  return render(<TTSControls {...defaults} />);
}

describe("TTSControls", () => {
  it("renders 'Character' label for character audio type", () => {
    renderControls({ mode: "server", audioType: "character", onSwitchMode: noop });

    expect(screen.getByText("Character")).toBeInTheDocument();
  });

  it("renders 'Gendered' label for gendered audio type", () => {
    renderControls({ mode: "server", audioType: "gendered", onSwitchMode: noop });

    expect(screen.getByText("Gendered")).toBeInTheDocument();
  });

  it("renders play button when not playing", () => {
    renderControls();

    expect(screen.getByTitle("Play")).toBeInTheDocument();
  });

  it("renders pause button when playing", () => {
    renderControls({ tts: makeTTS({ isPlaying: true }) });

    expect(screen.getByTitle("Pause")).toBeInTheDocument();
  });
});

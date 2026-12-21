import { renderHook } from "@testing-library/react";
import { describe, expect, it, vi, beforeAll, beforeEach } from "vitest";

const mockGetVoices = vi.fn().mockReturnValue([]);
const mockCancel = vi.fn();
const mockPause = vi.fn();
const mockResume = vi.fn();
const mockSpeak = vi.fn();
const mockAddEventListener = vi.fn();
const mockRemoveEventListener = vi.fn();

beforeAll(() => {
  Object.defineProperty(window, "speechSynthesis", {
    value: {
      getVoices: mockGetVoices,
      cancel: mockCancel,
      pause: mockPause,
      resume: mockResume,
      speak: mockSpeak,
      speaking: false,
      paused: false,
      addEventListener: mockAddEventListener,
      removeEventListener: mockRemoveEventListener,
    },
    writable: true,
    configurable: true,
  });
});

beforeEach(() => {
  vi.clearAllMocks();
});

describe("useTTS", () => {
  const defaultProps = {
    contentRef: { current: document.createElement("div") },
    contentLoaded: true,
    chapterIndex: 0,
    totalChapters: 5,
    voiceURI: null,
    rate: 1.0,
    onChapterAdvance: vi.fn(),
    onParagraphChange: vi.fn(),
  };

  it("exports useTTS as a function", async () => {
    const mod = await import("./useTTS");
    expect(typeof mod.useTTS).toBe("function");
  });

  it("exposes play, pause, resume, stop, skip functions", async () => {
    const { useTTS } = await import("./useTTS");
    const { result } = renderHook(() => useTTS(defaultProps));

    expect(typeof result.current.play).toBe("function");
    expect(typeof result.current.pause).toBe("function");
    expect(typeof result.current.resume).toBe("function");
    expect(typeof result.current.stop).toBe("function");
    expect(typeof result.current.skipForward).toBe("function");
    expect(typeof result.current.skipBackward).toBe("function");
  });

  it("returns initial playback state", async () => {
    const { useTTS } = await import("./useTTS");
    const { result } = renderHook(() => useTTS(defaultProps));

    expect(result.current.isPlaying).toBe(false);
    expect(result.current.isPaused).toBe(false);
    expect(result.current.currentParagraph).toBe(0);
  });
});

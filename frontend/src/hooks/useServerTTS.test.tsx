import { renderHook } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import type { ReactNode } from "react";
import { describe, expect, it, vi } from "vitest";

vi.mock("../api/audio", () => ({
  getAudioFileBlob: vi.fn(),
  getChapterAudioCache: vi.fn().mockRejectedValue(new Error("not cached")),
  getJobStatus: vi.fn(),
  startGeneration: vi.fn(),
}));

import { useServerTTS } from "./useServerTTS";

function wrapper({ children }: { children: ReactNode }) {
  const qc = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return <QueryClientProvider client={qc}>{children}</QueryClientProvider>;
}

describe("useServerTTS", () => {
  const defaultProps = {
    ficId: 1,
    chapterId: 10,
    nextChapterId: 11,
    contentRef: { current: document.createElement("div") },
    contentLoaded: true,
    chapterIndex: 0,
    totalChapters: 5,
    voiceShortName: "en-US-AriaNeural",
    rate: 1.0,
    audioType: "basic" as const,
    onChapterAdvance: vi.fn(),
    onParagraphChange: vi.fn(),
  };

  it("returns correct initial state", () => {
    const { result } = renderHook(() => useServerTTS(defaultProps), {
      wrapper,
    });

    expect(result.current.isSupported).toBe(true);
    expect(result.current.isPlaying).toBe(false);
    expect(result.current.isPaused).toBe(false);
    expect(result.current.currentParagraph).toBe(0);
    expect(result.current.availableVoices).toEqual([]);
    expect(result.current.generationProgress).toBeNull();
    expect(result.current.errorMessage).toBeNull();
  });

  it("exposes play, pause, resume, stop, skip functions", () => {
    const { result } = renderHook(() => useServerTTS(defaultProps), {
      wrapper,
    });

    expect(typeof result.current.play).toBe("function");
    expect(typeof result.current.pause).toBe("function");
    expect(typeof result.current.resume).toBe("function");
    expect(typeof result.current.stop).toBe("function");
    expect(typeof result.current.skipForward).toBe("function");
    expect(typeof result.current.skipBackward).toBe("function");
    expect(typeof result.current.generateAudio).toBe("function");
  });

  it("starts with idle generation status", () => {
    const { result } = renderHook(() => useServerTTS(defaultProps), {
      wrapper,
    });

    expect(result.current.generationStatus).toBe("idle");
  });
});

import { act, renderHook } from "@testing-library/react";
import { describe, expect, it, vi, beforeEach } from "vitest";

import {
  useReaderSettings,
  FONT_SIZE_CLASSES,
  FONT_FAMILY_CLASSES,
  LINE_SPACING_CLASSES,
  WIDTH_CLASSES,
  THEME_CLASSES,
} from "./useReaderSettings";

const mockLocalStorage = (() => {
  let store: Record<string, string> = {};
  return {
    getItem: vi.fn((key: string) => store[key] ?? null),
    setItem: vi.fn((key: string, value: string) => {
      store[key] = value;
    }),
    clear: () => {
      store = {};
    },
  };
})();

Object.defineProperty(window, "localStorage", { value: mockLocalStorage });

beforeEach(() => {
  mockLocalStorage.clear();
  mockLocalStorage.getItem.mockClear();
  mockLocalStorage.setItem.mockClear();
});

describe("useReaderSettings", () => {
  it("returns default settings when localStorage is empty", () => {
    const { result } = renderHook(() => useReaderSettings());

    expect(result.current.settings).toEqual({
      fontSize: "medium",
      fontFamily: "serif",
      lineSpacing: "normal",
      theme: "dark",
      width: "medium",
      ttsVoiceURI: null,
      ttsRate: 1.0,
      ttsMode: null,
      ttsEdgeVoice: "en-US-AriaNeural",
      ttsAudioType: "basic",
      ttsGenderedNarrator: "en-US-AriaNeural",
      ttsGenderedMale: "en-US-GuyNeural",
      ttsGenderedFemale: "en-US-JennyNeural",
    });
  });

  it("loads settings from localStorage", () => {
    mockLocalStorage.getItem.mockReturnValueOnce(
      JSON.stringify({ fontSize: "large", theme: "sepia" })
    );

    const { result } = renderHook(() => useReaderSettings());

    expect(result.current.settings.fontSize).toBe("large");
    expect(result.current.settings.theme).toBe("sepia");
    expect(result.current.settings.fontFamily).toBe("serif");
  });

  it("updateSetting persists to localStorage", () => {
    const { result } = renderHook(() => useReaderSettings());

    act(() => {
      result.current.updateSetting("fontSize", "xlarge");
    });

    expect(result.current.settings.fontSize).toBe("xlarge");
    expect(mockLocalStorage.setItem).toHaveBeenCalledWith(
      "reader-settings",
      expect.stringContaining('"fontSize":"xlarge"')
    );
  });

  it("exports class-name maps for all settings", () => {
    expect(FONT_SIZE_CLASSES.medium).toBe("text-base");
    expect(FONT_FAMILY_CLASSES.serif).toBe("font-serif");
    expect(LINE_SPACING_CLASSES.normal).toBe("leading-relaxed");
    expect(WIDTH_CLASSES.medium).toBe("max-w-4xl");
    expect(THEME_CLASSES.dark).toBe("bg-gray-900 text-gray-100");
  });
});

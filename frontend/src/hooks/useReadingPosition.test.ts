import { renderHook } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

const { mockSaveReadingPosition } = vi.hoisted(() => ({
  mockSaveReadingPosition: vi.fn().mockResolvedValue(undefined),
}));

vi.mock("../api/fics", () => ({
  saveReadingPosition: mockSaveReadingPosition,
}));

import { useReadingPosition } from "./useReadingPosition";

describe("useReadingPosition", () => {
  it("renders without error when disabled", () => {
    const contentRef = { current: document.createElement("div") };

    expect(() => {
      renderHook(() =>
        useReadingPosition({
          ficId: 1,
          chapterIndex: 0,
          contentRef,
          enabled: false,
          contentLoaded: false,
          isLastChapter: false,
        })
      );
    }).not.toThrow();
  });

  it("renders without error when enabled but content not loaded", () => {
    const contentRef = { current: document.createElement("div") };

    expect(() => {
      renderHook(() =>
        useReadingPosition({
          ficId: 1,
          chapterIndex: 0,
          contentRef,
          enabled: true,
          contentLoaded: false,
          isLastChapter: false,
        })
      );
    }).not.toThrow();
  });

  it("does not call saveReadingPosition when disabled", () => {
    const contentRef = { current: document.createElement("div") };

    renderHook(() =>
      useReadingPosition({
        ficId: 1,
        chapterIndex: 0,
        contentRef,
        enabled: false,
        contentLoaded: true,
        isLastChapter: false,
      })
    );

    expect(mockSaveReadingPosition).not.toHaveBeenCalled();
  });
});

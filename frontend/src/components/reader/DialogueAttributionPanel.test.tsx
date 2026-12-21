import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

vi.mock("../../api/dialogue", () => ({
  getChapterAttributions: vi.fn().mockResolvedValue([]),
  getChapterNlpStatus: vi.fn().mockResolvedValue({ status: "complete" }),
  getUnresolvedSpeakers: vi.fn().mockResolvedValue([]),
  processChapterDialogue: vi.fn().mockResolvedValue({ status: "complete" }),
  bulkUpdateAttributions: vi.fn().mockResolvedValue({ updated: 0 }),
  updateAttribution: vi.fn().mockResolvedValue({}),
  createSpeakerAlias: vi.fn().mockResolvedValue(undefined),
}));

vi.mock("../../api/voiceProfiles", () => ({
  getFicCharacterVoices: vi.fn().mockResolvedValue([]),
}));

import { DialogueAttributionPanel } from "./DialogueAttributionPanel";

const noop = () => {};

function renderPanel(overrides: Partial<Parameters<typeof DialogueAttributionPanel>[0]> = {}) {
  const defaults = {
    chapterId: 10,
    chapterTitle: "Chapter One",
    paragraphs: ["Hello world", "She said goodbye"],
    ficId: 1,
    onClose: noop,
    onAttributionsChanged: noop,
    ...overrides,
  };

  return render(<DialogueAttributionPanel {...defaults} />);
}

describe("DialogueAttributionPanel", () => {
  it("renders panel heading", async () => {
    renderPanel();

    expect(await screen.findByText("Dialogue Attribution")).toBeInTheDocument();
  });

  it("shows the chapter title", async () => {
    renderPanel({ chapterTitle: "The Beginning" });

    expect(await screen.findByText("The Beginning")).toBeInTheDocument();
  });

  it("has close button", async () => {
    renderPanel();

    await screen.findByText("Dialogue Attribution");
    const buttons = screen.getAllByRole("button");
    const closeButton = buttons.find((btn) =>
      btn.getAttribute("class")?.includes("hover:text-gray-200")
    );
    expect(closeButton).toBeDefined();
  });
});

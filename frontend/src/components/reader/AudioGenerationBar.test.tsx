import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { AudioGenerationBar } from "./AudioGenerationBar";

function renderBar(overrides: Partial<Parameters<typeof AudioGenerationBar>[0]> = {}) {
  const defaults = {
    status: "generating" as const,
    progress: { completed: 3, total: 10 },
    errorMessage: null,
    ...overrides,
  };

  return render(<AudioGenerationBar {...defaults} />);
}

describe("AudioGenerationBar", () => {
  it("renders progress bar when generating", () => {
    renderBar();

    expect(screen.getByText("3 / 10 paragraphs")).toBeInTheDocument();
  });

  it("shows generation status text when starting", () => {
    renderBar({ progress: null });

    expect(screen.getByText("Starting...")).toBeInTheDocument();
  });

  it("renders nothing when idle", () => {
    const { container } = renderBar({ status: "idle" });

    expect(container.innerHTML).toBe("");
  });

  it("shows error message when status is error", () => {
    renderBar({ status: "error", errorMessage: "Something went wrong" });

    expect(screen.getByText("Something went wrong")).toBeInTheDocument();
  });
});

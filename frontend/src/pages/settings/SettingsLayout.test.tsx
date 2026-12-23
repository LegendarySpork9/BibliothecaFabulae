import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it } from "vitest";

import { SettingsLayout } from "./SettingsLayout";

function renderSettings() {
  return render(
    <MemoryRouter>
      <SettingsLayout />
    </MemoryRouter>
  );
}

describe("SettingsLayout", () => {
  it("renders Settings heading", () => {
    renderSettings();

    expect(screen.getByText("Settings")).toBeInTheDocument();
  });

  it("renders all 16 tab links", () => {
    renderSettings();

    expect(screen.getByText("Sources")).toBeInTheDocument();
    expect(screen.getByText("Sync")).toBeInTheDocument();
    expect(screen.getByText("Collections")).toBeInTheDocument();
    expect(screen.getByText("Tags")).toBeInTheDocument();
    expect(screen.getByText("Audio")).toBeInTheDocument();
    expect(screen.getByText("GPU")).toBeInTheDocument();
    expect(screen.getByText("Voices")).toBeInTheDocument();
    expect(screen.getByText("Aliases")).toBeInTheDocument();
    expect(screen.getByText("Pronunciation")).toBeInTheDocument();
    expect(screen.getByText("Theme")).toBeInTheDocument();
    expect(screen.getByText("Storage")).toBeInTheDocument();
    expect(screen.getByText("Email")).toBeInTheDocument();
    expect(screen.getByText("Notifications")).toBeInTheDocument();
    expect(screen.getByText("Backup")).toBeInTheDocument();
    expect(screen.getByText("Account")).toBeInTheDocument();
    expect(screen.getByText("System Logs")).toBeInTheDocument();
  });
});

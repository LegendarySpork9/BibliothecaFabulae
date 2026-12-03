import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";

vi.mock("../api/systemLogs", () => ({
  getSystemLogs: vi.fn().mockResolvedValue({
    items: [
      {
        id: 1,
        log_level: "info",
        source_site: null,
        event_type: "import",
        message: "Fic imported successfully",
        details: null,
        created_at: "2024-06-15T10:30:00Z",
      },
    ],
    total: 1,
  }),
  purgeSystemLogs: vi.fn().mockResolvedValue({ purged: 0 }),
}));

vi.mock("../hooks/useToast", () => ({
  useToast: () => ({
    showToast: vi.fn(),
  }),
}));

import { SystemLogsPage } from "./SystemLogsPage";

function renderPage() {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });

  return render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter>
        <SystemLogsPage />
      </MemoryRouter>
    </QueryClientProvider>
  );
}

describe("SystemLogsPage", () => {
  it("renders System Logs heading", () => {
    renderPage();

    expect(screen.getByText("System Logs")).toBeInTheDocument();
  });

  it("renders Purge Old Logs button", () => {
    renderPage();

    expect(screen.getByText("Purge Old Logs")).toBeInTheDocument();
  });

  it("renders level filter control", () => {
    renderPage();

    expect(screen.getByDisplayValue("All Levels")).toBeInTheDocument();
  });

  it("renders type filter control", () => {
    renderPage();

    expect(screen.getByDisplayValue("All Types")).toBeInTheDocument();
  });

  it("renders search messages input", () => {
    renderPage();

    expect(
      screen.getByPlaceholderText("Search messages...")
    ).toBeInTheDocument();
  });

  it("renders log table headers", async () => {
    renderPage();

    expect(await screen.findByText("Time")).toBeInTheDocument();
    expect(await screen.findByText("Level")).toBeInTheDocument();
    expect(await screen.findByText("Message")).toBeInTheDocument();
  });

  it("renders a log entry", async () => {
    renderPage();

    expect(
      await screen.findByText("Fic imported successfully")
    ).toBeInTheDocument();
  });
});

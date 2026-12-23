import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";

vi.mock("../../api/scanner", () => ({
  getScannerConfig: vi.fn().mockResolvedValue({
    config_path: null,
    config_exists: false,
    storage_mode: null,
    sqlite_path: null,
  }),
  updateScannerConfig: vi.fn(),
  getScannerConfigSnippet: vi.fn().mockResolvedValue({
    snippet: { storage: { mode: "sqlite", sqlite_path: "/db/bf.db" } },
    snippet_json: '{\n  "storage": {\n    "mode": "sqlite"\n  }\n}',
    db_path: "/db/bf.db",
  }),
}));

import { ScannerSettingsPage } from "./ScannerSettingsPage";

function renderPage() {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });

  return render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter>
        <ScannerSettingsPage />
      </MemoryRouter>
    </QueryClientProvider>
  );
}

describe("ScannerSettingsPage", () => {
  it("renders the page title", async () => {
    renderPage();
    expect(await screen.findByText("Scanner Integration")).toBeInTheDocument();
  });

  it("renders the config path input", async () => {
    renderPage();
    expect(await screen.findByText("Scanner Config Path")).toBeInTheDocument();
  });

  it("renders the generate snippet button", async () => {
    renderPage();
    expect(await screen.findByText("Generate Snippet")).toBeInTheDocument();
  });
});

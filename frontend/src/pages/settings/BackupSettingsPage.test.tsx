import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

vi.mock("../../api/settings", () => ({
  getSettings: vi.fn().mockResolvedValue({
    backup_location: "",
    backup_schedule: "",
  }),
  updateBackup: vi.fn().mockResolvedValue({}),
}));

vi.mock("../../hooks/useToast", () => ({
  useToast: () => ({
    showToast: vi.fn(),
  }),
}));

import { BackupSettingsPage } from "./BackupSettingsPage";

function renderPage() {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });

  return render(
    <QueryClientProvider client={queryClient}>
      <BackupSettingsPage />
    </QueryClientProvider>
  );
}

describe("BackupSettingsPage", () => {
  it("renders Backup Configuration heading", async () => {
    renderPage();

    expect(await screen.findByText("Backup Configuration")).toBeInTheDocument();
  });

  it("renders backup location input", async () => {
    renderPage();

    expect(await screen.findByText("Backup Location")).toBeInTheDocument();
    expect(
      await screen.findByPlaceholderText("/path/to/backups")
    ).toBeInTheDocument();
  });

  it("renders schedule select", async () => {
    renderPage();

    expect(await screen.findByText("Schedule")).toBeInTheDocument();
    expect(await screen.findByText("Select schedule")).toBeInTheDocument();
  });

  it("shows coming in a future update note", async () => {
    renderPage();

    expect(
      await screen.findByText(/coming in a future update/)
    ).toBeInTheDocument();
  });
});

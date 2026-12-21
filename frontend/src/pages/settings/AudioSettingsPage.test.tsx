import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

vi.mock("../../api/audio", () => ({
  getAudioStorage: vi.fn().mockResolvedValue({
    total_bytes: 0,
    budget_mb: 5000,
    utilization_pct: 0,
    cached_chapters: 0,
    config: {
      max_budget_mb: 5000,
      cache_ttl_days: 7,
      favourite_retention_permanent: true,
    },
  }),
  getAudioCacheSummary: vi.fn().mockResolvedValue([]),
  updateAudioStorage: vi.fn().mockResolvedValue({}),
  clearAllAudioCache: vi.fn().mockResolvedValue({ deleted: 0 }),
  deleteFicAudio: vi.fn().mockResolvedValue({ deleted: 0 }),
}));

vi.mock("../../hooks/useToast", () => ({
  useToast: () => ({
    showToast: vi.fn(),
  }),
}));

import { AudioSettingsPage } from "./AudioSettingsPage";

function renderPage() {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });

  return render(
    <QueryClientProvider client={queryClient}>
      <AudioSettingsPage />
    </QueryClientProvider>
  );
}

describe("AudioSettingsPage", () => {
  it("renders Audio Cache Usage heading", async () => {
    renderPage();

    expect(
      await screen.findByText("Audio Cache Usage")
    ).toBeInTheDocument();
  });

  it("renders Configuration section", async () => {
    renderPage();

    expect(await screen.findByText("Configuration")).toBeInTheDocument();
    expect(screen.getByText("Max Budget (MB)")).toBeInTheDocument();
    expect(screen.getByText("Cache TTL (days)")).toBeInTheDocument();
  });

  it("renders Clear All Audio Cache button", async () => {
    renderPage();

    expect(
      await screen.findByText("Clear All Audio Cache")
    ).toBeInTheDocument();
  });
});

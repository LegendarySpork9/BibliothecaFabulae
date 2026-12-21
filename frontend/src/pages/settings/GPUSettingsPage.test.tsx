import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

vi.mock("../../api/gpu", () => ({
  getGPUConfig: vi.fn().mockResolvedValue({
    mode: "disabled",
    worker_url: null,
    api_key: null,
    last_health_status: null,
  }),
  getGPUQueue: vi.fn().mockResolvedValue([]),
  updateGPUConfig: vi.fn().mockResolvedValue({}),
  checkGPUHealth: vi.fn().mockResolvedValue({ status: "online" }),
}));

vi.mock("../../hooks/useToast", () => ({
  useToast: () => ({
    showToast: vi.fn(),
  }),
}));

import { GPUSettingsPage } from "./GPUSettingsPage";

function renderPage() {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });

  return render(
    <QueryClientProvider client={queryClient}>
      <GPUSettingsPage />
    </QueryClientProvider>
  );
}

describe("GPUSettingsPage", () => {
  it("renders Character Voice Engine heading", async () => {
    renderPage();

    expect(
      await screen.findByText("Character Voice Engine")
    ).toBeInTheDocument();
  });

  it("renders mode selector with Disabled, Local (CPU), and Remote GPU Worker options", async () => {
    renderPage();

    expect(await screen.findByText("Disabled")).toBeInTheDocument();
    expect(screen.getByText("Local (CPU)")).toBeInTheDocument();
    expect(screen.getByText("Remote GPU Worker")).toBeInTheDocument();
  });

  it("shows disabled description when mode is disabled", async () => {
    renderPage();

    expect(
      await screen.findByText(
        "Character voices feature is off. Basic and Gendered TTS still available."
      )
    ).toBeInTheDocument();
  });
});

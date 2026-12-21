import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

vi.mock("../../api/voiceProfiles", () => ({
  listVoiceProfiles: vi.fn().mockResolvedValue([]),
  deleteVoiceProfile: vi.fn().mockResolvedValue(undefined),
  uploadVoiceProfile: vi.fn().mockResolvedValue({}),
  addClipToProfile: vi.fn().mockResolvedValue({}),
  removeClipFromProfile: vi.fn().mockResolvedValue({}),
  getClipAudioBlob: vi.fn().mockResolvedValue(new Blob()),
  updateVoiceProfile: vi.fn().mockResolvedValue({}),
  validateClip: vi.fn().mockResolvedValue({ valid: true, duration_seconds: 8 }),
}));

vi.mock("../../api/demucs", () => ({
  searchClips: vi.fn().mockResolvedValue([]),
  previewClip: vi.fn().mockResolvedValue(new Blob()),
  isolateVocals: vi.fn().mockResolvedValue({ job_id: "1", status: "processing" }),
  getIsolationResult: vi.fn().mockResolvedValue({ status: "processing" }),
  approveIsolatedClip: vi.fn().mockResolvedValue(undefined),
}));

vi.mock("../../api/gameVoices", () => ({
  scanGameDirectory: vi.fn().mockResolvedValue({ total_clips: 0, sources: [] }),
  getScanProgress: vi.fn().mockResolvedValue({ in_progress: false, current: "", containers_done: 0, containers_total: 0, clips_found: 0 }),
  getGameVoiceSources: vi.fn().mockResolvedValue({ sources: [], total_clips: 0 }),
  searchGameClips: vi.fn().mockResolvedValue({ total: 0, page: 1, page_size: 50, total_pages: 0, clips: [] }),
  cleanupGameExtracts: vi.fn().mockResolvedValue(undefined),
  previewGameVoice: vi.fn().mockResolvedValue(new Blob()),
  approveGameVoiceBatch: vi.fn().mockResolvedValue({ profile_id: 1, clips_added: 0 }),
}));

vi.mock("../../hooks/useToast", () => ({
  useToast: () => ({
    showToast: vi.fn(),
  }),
}));

import { VoiceProfilesPage } from "./VoiceProfilesPage";

function renderPage() {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });

  return render(
    <QueryClientProvider client={queryClient}>
      <VoiceProfilesPage />
    </QueryClientProvider>
  );
}

describe("VoiceProfilesPage", () => {
  it("renders Voice Profiles heading", async () => {
    renderPage();

    expect(
      await screen.findByText("Voice Profiles")
    ).toBeInTheDocument();
  });

  it("has Upload, Clip Search, and Game Extract tabs", async () => {
    renderPage();

    await screen.findByText("Voice Profiles");

    expect(screen.getByText("Upload")).toBeInTheDocument();
    expect(screen.getByText("Clip Search")).toBeInTheDocument();
    expect(screen.getByText("Game Extract")).toBeInTheDocument();
  });

  it("shows empty profile list", async () => {
    renderPage();

    expect(
      await screen.findByText(
        "No voice profiles yet. Use one of the tabs above to create one."
      )
    ).toBeInTheDocument();
  });
});

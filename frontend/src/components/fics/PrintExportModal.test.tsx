import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

vi.mock("../../api/fics", () => ({
  downloadPdf: vi.fn().mockResolvedValue(undefined),
}));

import { ToastContext } from "../../contexts/ToastContext";
import { PrintExportModal } from "./PrintExportModal";

function renderModal() {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });

  return render(
    <QueryClientProvider client={queryClient}>
      <ToastContext.Provider value={{ showToast: vi.fn() }}>
        <PrintExportModal ficId={1} ficTitle="Test Fic" onClose={vi.fn()} />
      </ToastContext.Provider>
    </QueryClientProvider>
  );
}

describe("PrintExportModal", () => {
  it("renders the Export as PDF heading", () => {
    renderModal();

    expect(screen.getByText("Export as PDF")).toBeInTheDocument();
  });

  it("renders preset buttons", () => {
    renderModal();

    expect(screen.getByText("A5 Book")).toBeInTheDocument();
    expect(screen.getByText('6×9" Book')).toBeInTheDocument();
    expect(screen.getByText("A4 Manuscript")).toBeInTheDocument();
    expect(screen.getByText("Letter Document")).toBeInTheDocument();
  });

  it("renders Generate PDF and Cancel buttons", () => {
    renderModal();

    expect(screen.getByText("Generate PDF")).toBeInTheDocument();
    expect(screen.getByText("Cancel")).toBeInTheDocument();
  });
});

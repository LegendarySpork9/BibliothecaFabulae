import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

vi.mock("../../api/collections", () => ({
  getCollections: vi.fn().mockResolvedValue([]),
  addFicToCollection: vi.fn().mockResolvedValue({}),
  removeFicFromCollection: vi.fn().mockResolvedValue({}),
}));

import { ToastContext } from "../../contexts/ToastContext";
import { AddToCollectionModal } from "./AddToCollectionModal";

function renderModal() {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });

  return render(
    <QueryClientProvider client={queryClient}>
      <ToastContext.Provider value={{ showToast: vi.fn() }}>
        <AddToCollectionModal
          ficId={1}
          ficCollectionIds={[]}
          onClose={vi.fn()}
        />
      </ToastContext.Provider>
    </QueryClientProvider>
  );
}

describe("AddToCollectionModal", () => {
  it("renders the modal heading", () => {
    renderModal();

    expect(screen.getByText("Add to Collection")).toBeInTheDocument();
  });

  it("shows the Create New Collection button", () => {
    renderModal();

    expect(screen.getByText("Create New Collection")).toBeInTheDocument();
  });

  it("renders the Done button", () => {
    renderModal();

    expect(screen.getByText("Done")).toBeInTheDocument();
  });
});

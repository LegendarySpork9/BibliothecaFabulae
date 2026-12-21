import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

vi.mock("../../api/collections", () => ({
  createCollection: vi.fn().mockResolvedValue({ id: 1 }),
}));

import { ToastContext } from "../../contexts/ToastContext";
import { CreateCollectionModal } from "./CreateCollectionModal";

function renderModal() {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });

  return render(
    <QueryClientProvider client={queryClient}>
      <ToastContext.Provider value={{ showToast: vi.fn() }}>
        <CreateCollectionModal onClose={vi.fn()} />
      </ToastContext.Provider>
    </QueryClientProvider>
  );
}

describe("CreateCollectionModal", () => {
  it("renders the modal heading", () => {
    renderModal();

    expect(screen.getByText("Create Collection")).toBeInTheDocument();
  });

  it("renders the Name and Description labels", () => {
    renderModal();

    expect(screen.getByText("Name")).toBeInTheDocument();
    expect(screen.getByText("Description (optional)")).toBeInTheDocument();
  });

  it("renders Cancel and Create buttons", () => {
    renderModal();

    expect(screen.getByText("Cancel")).toBeInTheDocument();
    expect(screen.getByText("Create")).toBeInTheDocument();
  });
});

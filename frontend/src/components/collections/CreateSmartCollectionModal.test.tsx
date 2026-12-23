import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";

vi.mock("../../api/collections", () => ({
  createCollection: vi.fn().mockResolvedValue({ id: 1 }),
}));

vi.mock("../../api/fics", () => ({
  getFilterOptions: vi.fn().mockResolvedValue({
    authors: [],
    fandoms: [],
    relationships: [],
    characters: [],
    tags: [],
    ratings: [],
    sources: [],
  }),
  getFics: vi.fn().mockResolvedValue({ items: [], total: 0 }),
}));

import { CreateSmartCollectionModal } from "./CreateSmartCollectionModal";

function renderModal() {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });

  return render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter>
        <CreateSmartCollectionModal onClose={vi.fn()} />
      </MemoryRouter>
    </QueryClientProvider>
  );
}

describe("CreateSmartCollectionModal", () => {
  it("renders the modal title", () => {
    renderModal();
    expect(screen.getAllByText("Create Smart Collection").length).toBeGreaterThanOrEqual(1);
  });

  it("renders the name input", () => {
    renderModal();
    expect(screen.getByPlaceholderText("e.g. Long Complete Fics")).toBeInTheDocument();
  });

  it("renders filter rule section", () => {
    renderModal();
    expect(screen.getByText("Filter Rules")).toBeInTheDocument();
  });

  it("renders completion status dropdown", () => {
    renderModal();
    expect(screen.getByText("Completion Status")).toBeInTheDocument();
  });

  it("renders the create button disabled initially", () => {
    renderModal();
    const btn = screen.getByRole("button", { name: "Create Smart Collection" });
    expect(btn).toBeDisabled();
  });

  it("renders cancel button", () => {
    renderModal();
    expect(screen.getByText("Cancel")).toBeInTheDocument();
  });
});

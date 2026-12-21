import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

vi.mock("../../api/tags", () => ({
  getTags: vi.fn().mockResolvedValue([]),
  addTagToFic: vi.fn().mockResolvedValue({}),
  removeTagFromFic: vi.fn().mockResolvedValue({}),
  createTag: vi.fn().mockResolvedValue({ id: 1, name: "test" }),
}));

import { ToastContext } from "../../contexts/ToastContext";
import { TagManageModal } from "./TagManageModal";

function renderModal() {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });

  return render(
    <QueryClientProvider client={queryClient}>
      <ToastContext.Provider value={{ showToast: vi.fn() }}>
        <TagManageModal
          ficId={1}
          ficTags={[
            { id: 10, name: "Angst", tag_type: "source" },
            { id: 20, name: "Favourite", tag_type: "user_defined" },
          ]}
          onClose={vi.fn()}
        />
      </ToastContext.Provider>
    </QueryClientProvider>
  );
}

describe("TagManageModal", () => {
  it("renders the Manage Tags heading", () => {
    renderModal();

    expect(screen.getByText("Manage Tags")).toBeInTheDocument();
  });

  it("displays existing source and user tags", () => {
    renderModal();

    expect(screen.getByText("Angst")).toBeInTheDocument();
    expect(screen.getByText("Favourite")).toBeInTheDocument();
  });

  it("renders the Done button and Create New Tag section", () => {
    renderModal();

    expect(screen.getByText("Done")).toBeInTheDocument();
    expect(screen.getByText("Create New Tag")).toBeInTheDocument();
  });
});

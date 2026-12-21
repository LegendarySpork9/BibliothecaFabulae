import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

vi.mock("../../api/tags", () => ({
  getTags: vi.fn().mockResolvedValue([]),
  createTag: vi.fn().mockResolvedValue({}),
  deleteTag: vi.fn().mockResolvedValue(undefined),
}));

import { TagsSettingsPage } from "./TagsSettingsPage";

function renderPage() {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });

  return render(
    <QueryClientProvider client={queryClient}>
      <TagsSettingsPage />
    </QueryClientProvider>
  );
}

describe("TagsSettingsPage", () => {
  it("renders User Tags heading", async () => {
    renderPage();

    expect(await screen.findByText("User Tags")).toBeInTheDocument();
  });

  it("shows empty state for user tags", async () => {
    renderPage();

    expect(
      await screen.findByText("No user tags created yet.")
    ).toBeInTheDocument();
  });

  it("renders create form with input and button", async () => {
    renderPage();

    expect(
      await screen.findByPlaceholderText("New tag name...")
    ).toBeInTheDocument();
    expect(screen.getByText("Create")).toBeInTheDocument();
  });
});

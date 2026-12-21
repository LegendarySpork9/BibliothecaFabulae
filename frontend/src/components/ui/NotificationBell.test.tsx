import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";

vi.mock("../../api/notifications", () => ({
  getUnreadCount: vi.fn().mockResolvedValue({ unread_count: 0 }),
}));

import { NotificationBell } from "./NotificationBell";

function renderBell() {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });

  return render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter>
        <NotificationBell />
      </MemoryRouter>
    </QueryClientProvider>
  );
}

describe("NotificationBell", () => {
  it("renders the Notifications button", () => {
    renderBell();

    expect(screen.getByTitle("Notifications")).toBeInTheDocument();
  });

  it("does not show a badge when count is zero", () => {
    renderBell();

    expect(screen.queryByText("0")).not.toBeInTheDocument();
  });
});

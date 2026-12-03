import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";

vi.mock("../../api/settings", () => ({
  getSettings: vi.fn().mockResolvedValue({
    cloudflare_trust_enabled: false,
  }),
  getAccount: vi.fn().mockResolvedValue({
    username: "admin",
  }),
  changePassword: vi.fn().mockResolvedValue({}),
  regenerateTotp: vi.fn().mockResolvedValue({}),
  confirmNewTotp: vi.fn().mockResolvedValue({}),
}));

vi.mock("../../api/auth", () => ({
  getSessions: vi.fn().mockResolvedValue([]),
  revokeSession: vi.fn().mockResolvedValue(undefined),
}));

vi.mock("../../api/client", () => ({
  default: {
    get: vi.fn().mockResolvedValue({ data: {} }),
    post: vi.fn().mockResolvedValue({ data: {} }),
    patch: vi.fn().mockResolvedValue({ data: {} }),
    delete: vi.fn().mockResolvedValue({ data: {} }),
  },
}));

vi.mock("../../hooks/useToast", () => ({
  useToast: () => ({
    showToast: vi.fn(),
  }),
}));

import { AccountSettingsPage } from "./AccountSettingsPage";

function renderPage() {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });

  return render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter>
        <AccountSettingsPage />
      </MemoryRouter>
    </QueryClientProvider>
  );
}

describe("AccountSettingsPage", () => {
  it("renders Account heading", async () => {
    renderPage();

    expect(await screen.findByText("Account")).toBeInTheDocument();
  });

  it("renders Change Password heading", async () => {
    renderPage();

    expect(await screen.findByText("Change Password")).toBeInTheDocument();
  });

  it("renders Two-Factor Authentication heading", async () => {
    renderPage();

    expect(
      await screen.findByText("Two-Factor Authentication")
    ).toBeInTheDocument();
  });

  it("renders Active Sessions heading", async () => {
    renderPage();

    expect(await screen.findByText("Active Sessions")).toBeInTheDocument();
  });

  it("renders Cloudflare Zero Trust heading", async () => {
    renderPage();

    expect(
      await screen.findByText("Cloudflare Zero Trust")
    ).toBeInTheDocument();
  });

  it("renders username in Account section", async () => {
    renderPage();

    expect(await screen.findByText("admin")).toBeInTheDocument();
  });

  it("renders password input fields", async () => {
    renderPage();

    expect(
      await screen.findByPlaceholderText("Current password")
    ).toBeInTheDocument();
    expect(
      await screen.findByPlaceholderText("New password")
    ).toBeInTheDocument();
    expect(
      await screen.findByPlaceholderText("Confirm new password")
    ).toBeInTheDocument();
  });

  it("renders Update Password button", async () => {
    renderPage();

    expect(await screen.findByText("Update Password")).toBeInTheDocument();
  });

  it("renders Regenerate TOTP Secret button", async () => {
    renderPage();

    expect(
      await screen.findByText("Regenerate TOTP Secret")
    ).toBeInTheDocument();
  });
});

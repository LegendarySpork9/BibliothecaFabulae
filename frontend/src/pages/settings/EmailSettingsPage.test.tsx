import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

const mockGetSettings = vi.fn();

vi.mock("../../api/settings", () => ({
  getSettings: (...args: unknown[]) => mockGetSettings(...args),
  updateSmtp: vi.fn().mockResolvedValue({}),
  testSmtp: vi.fn().mockResolvedValue({ success: true }),
  updateGraphApi: vi.fn().mockResolvedValue({}),
  testGraphApi: vi.fn().mockResolvedValue({ success: true }),
}));

vi.mock("../../hooks/useToast", () => ({
  useToast: () => ({
    showToast: vi.fn(),
  }),
}));

import { EmailSettingsPage } from "./EmailSettingsPage";

function renderPage() {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });

  return render(
    <QueryClientProvider client={queryClient}>
      <EmailSettingsPage />
    </QueryClientProvider>
  );
}

describe("EmailSettingsPage", () => {
  beforeEach(() => {
    mockGetSettings.mockResolvedValue({
      smtp_host: "",
      smtp_port: 587,
      smtp_username: "",
      smtp_use_tls: true,
      smtp_from_address: "",
      smtp_to_address: "",
      smtp_password_configured: false,
      graph_tenant_id: null,
      graph_client_id: null,
      graph_sender_address: null,
      graph_client_secret_configured: false,
    });
  });

  it("renders Graph API section with title", async () => {
    renderPage();

    expect(await screen.findByText("Microsoft Graph API")).toBeInTheDocument();
  });

  it("renders SMTP section with title", async () => {
    renderPage();

    expect(await screen.findByText("SMTP")).toBeInTheDocument();
  });

  it("renders Graph API fields", async () => {
    renderPage();

    expect(await screen.findByText("Tenant ID")).toBeInTheDocument();
    expect(screen.getByText("Client ID")).toBeInTheDocument();
    expect(screen.getByText("Client Secret")).toBeInTheDocument();
    expect(screen.getByText("Sender Address")).toBeInTheDocument();
  });

  it("renders SMTP fields", async () => {
    renderPage();

    expect(await screen.findByText("Host")).toBeInTheDocument();
    expect(screen.getByText("Port")).toBeInTheDocument();
    expect(screen.getByText("Username")).toBeInTheDocument();
    expect(screen.getByText("Password")).toBeInTheDocument();
  });

  it("shows Not configured for both sections when unconfigured", async () => {
    renderPage();

    const badges = await screen.findAllByText("Not configured");
    expect(badges).toHaveLength(2);
  });

  it("shows Configured badge when Graph API is configured", async () => {
    mockGetSettings.mockResolvedValue({
      smtp_host: "",
      smtp_port: 587,
      smtp_username: "",
      smtp_use_tls: true,
      smtp_from_address: "",
      smtp_to_address: "",
      smtp_password_configured: false,
      graph_tenant_id: "tenant-123",
      graph_client_id: "client-456",
      graph_sender_address: "sender@example.com",
      graph_client_secret_configured: true,
    });

    renderPage();

    const configured = await screen.findAllByText("Configured");
    expect(configured.length).toBeGreaterThanOrEqual(1);
    expect(screen.getByText("Not configured")).toBeInTheDocument();
  });

  it("shows Configured badge when SMTP is configured", async () => {
    mockGetSettings.mockResolvedValue({
      smtp_host: "smtp.example.com",
      smtp_port: 587,
      smtp_username: "user",
      smtp_use_tls: true,
      smtp_from_address: "from@example.com",
      smtp_to_address: "to@example.com",
      smtp_password_configured: true,
      graph_tenant_id: null,
      graph_client_id: null,
      graph_sender_address: null,
      graph_client_secret_configured: false,
    });

    renderPage();

    const configured = await screen.findAllByText("Configured");
    expect(configured.length).toBeGreaterThanOrEqual(1);
    expect(screen.getByText("Not configured")).toBeInTheDocument();
  });

  it("renders Save and Test buttons for both sections", async () => {
    renderPage();

    const saveButtons = await screen.findAllByText("Save");
    expect(saveButtons).toHaveLength(2);

    const testButtons = screen.getAllByText("Test");
    expect(testButtons).toHaveLength(2);
  });

  it("renders Use TLS checkbox in SMTP section", async () => {
    renderPage();

    expect(await screen.findByText("Use TLS")).toBeInTheDocument();
  });
});

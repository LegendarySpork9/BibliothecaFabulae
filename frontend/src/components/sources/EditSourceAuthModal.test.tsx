import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import type { Source, SupportedSite } from "../../types/source";
import { EditSourceAuthModal } from "./EditSourceAuthModal";

const SOURCE: Source = {
  id: 1,
  site_key: "ao3",
  label: "Archive of Our Own",
  is_enabled: true,
  auth_type: "cookies",
  auth_configured: true,
  auth_status: "valid",
  auth_last_checked: null,
  sync_interval_bookmarks: "0 */6 * * *",
  sync_interval_updates: "0 0 * * *",
  rate_limit_config: null,
  config_configured: false,
  config_fields: null,
  created_at: null,
  updated_at: null,
};

const SUPPORTED_SITES: SupportedSite[] = [
  {
    site_key: "ao3",
    label: "Archive of Our Own",
    auth_types: ["none", "cookies"],
    config_fields: null,
    default_rate_limit: { delay_ms: 1000, max_pages: 50 },
  },
];

function renderModal() {
  return render(
    <EditSourceAuthModal
      source={SOURCE}
      supportedSites={SUPPORTED_SITES}
      onSave={vi.fn()}
      onClose={vi.fn()}
      isSaving={false}
    />
  );
}

describe("EditSourceAuthModal", () => {
  it("renders the heading with the source label", () => {
    renderModal();

    expect(screen.getByText(/Edit Auth/)).toBeInTheDocument();
    expect(screen.getByText(/Archive of Our Own/)).toBeInTheDocument();
  });

  it("renders the Authentication Type label", () => {
    renderModal();

    expect(screen.getByText("Authentication Type")).toBeInTheDocument();
  });

  it("renders Cancel and Save & Verify buttons", () => {
    renderModal();

    expect(screen.getByText("Cancel")).toBeInTheDocument();
    expect(screen.getByText("Save & Verify")).toBeInTheDocument();
  });
});

import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import type { Source } from "../../types/source";
import { EditConfigModal } from "./EditConfigModal";

const SOURCE: Source = {
  id: 1,
  site_key: "ao3",
  label: "Archive of Our Own",
  is_enabled: true,
  auth_type: "none",
  auth_configured: false,
  auth_status: "unknown",
  auth_last_checked: null,
  sync_interval_bookmarks: "0 */6 * * *",
  sync_interval_updates: "0 0 * * *",
  rate_limit_config: null,
  config_configured: false,
  config_fields: { profile_url: "Your AO3 profile URL" },
  created_at: null,
  updated_at: null,
};

function renderModal() {
  return render(
    <EditConfigModal
      source={SOURCE}
      onSave={vi.fn()}
      onClose={vi.fn()}
      isSaving={false}
    />
  );
}

describe("EditConfigModal", () => {
  it("renders the heading with the source label", () => {
    renderModal();

    expect(screen.getByText(/Configure/)).toBeInTheDocument();
    expect(screen.getByText(/Archive of Our Own/)).toBeInTheDocument();
  });

  it("renders the Configuration (JSON) label", () => {
    renderModal();

    expect(screen.getByText("Configuration (JSON)")).toBeInTheDocument();
  });

  it("renders Cancel and Save Config buttons", () => {
    renderModal();

    expect(screen.getByText("Cancel")).toBeInTheDocument();
    expect(screen.getByText("Save Config")).toBeInTheDocument();
  });
});

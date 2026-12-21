import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import type { Source } from "../../types/source";
import { SourceCard } from "./SourceCard";

const SOURCE: Source = {
  id: 1,
  site_key: "ao3",
  label: "Archive of Our Own",
  is_enabled: true,
  auth_type: "cookies",
  auth_configured: true,
  auth_status: "valid",
  auth_last_checked: "2024-01-01T00:00:00Z",
  sync_interval_bookmarks: "0 */6 * * *",
  sync_interval_updates: "0 0 * * *",
  rate_limit_config: null,
  config_configured: false,
  config_fields: null,
  created_at: null,
  updated_at: null,
};

function renderCard() {
  return render(
    <SourceCard
      source={SOURCE}
      onToggle={vi.fn()}
      onEditAuth={vi.fn()}
      onEditConfig={vi.fn()}
      onDelete={vi.fn()}
      onUpdateCron={vi.fn()}
      onValidate={vi.fn()}
      isValidating={false}
    />
  );
}

describe("SourceCard", () => {
  it("renders the source label and site key", () => {
    renderCard();

    expect(screen.getByText("Archive of Our Own")).toBeInTheDocument();
    expect(screen.getByText("ao3")).toBeInTheDocument();
  });

  it("renders the Auth and Remove buttons", () => {
    renderCard();

    expect(screen.getByText("Auth")).toBeInTheDocument();
    expect(screen.getByText("Remove")).toBeInTheDocument();
  });

  it("displays auth status as Valid", () => {
    renderCard();

    expect(screen.getByText("Valid")).toBeInTheDocument();
  });
});

import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import type { SupportedSite } from "../../types/source";
import { AddSourceModal } from "./AddSourceModal";

const SUPPORTED_SITES: SupportedSite[] = [
  {
    site_key: "ao3",
    label: "Archive of Our Own",
    auth_types: ["none", "cookies"],
    config_fields: null,
    default_rate_limit: { delay_ms: 1000, max_pages: 50 },
  },
  {
    site_key: "ffn",
    label: "FanFiction.Net",
    auth_types: ["none"],
    config_fields: null,
    default_rate_limit: { delay_ms: 1000, max_pages: 50 },
  },
];

function renderModal(existingSiteKeys: string[] = []) {
  return render(
    <AddSourceModal
      supportedSites={SUPPORTED_SITES}
      existingSiteKeys={existingSiteKeys}
      onAdd={vi.fn()}
      onClose={vi.fn()}
    />
  );
}

describe("AddSourceModal", () => {
  it("renders the Add Source heading", () => {
    renderModal();

    expect(screen.getByRole("heading", { name: "Add Source" })).toBeInTheDocument();
  });

  it("renders the site selector with available sites", () => {
    renderModal();

    expect(screen.getByText("Select a site...")).toBeInTheDocument();
    expect(screen.getByText("Archive of Our Own")).toBeInTheDocument();
    expect(screen.getByText("FanFiction.Net")).toBeInTheDocument();
  });

  it("filters out already-added sites", () => {
    renderModal(["ao3"]);

    expect(screen.queryByText("Archive of Our Own")).not.toBeInTheDocument();
    expect(screen.getByText("FanFiction.Net")).toBeInTheDocument();
  });
});

import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { SiteTierBadge } from "./SiteTierBadge";

describe("SiteTierBadge", () => {
  it("renders tier 1 badge with green styling", () => {
    render(<SiteTierBadge tier={1} tierLabel="Stable" />);
    const badge = screen.getByText("Stable");
    expect(badge).toBeInTheDocument();
    expect(badge.className).toContain("text-green");
  });

  it("renders tier 2 badge with amber styling", () => {
    render(<SiteTierBadge tier={2} tierLabel="Experimental" />);
    const badge = screen.getByText("Experimental");
    expect(badge).toBeInTheDocument();
    expect(badge.className).toContain("text-amber");
  });

  it("renders tier 2 badge with tooltip", () => {
    render(<SiteTierBadge tier={2} tierLabel="Experimental" />);
    const badge = screen.getByText("Experimental");
    expect(badge.getAttribute("title")).toContain("experimental");
  });
});

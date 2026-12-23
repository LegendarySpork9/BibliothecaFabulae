import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import type { ScannerDiscovery } from "../../api/scanner";
import { DiscoveryCard } from "./DiscoveryCard";

const baseDiscovery: ScannerDiscovery = {
  id: 1,
  scanner_tag: "ao3:A/B",
  source_site: "ao3",
  source_id: "12345",
  source_url: "https://archiveofourown.org/works/12345",
  title: "Test Fic Title",
  authors: ["Author One", "Author Two"],
  summary: "A great test summary.",
  word_count: 25000,
  chapter_count: "5/?",
  is_complete: false,
  rating: "Teen",
  is_restricted: false,
  date_posted: "2026-12-01T00:00:00",
  is_archived: false,
  is_dismissed: false,
  archived_fic_id: null,
  enrichment_status: "enriched",
  enrichment_error: null,
  created_at: "2026-12-20T00:00:00",
};

describe("DiscoveryCard", () => {
  it("renders title and authors", () => {
    render(
      <DiscoveryCard
        discovery={baseDiscovery}
        onArchive={vi.fn()}
        onDismiss={vi.fn()}
      />
    );
    expect(screen.getByText("Test Fic Title")).toBeInTheDocument();
    expect(screen.getByText("by Author One, Author Two")).toBeInTheDocument();
  });

  it("renders metadata", () => {
    render(
      <DiscoveryCard
        discovery={baseDiscovery}
        onArchive={vi.fn()}
        onDismiss={vi.fn()}
      />
    );
    expect(screen.getByText("25,000 words")).toBeInTheDocument();
    expect(screen.getByText("5/? chapters")).toBeInTheDocument();
    expect(screen.getByText("Teen")).toBeInTheDocument();
  });

  it("renders summary", () => {
    render(
      <DiscoveryCard
        discovery={baseDiscovery}
        onArchive={vi.fn()}
        onDismiss={vi.fn()}
      />
    );
    expect(screen.getByText("A great test summary.")).toBeInTheDocument();
  });

  it("shows action buttons when not archived or dismissed", () => {
    render(
      <DiscoveryCard
        discovery={baseDiscovery}
        onArchive={vi.fn()}
        onDismiss={vi.fn()}
      />
    );
    expect(screen.getByText("Archive")).toBeInTheDocument();
    expect(screen.getByText("Dismiss")).toBeInTheDocument();
  });

  it("hides action buttons when archived", () => {
    render(
      <DiscoveryCard
        discovery={{ ...baseDiscovery, is_archived: true }}
        onArchive={vi.fn()}
        onDismiss={vi.fn()}
      />
    );
    expect(screen.queryByText("Archive")).not.toBeInTheDocument();
    expect(screen.queryByText("Dismiss")).not.toBeInTheDocument();
  });

  it("shows pending enrichment state", () => {
    render(
      <DiscoveryCard
        discovery={{ ...baseDiscovery, enrichment_status: "pending", title: null }}
        onArchive={vi.fn()}
        onDismiss={vi.fn()}
      />
    );
    expect(screen.getByText("Fetching metadata...")).toBeInTheDocument();
    expect(screen.getByText("Work #12345")).toBeInTheDocument();
  });

  it("shows failed enrichment state", () => {
    render(
      <DiscoveryCard
        discovery={{
          ...baseDiscovery,
          enrichment_status: "failed",
          enrichment_error: "Site unreachable",
          title: null,
        }}
        onArchive={vi.fn()}
        onDismiss={vi.fn()}
      />
    );
    expect(screen.getByText("Metadata unavailable")).toBeInTheDocument();
    expect(screen.getByText("Site unreachable")).toBeInTheDocument();
  });
});

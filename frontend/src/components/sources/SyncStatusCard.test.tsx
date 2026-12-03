import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import type { Source, SyncState } from "../../types/source";
import { SyncStatusCard } from "./SyncStatusCard";

function makeSource(overrides?: Partial<Source>): Source {
  return {
    id: 1,
    site_key: "ao3",
    label: "Archive of Our Own",
    is_enabled: true,
    auth_type: "cookie",
    auth_configured: true,
    auth_status: "valid",
    auth_last_checked: null,
    sync_interval_bookmarks: "1h",
    sync_interval_updates: "6h",
    rate_limit_config: null,
    config_configured: false,
    config_fields: null,
    created_at: null,
    updated_at: null,
    ...overrides,
  };
}

function makeSyncState(overrides?: Partial<SyncState>): SyncState {
  return {
    source_site: "ao3",
    last_synced: null,
    last_bookmark_id: null,
    total_bookmarks: 0,
    total_synced: 0,
    sync_status: "idle",
    sync_progress_current: 0,
    sync_progress_total: null,
    sync_message: null,
    ...overrides,
  };
}

function renderCard(
  source: Source,
  syncState: SyncState | null,
  isSyncing = false,
  isCancelling = false
) {
  return render(
    <SyncStatusCard
      source={source}
      syncState={syncState}
      onSync={vi.fn()}
      onCancel={vi.fn()}
      isSyncing={isSyncing}
      isCancelling={isCancelling}
    />
  );
}

describe("SyncStatusCard", () => {
  it("renders the source label", () => {
    renderCard(makeSource(), makeSyncState());

    expect(screen.getByText("Archive of Our Own")).toBeInTheDocument();
  });

  it("renders Sync Now button when idle", () => {
    renderCard(makeSource(), makeSyncState({ sync_status: "idle" }));

    expect(screen.getByText("Sync Now")).toBeInTheDocument();
  });

  it("renders Stop Sync button when syncing", () => {
    renderCard(makeSource(), makeSyncState({ sync_status: "syncing" }));

    expect(screen.getByText("Stop Sync")).toBeInTheDocument();
  });

  it("renders Stop Sync button when isSyncing is true with idle status", () => {
    renderCard(
      makeSource(),
      makeSyncState({ sync_status: "idle" }),
      true
    );

    expect(screen.getByText("Stop Sync")).toBeInTheDocument();
  });

  it("shows Starting... when isSyncing is true but status is idle", () => {
    renderCard(
      makeSource(),
      makeSyncState({ sync_status: "idle" }),
      true
    );

    expect(screen.getByText("Starting...")).toBeInTheDocument();
  });

  it("shows progress bar when sync_progress_total is set", () => {
    renderCard(
      makeSource(),
      makeSyncState({
        sync_status: "syncing",
        sync_progress_current: 10,
        sync_progress_total: 50,
      })
    );

    expect(screen.getByText("10 / 50")).toBeInTheDocument();
  });

  it("shows Stopping... text when isCancelling", () => {
    renderCard(
      makeSource(),
      makeSyncState({ sync_status: "syncing" }),
      true,
      true
    );

    expect(screen.getByText("Stopping...")).toBeInTheDocument();
  });
});

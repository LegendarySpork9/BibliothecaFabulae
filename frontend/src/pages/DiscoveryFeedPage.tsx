import {
  AlertCircle,
  Archive,
  ChevronLeft,
  ChevronRight,
  EyeOff,
  Filter,
  Loader2,
  RefreshCw,
} from "lucide-react";
import { useContext, useState } from "react";
import { Link } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import {
  archiveDiscovery,
  bulkArchive,
  bulkDismiss,
  dismissDiscovery,
  getDiscoveries,
  getDiscoveryStats,
  getPollStatus,
  getScannerConfig,
  triggerPoll,
} from "../api/scanner";
import { ToastContext } from "../contexts/ToastContext";
import { DiscoveryCard } from "../components/scanner/DiscoveryCard";
import { CardSkeleton } from "../components/ui/LoadingSkeleton";

const PAGE_SIZE = 20;

export function DiscoveryFeedPage() {
  const { showToast } = useContext(ToastContext);
  const queryClient = useQueryClient();

  const [page, setPage] = useState(0);
  const [tagFilter, setTagFilter] = useState<string | undefined>();
  const [showArchived, setShowArchived] = useState(false);
  const [showDismissed, setShowDismissed] = useState(false);
  const [selectedIds, setSelectedIds] = useState<Set<number>>(new Set());

  const [manualPollStarted, setManualPollStarted] = useState(false);

  const pollMutation = useMutation({
    mutationFn: triggerPoll,
    onSuccess: () => {
      setManualPollStarted(true);
      queryClient.invalidateQueries({ queryKey: ["scanner", "poll", "status"] });
      showToast("Poll started", "success");
    },
    onError: (error: Error & { response?: { status?: number } }) => {
      if (error.response?.status === 409) {
        showToast("A poll is already running", "warning");
      } else {
        showToast("Poll failed", "error");
      }
    },
  });

  const { data: config, isLoading: configLoading } = useQuery({
    queryKey: ["scanner", "config"],
    queryFn: getScannerConfig,
  });

  const { data: pollStatus } = useQuery({
    queryKey: ["scanner", "poll", "status"],
    queryFn: getPollStatus,
    refetchInterval: 3000,
  });

  const backendPolling = pollStatus?.is_running ?? false;
  const isPolling = backendPolling || manualPollStarted || pollMutation.isPending;

  if (manualPollStarted && !backendPolling && !pollMutation.isPending) {
    setManualPollStarted(false);
  }

  const [hasPending, setHasPending] = useState(false);

  const { data, isLoading } = useQuery({
    queryKey: [
      "scanner",
      "discoveries",
      { tag: tagFilter, showArchived, showDismissed, page },
    ],
    queryFn: async () => {
      const result = await getDiscoveries({
        tag: tagFilter,
        show_archived: showArchived,
        show_dismissed: showDismissed,
        limit: PAGE_SIZE,
        offset: page * PAGE_SIZE,
      });
      setHasPending(
        result.items?.some(
          (d) => d.enrichment_status === "pending" || d.enrichment_status === "failed"
        ) ?? false
      );
      return result;
    },
    refetchInterval: isPolling || hasPending ? 5000 : false,
  });

  const { data: stats } = useQuery({
    queryKey: ["scanner", "discoveries", "stats"],
    queryFn: getDiscoveryStats,
  });

  const invalidate = () => {
    queryClient.invalidateQueries({ queryKey: ["scanner", "discoveries"] });
    setSelectedIds(new Set());
  };

  const [archivingIds, setArchivingIds] = useState<Set<number>>(new Set());
  const [dismissingIds, setDismissingIds] = useState<Set<number>>(new Set());

  const handleArchive = async (id: number) => {
    setArchivingIds((prev) => new Set(prev).add(id));
    try {
      await archiveDiscovery(id);
      showToast("Work archived to library", "success");
    } catch {
      showToast("Failed to archive", "error");
    } finally {
      setArchivingIds((prev) => {
        const next = new Set(prev);
        next.delete(id);
        if (next.size === 0) invalidate();
        return next;
      });
    }
  };

  const handleDismiss = async (id: number) => {
    setDismissingIds((prev) => new Set(prev).add(id));
    try {
      await dismissDiscovery(id);
    } catch {
      showToast("Failed to dismiss", "error");
    } finally {
      setDismissingIds((prev) => {
        const next = new Set(prev);
        next.delete(id);
        if (next.size === 0) invalidate();
        return next;
      });
    }
  };

  const [bulkArchivingIds, setBulkArchivingIds] = useState<Set<number>>(new Set());
  const [bulkDismissingIds, setBulkDismissingIds] = useState<Set<number>>(new Set());

  const bulkArchiveMutation = useMutation({
    mutationFn: (ids: number[]) => bulkArchive(ids),
    onSuccess: (result) => {
      setBulkArchivingIds(new Set());
      showToast(`Archived ${result.archived} works`, "success");
      invalidate();
    },
    onError: () => {
      setBulkArchivingIds(new Set());
      showToast("Bulk archive failed", "error");
    },
  });

  const bulkDismissMutation = useMutation({
    mutationFn: (ids: number[]) => bulkDismiss(ids),
    onSuccess: () => {
      setBulkDismissingIds(new Set());
      showToast("Dismissed selected works", "success");
      invalidate();
    },
    onError: () => {
      setBulkDismissingIds(new Set());
      showToast("Bulk dismiss failed", "error");
    },
  });

  const handleBulkArchive = () => {
    const ids = Array.from(selectedIds);
    setBulkArchivingIds(new Set(ids));
    setSelectedIds(new Set());
    bulkArchiveMutation.mutate(ids);
  };

  const handleBulkDismiss = () => {
    const ids = Array.from(selectedIds);
    setBulkDismissingIds(new Set(ids));
    setSelectedIds(new Set());
    bulkDismissMutation.mutate(ids);
  };

  const bulkBusy = bulkArchiveMutation.isPending || bulkDismissMutation.isPending;

  const toggleSelect = (id: number) => {
    setSelectedIds((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  };

  const items = data?.items || [];
  const total = data?.total || 0;
  const totalPages = Math.ceil(total / PAGE_SIZE);
  const tags = stats || [];

  return (
    <div className="mx-auto max-w-4xl px-4 py-6">
      <div className="mb-6 flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-bold text-gray-900 dark:text-gray-100">
            New Works Feed
          </h1>
          <p className="text-sm text-gray-500 dark:text-gray-400">
            Discoveries from the Archive Scanner
          </p>
        </div>

        <button
          onClick={() => pollMutation.mutate()}
          disabled={isPolling || !config?.config_exists}
          className="inline-flex items-center gap-2 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700 disabled:opacity-50"
        >
          {isPolling ? (
            <Loader2 className="h-4 w-4 animate-spin" />
          ) : (
            <RefreshCw className="h-4 w-4" />
          )}
          {isPolling ? "Polling..." : "Poll Now"}
        </button>
      </div>

      {!configLoading && !config?.config_path && (
        <div className="mb-4 flex items-start gap-2 rounded-lg bg-amber-50 p-4 dark:bg-amber-900/20">
          <AlertCircle className="mt-0.5 h-5 w-5 shrink-0 text-amber-500" />
          <div>
            <p className="text-sm font-medium text-amber-800 dark:text-amber-300">
              Scanner not configured
            </p>
            <p className="mt-1 text-sm text-amber-700 dark:text-amber-400">
              Set the path to the Archive Scanner&apos;s config.json in{" "}
              <Link
                to="/settings/scanner"
                className="font-medium underline hover:no-underline"
              >
                Scanner Settings
              </Link>
              .
            </p>
          </div>
        </div>
      )}

      {!configLoading && config?.config_path && !config.config_exists && (
        <div className="mb-4 flex items-start gap-2 rounded-lg bg-red-50 p-4 dark:bg-red-900/20">
          <AlertCircle className="mt-0.5 h-5 w-5 shrink-0 text-red-500" />
          <div>
            <p className="text-sm font-medium text-red-800 dark:text-red-300">
              Config file not found
            </p>
            <p className="mt-1 text-sm text-red-700 dark:text-red-400">
              The file at <code className="text-xs">{config.config_path}</code>{" "}
              could not be read. Check the path in{" "}
              <Link
                to="/settings/scanner"
                className="font-medium underline hover:no-underline"
              >
                Scanner Settings
              </Link>
              .
            </p>
          </div>
        </div>
      )}

      <div className="mb-4 flex flex-wrap items-center gap-3">
        <div className="flex items-center gap-2">
          <Filter className="h-4 w-4 text-gray-400" />
          <select
            value={tagFilter || ""}
            onChange={(e) => {
              setTagFilter(e.target.value || undefined);
              setPage(0);
            }}
            className="rounded-lg border border-gray-300 px-3 py-1.5 text-sm dark:border-gray-600 dark:bg-gray-700 dark:text-gray-100"
          >
            <option value="">All Tags</option>
            {tags.map((t) => (
              <option key={t.scanner_tag} value={t.scanner_tag}>
                {t.scanner_tag} ({t.new} new)
              </option>
            ))}
          </select>
        </div>

        <label className="flex items-center gap-1.5 text-sm text-gray-600 dark:text-gray-400">
          <input
            type="checkbox"
            checked={showArchived}
            onChange={(e) => {
              setShowArchived(e.target.checked);
              setPage(0);
            }}
            className="h-4 w-4 rounded border-gray-300 dark:border-gray-600"
          />
          Show archived
        </label>

        <label className="flex items-center gap-1.5 text-sm text-gray-600 dark:text-gray-400">
          <input
            type="checkbox"
            checked={showDismissed}
            onChange={(e) => {
              setShowDismissed(e.target.checked);
              setPage(0);
            }}
            className="h-4 w-4 rounded border-gray-300 dark:border-gray-600"
          />
          Show dismissed
        </label>

        {(selectedIds.size > 0 || bulkBusy) && (
          <div className="flex items-center gap-2 ml-auto">
            {selectedIds.size > 0 && (
              <span className="text-sm text-gray-500">
                {selectedIds.size} selected
              </span>
            )}
            <button
              onClick={handleBulkArchive}
              disabled={bulkDismissMutation.isPending || selectedIds.size === 0}
              className="inline-flex items-center gap-1 rounded px-2 py-1 text-xs font-medium text-green-600 hover:bg-green-50 dark:text-green-400 dark:hover:bg-green-900/20 disabled:opacity-50 disabled:cursor-not-allowed"
            >
              {bulkArchiveMutation.isPending ? (
                <Loader2 className="h-3 w-3 animate-spin" />
              ) : (
                <Archive className="h-3 w-3" />
              )}
              {bulkArchiveMutation.isPending ? "Archiving..." : "Archive"}
            </button>
            <button
              onClick={handleBulkDismiss}
              disabled={bulkArchiveMutation.isPending || selectedIds.size === 0}
              className="inline-flex items-center gap-1 rounded px-2 py-1 text-xs font-medium text-gray-500 hover:bg-gray-100 dark:text-gray-400 dark:hover:bg-gray-700 disabled:opacity-50 disabled:cursor-not-allowed"
            >
              {bulkDismissMutation.isPending ? (
                <Loader2 className="h-3 w-3 animate-spin" />
              ) : (
                <EyeOff className="h-3 w-3" />
              )}
              {bulkDismissMutation.isPending ? "Dismissing..." : "Dismiss"}
            </button>
          </div>
        )}
      </div>

      {isLoading ? (
        <div className="space-y-3">
          <CardSkeleton />
          <CardSkeleton />
          <CardSkeleton />
        </div>
      ) : items.length === 0 ? (
        <div className="rounded-lg border border-dashed border-gray-300 p-8 text-center dark:border-gray-600">
          <p className="text-gray-500 dark:text-gray-400">
            No discoveries yet. Make sure the Archive Scanner is configured in
            SQLite mode and has run at least once.
          </p>
        </div>
      ) : (
        <div className="space-y-3">
          {items.map((d) => (
            <DiscoveryCard
              key={d.id}
              discovery={d}
              onArchive={handleArchive}
              onDismiss={handleDismiss}
              selected={selectedIds.has(d.id)}
              onSelect={toggleSelect}
              isPolling={isPolling}
              bulkArchiving={bulkArchivingIds.has(d.id) || archivingIds.has(d.id)}
              bulkDismissing={bulkDismissingIds.has(d.id) || dismissingIds.has(d.id)}
            />
          ))}
        </div>
      )}

      {totalPages > 1 && (
        <div className="mt-4 flex items-center justify-between">
          <button
            onClick={() => setPage((p) => Math.max(0, p - 1))}
            disabled={page === 0}
            className="inline-flex items-center gap-1 rounded px-3 py-1.5 text-sm text-gray-600 hover:bg-gray-100 disabled:opacity-50 dark:text-gray-400 dark:hover:bg-gray-700"
          >
            <ChevronLeft className="h-4 w-4" />
            Previous
          </button>
          <span className="text-sm text-gray-500">
            Page {page + 1} of {totalPages}
          </span>
          <button
            onClick={() => setPage((p) => Math.min(totalPages - 1, p + 1))}
            disabled={page >= totalPages - 1}
            className="inline-flex items-center gap-1 rounded px-3 py-1.5 text-sm text-gray-600 hover:bg-gray-100 disabled:opacity-50 dark:text-gray-400 dark:hover:bg-gray-700"
          >
            Next
            <ChevronRight className="h-4 w-4" />
          </button>
        </div>
      )}
    </div>
  );
}

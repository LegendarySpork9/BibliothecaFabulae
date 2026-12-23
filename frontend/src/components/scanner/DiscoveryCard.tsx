import {
  Archive,
  BookOpen,
  CheckCircle,
  ExternalLink,
  EyeOff,
  Loader2,
  Lock,
  RefreshCw,
  XCircle,
} from "lucide-react";
import { useState } from "react";

import type { ScannerDiscovery } from "../../api/scanner";
import { SiteTierBadge } from "./SiteTierBadge";

const SITE_TIERS: Record<string, { tier: number; tierLabel: string; name: string }> = {
  ao3: { tier: 1, tierLabel: "Stable", name: "AO3" },
  fimfiction: { tier: 1, tierLabel: "Stable", name: "Fimfiction" },
  spacebattles: { tier: 1, tierLabel: "Stable", name: "SpaceBattles" },
  sufficientvelocity: { tier: 1, tierLabel: "Stable", name: "Sufficient Velocity" },
  wattpad: { tier: 2, tierLabel: "Experimental", name: "Wattpad" },
  quotev: { tier: 2, tierLabel: "Experimental", name: "Quotev" },
  ffnet: { tier: 1, tierLabel: "Stable", name: "FFNet" },
};

interface DiscoveryCardProps {
  discovery: ScannerDiscovery;
  onArchive: (id: number) => Promise<void>;
  onDismiss: (id: number) => Promise<void>;
  selected?: boolean;
  onSelect?: (id: number) => void;
  isPolling?: boolean;
  bulkArchiving?: boolean;
  bulkDismissing?: boolean;
}

export function DiscoveryCard({
  discovery,
  onArchive,
  onDismiss,
  selected,
  onSelect,
  isPolling,
  bulkArchiving,
  bulkDismissing,
}: DiscoveryCardProps) {
  const [archiving, setArchiving] = useState(false);
  const [dismissing, setDismissing] = useState(false);

  const site = SITE_TIERS[discovery.source_site] || {
    tier: 2,
    tierLabel: "Unknown",
    name: discovery.source_site,
  };

  const isPending = discovery.enrichment_status === "pending";
  const isFailed = discovery.enrichment_status === "failed";
  const isEnriching = (isPending || isFailed) && isPolling;
  const isArchiving = archiving || !!bulkArchiving;
  const isDismissing = dismissing || !!bulkDismissing;
  const actionsDisabled = isPending || isEnriching || isArchiving || isDismissing;

  const handleArchive = async () => {
    setArchiving(true);
    try {
      await onArchive(discovery.id);
    } finally {
      setArchiving(false);
    }
  };

  const handleDismiss = async () => {
    setDismissing(true);
    try {
      await onDismiss(discovery.id);
    } finally {
      setDismissing(false);
    }
  };

  const handleCardClick = (e: React.MouseEvent) => {
    if (
      (e.target as HTMLElement).closest("a, button") ||
      !onSelect ||
      discovery.is_archived ||
      discovery.is_dismissed
    )
      return;
    onSelect(discovery.id);
  };

  return (
    <div
      onClick={handleCardClick}
      className={`rounded-lg border p-4 transition-colors ${
        selected
          ? "border-indigo-400 bg-indigo-50/50 ring-1 ring-indigo-400 dark:border-indigo-500 dark:bg-indigo-900/10 dark:ring-indigo-500"
          : discovery.is_archived
            ? "border-green-200 bg-green-50/50 dark:border-green-800 dark:bg-green-900/10"
            : discovery.is_dismissed
              ? "border-gray-200 bg-gray-50/50 opacity-60 dark:border-gray-700 dark:bg-gray-800/50"
              : "border-gray-200 bg-white dark:border-gray-700 dark:bg-gray-800"
      } ${onSelect && !discovery.is_archived && !discovery.is_dismissed ? "cursor-pointer" : ""}`}
    >
      <div className="flex items-start gap-3">
        <div className="min-w-0 flex-1">
          <div className="flex items-center gap-2 flex-wrap">
            <SiteTierBadge tier={site.tier} tierLabel={site.name} />

            {isEnriching && (
              <span className="inline-flex items-center gap-1 text-xs text-amber-500">
                <RefreshCw className="h-3 w-3 animate-spin" />
                Enriching metadata...
              </span>
            )}

            {isPending && !isPolling && (
              <span className="inline-flex items-center gap-1 text-xs text-gray-500 dark:text-gray-400">
                <Loader2 className="h-3 w-3 animate-spin" />
                Awaiting enrichment
              </span>
            )}

            {isFailed && !isPolling && (
              <span className="inline-flex items-center gap-1 text-xs text-red-500">
                <XCircle className="h-3 w-3" />
                Metadata unavailable
              </span>
            )}

            {discovery.is_restricted && (
              <span className="inline-flex items-center gap-1 text-xs text-red-500">
                <Lock className="h-3 w-3" />
                Restricted
              </span>
            )}

            {discovery.is_complete && (
              <span className="inline-flex items-center gap-1 text-xs text-green-600 dark:text-green-400">
                <CheckCircle className="h-3 w-3" />
                Complete
              </span>
            )}

            {discovery.is_archived && (
              <span className="inline-flex items-center gap-1 text-xs text-green-600 dark:text-green-400">
                <Archive className="h-3 w-3" />
                Archived
              </span>
            )}
          </div>

          <h3 className="mt-1 text-sm font-semibold text-gray-900 dark:text-gray-100">
            {discovery.title || `Work #${discovery.source_id}`}
          </h3>

          {discovery.authors.length > 0 && (
            <p className="text-xs text-gray-500 dark:text-gray-400">
              by {discovery.authors.join(", ")}
            </p>
          )}

          <div className="mt-1 flex items-center gap-3 text-xs text-gray-500 dark:text-gray-400">
            {discovery.word_count != null && discovery.word_count > 0 && (
              <span>{discovery.word_count.toLocaleString()} words</span>
            )}
            {discovery.chapter_count && (
              <span>{discovery.chapter_count} chapters</span>
            )}
            {discovery.rating && <span>{discovery.rating}</span>}
            {discovery.date_posted && (
              <span>
                {new Date(discovery.date_posted).toLocaleDateString()}
              </span>
            )}
          </div>

          {discovery.summary && (
            <p className="mt-2 text-xs text-gray-600 dark:text-gray-300 line-clamp-3">
              {discovery.summary}
            </p>
          )}

          {isFailed && !isPolling && discovery.enrichment_error && (
            <p className="mt-1 text-xs text-red-500 italic">
              {discovery.enrichment_error}
            </p>
          )}
        </div>

        <div className="flex shrink-0 flex-col gap-1">
          <a
            href={discovery.source_url}
            target="_blank"
            rel="noopener noreferrer"
            className="inline-flex items-center gap-1 rounded px-2 py-1 text-xs text-blue-600 hover:bg-blue-50 dark:text-blue-400 dark:hover:bg-blue-900/20"
          >
            <ExternalLink className="h-3 w-3" />
            View
          </a>

          {!discovery.is_archived && !discovery.is_dismissed && (
            <>
              <button
                onClick={handleArchive}
                disabled={actionsDisabled}
                className="inline-flex items-center gap-1 rounded px-2 py-1 text-xs text-green-600 hover:bg-green-50 dark:text-green-400 dark:hover:bg-green-900/20 disabled:opacity-50"
              >
                {isArchiving ? (
                  <Loader2 className="h-3 w-3 animate-spin" />
                ) : (
                  <BookOpen className="h-3 w-3" />
                )}
                Archive
              </button>
              <button
                onClick={handleDismiss}
                disabled={actionsDisabled}
                className="inline-flex items-center gap-1 rounded px-2 py-1 text-xs text-gray-500 hover:bg-gray-100 dark:text-gray-400 dark:hover:bg-gray-700 disabled:opacity-50"
              >
                {isDismissing ? (
                  <Loader2 className="h-3 w-3 animate-spin" />
                ) : (
                  <EyeOff className="h-3 w-3" />
                )}
                Dismiss
              </button>
            </>
          )}
        </div>
      </div>
    </div>
  );
}

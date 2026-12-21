import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Trash2 } from "lucide-react";
import { useState } from "react";

import {
  clearAllAudioCache,
  deleteFicAudio,
  getAudioCacheSummary,
  getAudioStorage,
  updateAudioStorage,
} from "../../api/audio";
import { CardSkeleton } from "../../components/ui/LoadingSkeleton";
import { useToast } from "../../hooks/useToast";

function formatBytes(bytes: number): string {
  if (bytes === 0) return "0 B";
  const k = 1024;
  const sizes = ["B", "KB", "MB", "GB", "TB"];
  const i = Math.floor(Math.log(bytes) / Math.log(k));
  return parseFloat((bytes / Math.pow(k, i)).toFixed(1)) + " " + sizes[i];
}

export function AudioSettingsPage() {
  const { showToast } = useToast();
  const queryClient = useQueryClient();
  const [showClearConfirm, setShowClearConfirm] = useState(false);

  const storageQuery = useQuery({
    queryKey: ["audio-storage"],
    queryFn: getAudioStorage,
  });

  const summaryQuery = useQuery({
    queryKey: ["audio-cache-summary"],
    queryFn: getAudioCacheSummary,
  });

  const updateMutation = useMutation({
    mutationFn: updateAudioStorage,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["audio-storage"] });
      showToast("Audio settings updated", "success");
    },
    onError: () => showToast("Failed to update settings", "error"),
  });

  const clearMutation = useMutation({
    mutationFn: clearAllAudioCache,
    onSuccess: (data) => {
      queryClient.invalidateQueries({ queryKey: ["audio-storage"] });
      queryClient.invalidateQueries({ queryKey: ["audio-cache-summary"] });
      showToast(`Cleared ${data.deleted} cached chapters`, "success");
    },
    onError: () => showToast("Failed to clear audio cache", "error"),
  });

  const deleteFicMutation = useMutation({
    mutationFn: ({ ficId, audioType }: { ficId: number; audioType?: string }) =>
      deleteFicAudio(ficId, audioType),
    onSuccess: (data) => {
      queryClient.invalidateQueries({ queryKey: ["audio-storage"] });
      queryClient.invalidateQueries({ queryKey: ["audio-cache-summary"] });
      showToast(`Deleted ${data.deleted} cached chapter(s)`, "success");
      setDeletingFicId(null);
    },
    onError: () => showToast("Failed to delete audio", "error"),
  });

  const storage = storageQuery.data;
  const summary = summaryQuery.data;

  const [budgetMb, setBudgetMb] = useState<number | null>(null);
  const [ttlDays, setTtlDays] = useState<number | null>(null);
  const [deletingFicId, setDeletingFicId] = useState<number | null>(null);
  const [confirmDeleteType, setConfirmDeleteType] = useState<string | null>(null);

  const effectiveBudget = budgetMb ?? storage?.config.max_budget_mb ?? 5000;
  const effectiveTtl = ttlDays ?? storage?.config.cache_ttl_days ?? 7;

  if (storageQuery.isLoading) return <CardSkeleton />;

  return (
    <div className="space-y-6">
      <div className="rounded-xl bg-white dark:bg-gray-800 shadow-sm border border-gray-200 dark:border-gray-700 p-6 space-y-6">
        <div>
          <h3 className="text-sm font-medium text-gray-500 dark:text-gray-400 mb-3">
            Audio Cache Usage
          </h3>

          {storage && (
            <>
              <div className="h-3 bg-gray-200 dark:bg-gray-700 rounded-full overflow-hidden mb-2">
                <div
                  className={`h-full rounded-full transition-all ${
                    storage.utilization_pct > 90
                      ? "bg-red-500"
                      : storage.utilization_pct > 70
                        ? "bg-amber-500"
                        : "bg-indigo-500"
                  }`}
                  style={{
                    width: `${Math.min(100, storage.utilization_pct)}%`,
                  }}
                />
              </div>
              <div className="flex justify-between text-sm text-gray-600 dark:text-gray-400">
                <span>{formatBytes(storage.total_bytes)} used</span>
                <span>{storage.budget_mb} MB budget</span>
              </div>
              <p className="text-xs text-gray-500 mt-1">
                {storage.cached_chapters} chapter
                {storage.cached_chapters !== 1 ? "s" : ""} cached
              </p>
            </>
          )}
        </div>

        <div className="border-t border-gray-200 dark:border-gray-700 pt-4 space-y-4">
          <h3 className="text-sm font-medium text-gray-500 dark:text-gray-400">
            Configuration
          </h3>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label className="block text-sm text-gray-600 dark:text-gray-400 mb-1">
                Max Budget (MB)
              </label>
              <input
                type="number"
                value={effectiveBudget}
                onChange={(e) => setBudgetMb(Number(e.target.value))}
                min={100}
                className="w-full rounded-lg border border-gray-300 dark:border-gray-600 bg-white dark:bg-gray-700 px-3 py-2 text-sm text-gray-900 dark:text-gray-100 focus:outline-none focus:ring-2 focus:ring-indigo-500"
              />
            </div>
            <div>
              <label className="block text-sm text-gray-600 dark:text-gray-400 mb-1">
                Cache TTL (days)
              </label>
              <input
                type="number"
                value={effectiveTtl}
                onChange={(e) => setTtlDays(Number(e.target.value))}
                min={1}
                className="w-full rounded-lg border border-gray-300 dark:border-gray-600 bg-white dark:bg-gray-700 px-3 py-2 text-sm text-gray-900 dark:text-gray-100 focus:outline-none focus:ring-2 focus:ring-indigo-500"
              />
            </div>
          </div>

          <label className="flex items-center gap-2 text-sm text-gray-600 dark:text-gray-400">
            <input
              type="checkbox"
              checked={
                storage?.config.favourite_retention_permanent ?? true
              }
              onChange={(e) =>
                updateMutation.mutate({
                  favourite_retention_permanent: e.target.checked,
                })
              }
              className="rounded border-gray-600 bg-gray-700 text-indigo-600 focus:ring-indigo-500"
            />
            Keep audio for favourite fics permanently
          </label>

          {(budgetMb !== null || ttlDays !== null) && (
            <button
              onClick={() => {
                updateMutation.mutate({
                  ...(budgetMb !== null ? { max_budget_mb: budgetMb } : {}),
                  ...(ttlDays !== null ? { cache_ttl_days: ttlDays } : {}),
                });
                setBudgetMb(null);
                setTtlDays(null);
              }}
              disabled={updateMutation.isPending}
              className="rounded-lg bg-indigo-600 px-4 py-2 text-sm text-white hover:bg-indigo-700 disabled:opacity-50"
            >
              Save Changes
            </button>
          )}
        </div>

        <div className="border-t border-gray-200 dark:border-gray-700 pt-4">
          <button
            onClick={() => setShowClearConfirm(true)}
            disabled={clearMutation.isPending}
            className="rounded-lg border border-red-300 dark:border-red-700 text-red-600 dark:text-red-400 px-4 py-2 text-sm hover:bg-red-50 dark:hover:bg-red-900/20 disabled:opacity-50"
          >
            Clear All Audio Cache
          </button>
        </div>
      </div>

      {showClearConfirm && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50">
          <div className="bg-white dark:bg-gray-800 rounded-lg shadow-xl w-full max-w-sm mx-4 p-6">
            <h3 className="text-lg font-semibold text-gray-900 dark:text-gray-100 mb-2">
              Clear Audio Cache
            </h3>
            <p className="text-sm text-gray-600 dark:text-gray-400 mb-6">
              Delete all cached audio? This cannot be undone.
            </p>
            <div className="flex justify-end gap-3">
              <button
                onClick={() => setShowClearConfirm(false)}
                className="px-4 py-2 text-sm font-medium text-gray-700 dark:text-gray-300 bg-gray-100 dark:bg-gray-700 rounded-md hover:bg-gray-200 dark:hover:bg-gray-600 transition-colors"
              >
                Cancel
              </button>
              <button
                onClick={() => {
                  setShowClearConfirm(false);
                  clearMutation.mutate();
                }}
                disabled={clearMutation.isPending}
                className="px-4 py-2 text-sm font-medium text-white bg-red-600 rounded-md hover:bg-red-700 disabled:opacity-50 transition-colors"
              >
                {clearMutation.isPending ? "Clearing..." : "Clear"}
              </button>
            </div>
          </div>
        </div>
      )}

      {deletingFicId !== null && (() => {
        const ficSummary = summary?.find((s) => s.fic_id === deletingFicId);
        const types = ficSummary?.audio_types ? Object.keys(ficSummary.audio_types) : [];
        const ficTitle = ficSummary?.fic_title ?? "this fic";

        if (confirmDeleteType !== null) {
          const label = confirmDeleteType === "all" ? "all" : `${confirmDeleteType}`;
          return (
            <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50">
              <div className="bg-white dark:bg-gray-800 rounded-lg shadow-xl w-full max-w-sm mx-4 p-6">
                <h3 className="text-lg font-semibold text-gray-900 dark:text-gray-100 mb-2">
                  Confirm Deletion
                </h3>
                <p className="text-sm text-gray-600 dark:text-gray-400 mb-6">
                  Delete {label} cached audio for &ldquo;{ficTitle}&rdquo;? This cannot be undone.
                </p>
                <div className="flex justify-end gap-3">
                  <button
                    onClick={() => setConfirmDeleteType(null)}
                    className="px-4 py-2 text-sm font-medium text-gray-700 dark:text-gray-300 bg-gray-100 dark:bg-gray-700 rounded-md hover:bg-gray-200 dark:hover:bg-gray-600 transition-colors"
                  >
                    Back
                  </button>
                  <button
                    onClick={() => {
                      deleteFicMutation.mutate({
                        ficId: deletingFicId,
                        audioType: confirmDeleteType === "all" ? undefined : confirmDeleteType,
                      });
                      setConfirmDeleteType(null);
                    }}
                    className="px-4 py-2 text-sm font-medium text-white bg-red-600 rounded-md hover:bg-red-700 transition-colors"
                  >
                    Delete
                  </button>
                </div>
              </div>
            </div>
          );
        }

        return (
          <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50">
            <div className="bg-white dark:bg-gray-800 rounded-lg shadow-xl w-full max-w-sm mx-4 p-6">
              <h3 className="text-lg font-semibold text-gray-900 dark:text-gray-100 mb-1">
                Delete Audio
              </h3>
              <p className="text-sm text-gray-600 dark:text-gray-400 mb-5">
                {ficTitle}
              </p>
              <div className="space-y-2 mb-5">
                <button
                  onClick={() => setConfirmDeleteType("all")}
                  className="w-full px-4 py-2.5 text-sm font-medium text-white bg-red-600 rounded-lg hover:bg-red-700 transition-colors"
                >
                  Delete All Audio
                </button>
                {types.map((type) => (
                  <button
                    key={type}
                    onClick={() => setConfirmDeleteType(type)}
                    className="w-full px-4 py-2.5 text-sm font-medium text-red-400 bg-gray-100 dark:bg-gray-700 rounded-lg hover:bg-red-50 dark:hover:bg-red-900/20 transition-colors"
                  >
                    Delete {type.charAt(0).toUpperCase() + type.slice(1)} Only
                    <span className="text-gray-500 ml-1">
                      ({ficSummary?.audio_types[type]} chapter{ficSummary?.audio_types[type] !== 1 ? "s" : ""})
                    </span>
                  </button>
                ))}
              </div>
              <button
                onClick={() => setDeletingFicId(null)}
                className="w-full px-4 py-2 text-sm font-medium text-gray-700 dark:text-gray-300 bg-gray-100 dark:bg-gray-700 rounded-lg hover:bg-gray-200 dark:hover:bg-gray-600 transition-colors"
              >
                Cancel
              </button>
            </div>
          </div>
        );
      })()}

      {summary && summary.length > 0 && (
        <div className="rounded-xl bg-white dark:bg-gray-800 shadow-sm border border-gray-200 dark:border-gray-700 p-6">
          <h3 className="text-sm font-medium text-gray-500 dark:text-gray-400 mb-3">
            Cached Fics
          </h3>
          <div className="space-y-2">
            {summary.map((item) => (
              <div
                key={item.fic_id}
                className="flex items-center justify-between py-2 border-b border-gray-100 dark:border-gray-700 last:border-0"
              >
                <div>
                  <span className="text-sm text-gray-900 dark:text-gray-100">
                    {item.fic_title}
                  </span>
                  <span className="text-xs text-gray-500 ml-2">
                    {item.chapter_count} chapter
                    {item.chapter_count !== 1 ? "s" : ""}
                    {item.audio_types && Object.keys(item.audio_types).length > 0
                      ? ` · ${Object.entries(item.audio_types).map(([t, c]) => `${c} ${t}`).join(", ")}`
                      : ""} ·{" "}
                    {formatBytes(item.total_bytes)}
                  </span>
                </div>
                <button
                  onClick={() => setDeletingFicId(item.fic_id)}
                  disabled={deleteFicMutation.isPending}
                  className="p-1.5 rounded text-gray-400 hover:text-red-500 transition-colors"
                  title="Delete audio"
                >
                  <Trash2 className="h-4 w-4" />
                </button>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

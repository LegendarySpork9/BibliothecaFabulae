import { AlertTriangle, ChevronRight, Loader2, X } from "lucide-react";
import { useContext, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import {
  addTrackedTag,
  getScannerSites,
  type ScannableSite,
} from "../../api/scanner";
import { ToastContext } from "../../contexts/ToastContext";
import { SiteTierBadge } from "./SiteTierBadge";

interface AddTrackedTagModalProps {
  open: boolean;
  onClose: () => void;
}

type Step = "site" | "tag" | "date" | "confirm";

export function AddTrackedTagModal({ open, onClose }: AddTrackedTagModalProps) {
  const { showToast } = useContext(ToastContext);
  const queryClient = useQueryClient();

  const [step, setStep] = useState<Step>("site");
  const [selectedSite, setSelectedSite] = useState<ScannableSite | null>(null);
  const [tagValue, setTagValue] = useState("");
  const [displayName, setDisplayName] = useState("");
  const [trackFromMode, setTrackFromMode] = useState<"now" | "custom">("now");
  const [customDate, setCustomDate] = useState("");

  const { data: sites = [] } = useQuery({
    queryKey: ["scanner", "sites"],
    queryFn: getScannerSites,
    enabled: open,
  });

  const addMutation = useMutation({
    mutationFn: addTrackedTag,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["scanner", "tags"] });
      showToast("Tag added successfully", "success");
      handleClose();
    },
    onError: (error: Error) => {
      showToast(error.message || "Failed to add tag", "error");
    },
  });

  const handleClose = () => {
    setStep("site");
    setSelectedSite(null);
    setTagValue("");
    setDisplayName("");
    setTrackFromMode("now");
    setCustomDate("");
    onClose();
  };

  const handleSelectSite = (site: ScannableSite) => {
    setSelectedSite(site);
    setStep("tag");
  };

  const handleTagNext = () => {
    if (!tagValue.trim()) return;
    setStep("date");
  };

  const handleSubmit = () => {
    if (!selectedSite || !tagValue.trim()) return;

    const trackFrom =
      trackFromMode === "now"
        ? new Date().toISOString().slice(0, 10) + "T00:00:00Z"
        : customDate + "T00:00:00Z";

    addMutation.mutate({
      site: selectedSite.key,
      tag: tagValue.trim(),
      track_from: trackFrom,
      display_name: displayName.trim() || undefined,
    });
  };

  if (!open) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50">
      <div className="w-full max-w-lg rounded-lg bg-white p-6 shadow-xl dark:bg-gray-800">
        <div className="flex items-center justify-between mb-4">
          <h2 className="text-lg font-semibold text-gray-900 dark:text-gray-100">
            Add Tracked Tag
          </h2>
          <button
            onClick={handleClose}
            className="rounded p-1 text-gray-400 hover:text-gray-600 dark:hover:text-gray-300"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        {step === "site" && (
          <div>
            <p className="mb-3 text-sm text-gray-500 dark:text-gray-400">
              Select a source site to track
            </p>
            <div className="space-y-2">
              {sites.map((site) => (
                <button
                  key={site.key}
                  onClick={() => handleSelectSite(site)}
                  className="flex w-full items-center justify-between rounded-lg border border-gray-200 p-3 text-left transition-colors hover:bg-gray-50 dark:border-gray-700 dark:hover:bg-gray-700"
                >
                  <div className="flex items-center gap-3">
                    <span className="font-medium text-gray-900 dark:text-gray-100">
                      {site.name}
                    </span>
                    <SiteTierBadge tier={site.tier} tierLabel={site.tier_label} />
                  </div>
                  <ChevronRight className="h-4 w-4 text-gray-400" />
                </button>
              ))}
            </div>
          </div>
        )}

        {step === "tag" && selectedSite && (
          <div>
            <div className="mb-3 flex items-center gap-2">
              <button
                onClick={() => setStep("site")}
                className="text-sm text-blue-600 hover:underline dark:text-blue-400"
              >
                Back
              </button>
              <span className="text-sm text-gray-400">/</span>
              <span className="text-sm font-medium text-gray-900 dark:text-gray-100">
                {selectedSite.name}
              </span>
              <SiteTierBadge
                tier={selectedSite.tier}
                tierLabel={selectedSite.tier_label}
              />
            </div>

            {selectedSite.tier === 2 && (
              <div className="mb-3 flex items-start gap-2 rounded-lg bg-amber-50 p-3 dark:bg-amber-900/20">
                <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-500" />
                <p className="text-xs text-amber-700 dark:text-amber-400">
                  This adapter is experimental and may break without notice.
                </p>
              </div>
            )}

            <div className="space-y-3">
              <div>
                <label className="block text-sm font-medium text-gray-700 dark:text-gray-300">
                  Tag
                </label>
                <input
                  type="text"
                  value={tagValue}
                  onChange={(e) => setTagValue(e.target.value)}
                  placeholder={selectedSite.tag_format}
                  className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2 text-sm dark:border-gray-600 dark:bg-gray-700 dark:text-gray-100"
                />
                <p className="mt-1 text-xs text-gray-500 dark:text-gray-400">
                  {selectedSite.tag_help}
                </p>
              </div>

              <div>
                <label className="block text-sm font-medium text-gray-700 dark:text-gray-300">
                  Display Name{" "}
                  <span className="font-normal text-gray-400">(optional)</span>
                </label>
                <input
                  type="text"
                  value={displayName}
                  onChange={(e) => setDisplayName(e.target.value)}
                  placeholder="Human-friendly name for this tag"
                  className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2 text-sm dark:border-gray-600 dark:bg-gray-700 dark:text-gray-100"
                />
              </div>
            </div>

            <div className="mt-4 flex justify-end">
              <button
                onClick={handleTagNext}
                disabled={!tagValue.trim()}
                className="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700 disabled:opacity-50"
              >
                Next
              </button>
            </div>
          </div>
        )}

        {step === "date" && selectedSite && (
          <div>
            <div className="mb-3 flex items-center gap-2">
              <button
                onClick={() => setStep("tag")}
                className="text-sm text-blue-600 hover:underline dark:text-blue-400"
              >
                Back
              </button>
              <span className="text-sm text-gray-400">/</span>
              <span className="text-sm text-gray-500 dark:text-gray-400">
                {selectedSite.name}: {tagValue}
              </span>
            </div>

            <p className="mb-3 text-sm text-gray-500 dark:text-gray-400">
              Only notify about works posted after this date
            </p>

            <div className="space-y-3">
              <label className="flex items-center gap-2">
                <input
                  type="radio"
                  name="track_from"
                  checked={trackFromMode === "now"}
                  onChange={() => setTrackFromMode("now")}
                  className="h-4 w-4 border-gray-300 text-indigo-600"
                />
                <span className="text-sm text-gray-900 dark:text-gray-100">
                  From now
                </span>
              </label>

              <label className="flex items-center gap-2">
                <input
                  type="radio"
                  name="track_from"
                  checked={trackFromMode === "custom"}
                  onChange={() => setTrackFromMode("custom")}
                  className="h-4 w-4 border-gray-300 text-indigo-600"
                />
                <span className="text-sm text-gray-900 dark:text-gray-100">
                  Custom date
                </span>
              </label>

              {trackFromMode === "custom" && (
                <input
                  type="date"
                  value={customDate}
                  onChange={(e) => setCustomDate(e.target.value)}
                  className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm dark:border-gray-600 dark:bg-gray-700 dark:text-gray-100"
                />
              )}
            </div>

            <div className="mt-4 flex justify-end gap-2">
              <button
                onClick={handleClose}
                className="rounded-lg border border-gray-300 px-4 py-2 text-sm text-gray-700 hover:bg-gray-50 dark:border-gray-600 dark:text-gray-300 dark:hover:bg-gray-700"
              >
                Cancel
              </button>
              <button
                onClick={handleSubmit}
                disabled={
                  addMutation.isPending ||
                  (trackFromMode === "custom" && !customDate)
                }
                className="inline-flex items-center gap-2 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700 disabled:opacity-50"
              >
                {addMutation.isPending && (
                  <Loader2 className="h-4 w-4 animate-spin" />
                )}
                Add Tag
              </button>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}

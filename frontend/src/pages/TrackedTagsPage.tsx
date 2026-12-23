import { AlertCircle, Check, Loader2, Pencil, Plus, Trash2, X } from "lucide-react";
import { useContext, useState } from "react";
import { Link } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import {
  deleteTrackedTag,
  getScannerConfig,
  getTrackedTags,
  updateTrackedTag,
  type TrackedTag,
} from "../api/scanner";
import { ToastContext } from "../contexts/ToastContext";
import { AddTrackedTagModal } from "../components/scanner/AddTrackedTagModal";
import { SiteTierBadge } from "../components/scanner/SiteTierBadge";
import { TableSkeleton } from "../components/ui/LoadingSkeleton";

const SITE_INFO: Record<string, { name: string; tier: number; tierLabel: string }> = {
  ao3: { name: "AO3", tier: 1, tierLabel: "Stable" },
  fimfiction: { name: "Fimfiction", tier: 1, tierLabel: "Stable" },
  spacebattles: { name: "SpaceBattles", tier: 1, tierLabel: "Stable" },
  sufficientvelocity: { name: "Sufficient Velocity", tier: 1, tierLabel: "Stable" },
  wattpad: { name: "Wattpad", tier: 2, tierLabel: "Experimental" },
  quotev: { name: "Quotev", tier: 2, tierLabel: "Experimental" },
  ffnet: { name: "FFNet", tier: 1, tierLabel: "Stable" },
};

function toDateInputValue(iso: string): string {
  return iso.slice(0, 10);
}

function toScannerDate(dateStr: string): string {
  return dateStr + "T00:00:00Z";
}

export function TrackedTagsPage() {
  const { showToast } = useContext(ToastContext);
  const queryClient = useQueryClient();
  const [modalOpen, setModalOpen] = useState(false);
  const [editingIndex, setEditingIndex] = useState<number | null>(null);
  const [editDisplayName, setEditDisplayName] = useState("");
  const [editTrackFrom, setEditTrackFrom] = useState("");
  const [deleteTarget, setDeleteTarget] = useState<{ index: number; name: string } | null>(null);

  const { data: config } = useQuery({
    queryKey: ["scanner", "config"],
    queryFn: getScannerConfig,
  });

  const { data: tags, isLoading } = useQuery({
    queryKey: ["scanner", "tags"],
    queryFn: getTrackedTags,
    enabled: !!config?.config_exists,
  });

  const deleteMutation = useMutation({
    mutationFn: deleteTrackedTag,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["scanner", "tags"] });
      showToast("Tag removed", "success");
    },
    onError: () => showToast("Failed to remove tag", "error"),
  });

  const updateMutation = useMutation({
    mutationFn: (vars: { index: number; data: { track_from?: string; display_name?: string } }) =>
      updateTrackedTag(vars.index, vars.data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["scanner", "tags"] });
      showToast("Tag updated", "success");
      setEditingIndex(null);
    },
    onError: () => showToast("Failed to update tag", "error"),
  });

  const handleDelete = (index: number, name: string) => {
    setDeleteTarget({ index, name });
  };

  const confirmDelete = () => {
    if (deleteTarget) {
      deleteMutation.mutate(deleteTarget.index);
      setDeleteTarget(null);
    }
  };

  const startEdit = (tag: TrackedTag) => {
    setEditingIndex(tag.index);
    setEditDisplayName(tag.display_name || "");
    setEditTrackFrom(tag.track_from ? toDateInputValue(tag.track_from) : "");
  };

  const cancelEdit = () => {
    setEditingIndex(null);
  };

  const saveEdit = () => {
    if (editingIndex === null) return;
    updateMutation.mutate({
      index: editingIndex,
      data: {
        display_name: editDisplayName,
        track_from: editTrackFrom ? toScannerDate(editTrackFrom) : undefined,
      },
    });
  };

  const configMissing = !config?.config_path;
  const configNotFound = config?.config_path && !config.config_exists;

  return (
    <div className="mx-auto max-w-4xl px-4 py-6">
      <div className="mb-6 flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-gray-900 dark:text-gray-100">
            Tracked Tags
          </h1>
          <p className="text-sm text-gray-500 dark:text-gray-400">
            Relationship tags tracked by the Archive Scanner
          </p>
        </div>

        <button
          onClick={() => setModalOpen(true)}
          disabled={!config?.config_exists}
          className="inline-flex items-center gap-2 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700 disabled:opacity-50"
        >
          <Plus className="h-4 w-4" />
          Add Tag
        </button>
      </div>

      {configMissing && (
        <div className="mb-4 flex items-start gap-2 rounded-lg bg-amber-50 p-4 dark:bg-amber-900/20">
          <AlertCircle className="mt-0.5 h-5 w-5 shrink-0 text-amber-500" />
          <div>
            <p className="text-sm font-medium text-amber-800 dark:text-amber-300">
              Scanner not configured
            </p>
            <p className="mt-1 text-sm text-amber-700 dark:text-amber-400">
              Set the path to the Archive Scanner's config.json in{" "}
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

      {configNotFound && (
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

      {isLoading ? (
        <TableSkeleton rows={3} />
      ) : !tags || tags.length === 0 ? (
        <div className="rounded-lg border border-dashed border-gray-300 p-8 text-center dark:border-gray-600">
          <p className="text-gray-500 dark:text-gray-400">
            {config?.config_exists
              ? "No tracked tags configured. Add a tag to start discovering new works."
              : "Configure the scanner to manage tracked tags."}
          </p>
        </div>
      ) : (
        <div className="overflow-hidden rounded-lg border border-gray-200 dark:border-gray-700">
          <table className="w-full text-sm">
            <thead className="bg-gray-50 dark:bg-gray-800">
              <tr>
                <th className="px-4 py-3 text-left font-medium text-gray-500 dark:text-gray-400">
                  Site
                </th>
                <th className="px-4 py-3 text-left font-medium text-gray-500 dark:text-gray-400">
                  Tag
                </th>
                <th className="px-4 py-3 text-left font-medium text-gray-500 dark:text-gray-400">
                  Track From
                </th>
                <th className="px-4 py-3 text-right font-medium text-gray-500 dark:text-gray-400">
                  Actions
                </th>
              </tr>
            </thead>
            <tbody className="divide-y divide-gray-200 dark:divide-gray-700">
              {tags.map((tag) => {
                const site = SITE_INFO[tag.site] || {
                  name: tag.site,
                  tier: 2,
                  tierLabel: "Unknown",
                };
                const isEditing = editingIndex === tag.index;
                return (
                  <tr
                    key={tag.index}
                    className="bg-white dark:bg-gray-800"
                  >
                    <td className="px-4 py-3">
                      <div className="flex items-center gap-2">
                        <span className="font-medium text-gray-900 dark:text-gray-100">
                          {site.name}
                        </span>
                        <SiteTierBadge
                          tier={site.tier}
                          tierLabel={site.tierLabel}
                        />
                      </div>
                    </td>
                    <td className="px-4 py-3">
                      {isEditing ? (
                        <div className="flex items-center gap-2">
                          <input
                            type="text"
                            value={editDisplayName}
                            onChange={(e) => setEditDisplayName(e.target.value)}
                            placeholder={tag.tag}
                            className="w-48 rounded border border-gray-300 px-2 py-1 text-sm dark:border-gray-600 dark:bg-gray-700 dark:text-gray-100"
                          />
                          <span className="text-xs text-gray-400">
                            ({tag.tag})
                          </span>
                        </div>
                      ) : (
                        <>
                          <span className="text-gray-900 dark:text-gray-100">
                            {tag.display_name || tag.tag}
                          </span>
                          {tag.display_name && (
                            <span className="ml-2 text-xs text-gray-400">
                              ({tag.tag})
                            </span>
                          )}
                        </>
                      )}
                    </td>
                    <td className="px-4 py-3 text-gray-500 dark:text-gray-400">
                      {isEditing ? (
                        <input
                          type="date"
                          value={editTrackFrom}
                          onChange={(e) => setEditTrackFrom(e.target.value)}
                          className="rounded border border-gray-300 px-2 py-1 text-xs dark:border-gray-600 dark:bg-gray-700 dark:text-gray-100"
                        />
                      ) : (
                        tag.track_from
                          ? new Date(tag.track_from).toLocaleDateString()
                          : "—"
                      )}
                    </td>
                    <td className="px-4 py-3 text-right">
                      {isEditing ? (
                        <div className="inline-flex items-center gap-1">
                          <button
                            onClick={saveEdit}
                            disabled={updateMutation.isPending}
                            className="inline-flex items-center gap-1 rounded px-2 py-1 text-xs text-green-600 hover:bg-green-50 dark:text-green-400 dark:hover:bg-green-900/20 disabled:opacity-50"
                          >
                            {updateMutation.isPending ? (
                              <Loader2 className="h-3 w-3 animate-spin" />
                            ) : (
                              <Check className="h-3 w-3" />
                            )}
                            Save
                          </button>
                          <button
                            onClick={cancelEdit}
                            className="inline-flex items-center gap-1 rounded px-2 py-1 text-xs text-gray-500 hover:bg-gray-100 dark:text-gray-400 dark:hover:bg-gray-700"
                          >
                            <X className="h-3 w-3" />
                            Cancel
                          </button>
                        </div>
                      ) : (
                        <div className="inline-flex items-center gap-1">
                          <button
                            onClick={() => startEdit(tag)}
                            className="inline-flex items-center gap-1 rounded px-2 py-1 text-xs text-blue-600 hover:bg-blue-50 dark:text-blue-400 dark:hover:bg-blue-900/20"
                          >
                            <Pencil className="h-3 w-3" />
                            Edit
                          </button>
                          <button
                            onClick={() =>
                              handleDelete(
                                tag.index,
                                tag.display_name || tag.tag
                              )
                            }
                            disabled={deleteMutation.isPending}
                            className="inline-flex items-center gap-1 rounded px-2 py-1 text-xs text-red-600 hover:bg-red-50 dark:text-red-400 dark:hover:bg-red-900/20 disabled:opacity-50"
                          >
                            {deleteMutation.isPending ? (
                              <Loader2 className="h-3 w-3 animate-spin" />
                            ) : (
                              <Trash2 className="h-3 w-3" />
                            )}
                            Remove
                          </button>
                        </div>
                      )}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}

      <AddTrackedTagModal
        open={modalOpen}
        onClose={() => setModalOpen(false)}
      />

      {deleteTarget && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50">
          <div className="bg-white dark:bg-gray-800 rounded-lg shadow-xl w-full max-w-sm mx-4 p-6">
            <h3 className="text-lg font-semibold text-gray-900 dark:text-gray-100 mb-2">
              Remove Tracked Tag
            </h3>
            <p className="text-sm text-gray-600 dark:text-gray-400 mb-6">
              Are you sure you want to remove &ldquo;{deleteTarget.name}&rdquo;?
              The Scanner will stop tracking this tag on its next run.
            </p>
            <div className="flex justify-end gap-3">
              <button
                onClick={() => setDeleteTarget(null)}
                className="px-4 py-2 text-sm font-medium text-gray-700 dark:text-gray-300 bg-gray-100 dark:bg-gray-700 rounded-md hover:bg-gray-200 dark:hover:bg-gray-600 transition-colors"
              >
                Cancel
              </button>
              <button
                onClick={confirmDelete}
                disabled={deleteMutation.isPending}
                className="px-4 py-2 text-sm font-medium text-white bg-red-600 rounded-md hover:bg-red-700 disabled:opacity-50 transition-colors"
              >
                {deleteMutation.isPending ? "Removing..." : "Remove"}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

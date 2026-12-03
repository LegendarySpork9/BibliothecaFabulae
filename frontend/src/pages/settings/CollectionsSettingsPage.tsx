import { ExternalLink, Plus, Trash2 } from "lucide-react";
import { useContext, useState } from "react";
import { Link } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { CardSkeleton } from "../../components/ui/LoadingSkeleton";
import {
  createCollection,
  deleteCollection,
  getCollections,
  type Collection,
} from "../../api/collections";
import { ToastContext } from "../../contexts/ToastContext";

export function CollectionsSettingsPage() {
  const { showToast } = useContext(ToastContext);
  const queryClient = useQueryClient();
  const [newName, setNewName] = useState("");
  const [newDesc, setNewDesc] = useState("");
  const [confirmDeleteId, setConfirmDeleteId] = useState<number | null>(null);

  const { data: collections = [], isLoading } = useQuery({
    queryKey: ["collections"],
    queryFn: () => getCollections(),
  });

  const userCollections = collections.filter(
    (c: Collection) => c.collection_type === "user"
  );
  const sourceCollections = collections.filter(
    (c: Collection) => c.collection_type === "source"
  );

  const createMutation = useMutation({
    mutationFn: () =>
      createCollection(newName.trim(), newDesc.trim() || undefined),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["collections"] });
      setNewName("");
      setNewDesc("");
      showToast("Collection created", "success");
    },
    onError: () => showToast("Failed to create collection", "error"),
  });

  const deleteMutation = useMutation({
    mutationFn: (id: number) => deleteCollection(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["collections"] });
      setConfirmDeleteId(null);
      showToast("Collection deleted", "success");
    },
    onError: () => showToast("Failed to delete collection", "error"),
  });

  if (isLoading) {
    return <CardSkeleton />;
  }

  return (
    <div className="space-y-6">
      <div className="rounded-xl bg-white dark:bg-gray-800 shadow-sm border border-gray-200 dark:border-gray-700 p-6">
        <h2 className="text-lg font-semibold text-gray-900 dark:text-gray-100 mb-4">
          User Collections
        </h2>
        <form
          onSubmit={(e) => {
            e.preventDefault();
            if (newName.trim()) createMutation.mutate();
          }}
          className="flex gap-2 mb-4"
        >
          <input
            type="text"
            value={newName}
            onChange={(e) => setNewName(e.target.value)}
            placeholder="Collection name..."
            className="flex-1 rounded-lg border border-gray-300 dark:border-gray-600 bg-white dark:bg-gray-700 px-3 py-2 text-sm text-gray-900 dark:text-gray-100 focus:outline-none focus:ring-2 focus:ring-indigo-500"
          />
          <input
            type="text"
            value={newDesc}
            onChange={(e) => setNewDesc(e.target.value)}
            placeholder="Description (optional)"
            className="flex-1 rounded-lg border border-gray-300 dark:border-gray-600 bg-white dark:bg-gray-700 px-3 py-2 text-sm text-gray-900 dark:text-gray-100 focus:outline-none focus:ring-2 focus:ring-indigo-500 hidden sm:block"
          />
          <button
            type="submit"
            disabled={!newName.trim() || createMutation.isPending}
            className="flex items-center gap-1 px-4 py-2 text-sm font-medium text-white bg-indigo-600 rounded-lg hover:bg-indigo-700 disabled:opacity-50 transition-colors"
          >
            <Plus className="h-4 w-4" />
            Create
          </button>
        </form>
        {userCollections.length === 0 ? (
          <p className="text-sm text-gray-400">No user collections yet.</p>
        ) : (
          <div className="space-y-1">
            {userCollections.map((col: Collection) => (
              <div
                key={col.id}
                className="flex items-center justify-between px-3 py-2 rounded-lg hover:bg-gray-50 dark:hover:bg-gray-700/50"
              >
                <Link
                  to={`/collections/${col.id}`}
                  className="text-sm text-gray-900 dark:text-gray-100 hover:text-indigo-600 dark:hover:text-indigo-400"
                >
                  {col.name}
                  <span className="text-xs text-gray-400 ml-2">
                    {col.fic_count} fic{col.fic_count !== 1 ? "s" : ""}
                  </span>
                </Link>
                <button
                  onClick={() => setConfirmDeleteId(col.id)}
                  className="p-1 rounded text-gray-400 hover:text-red-500 transition-colors"
                  title="Delete collection"
                >
                  <Trash2 className="h-4 w-4" />
                </button>
              </div>
            ))}
          </div>
        )}
      </div>

      <div className="rounded-xl bg-white dark:bg-gray-800 shadow-sm border border-gray-200 dark:border-gray-700 p-6">
        <h2 className="text-lg font-semibold text-gray-900 dark:text-gray-100 mb-4">
          Source Collections ({sourceCollections.length})
        </h2>
        <p className="text-sm text-gray-500 dark:text-gray-400 mb-3">
          Auto-imported from source sites (AO3 series, etc.).
        </p>
        {sourceCollections.length === 0 ? (
          <p className="text-sm text-gray-400">No source collections yet.</p>
        ) : (
          <div className="space-y-1">
            {sourceCollections.map((col: Collection) => (
              <div
                key={col.id}
                className="flex items-center justify-between px-3 py-2 rounded-lg hover:bg-gray-50 dark:hover:bg-gray-700/50"
              >
                <div className="flex items-center gap-2">
                  <Link
                    to={`/collections/${col.id}`}
                    className="text-sm text-gray-900 dark:text-gray-100 hover:text-indigo-600 dark:hover:text-indigo-400"
                  >
                    {col.name}
                  </Link>
                  <span className="text-xs px-1.5 py-0.5 rounded-full bg-gray-100 dark:bg-gray-700 text-gray-500 dark:text-gray-400">
                    {col.source_site?.toUpperCase()}
                  </span>
                  <span className="text-xs text-gray-400">
                    {col.fic_count} fic{col.fic_count !== 1 ? "s" : ""}
                  </span>
                  {col.source_url && (
                    <a
                      href={col.source_url}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="text-gray-400 hover:text-indigo-500"
                    >
                      <ExternalLink className="h-3 w-3" />
                    </a>
                  )}
                </div>
                <button
                  onClick={() => setConfirmDeleteId(col.id)}
                  className="p-1 rounded text-gray-400 hover:text-red-500 transition-colors"
                  title="Delete collection"
                >
                  <Trash2 className="h-4 w-4" />
                </button>
              </div>
            ))}
          </div>
        )}
      </div>

      {confirmDeleteId !== null && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50">
          <div className="bg-white dark:bg-gray-800 rounded-lg shadow-xl w-full max-w-sm mx-4 p-6">
            <h3 className="text-lg font-semibold text-gray-900 dark:text-gray-100 mb-2">
              Delete Collection
            </h3>
            <p className="text-sm text-gray-600 dark:text-gray-400 mb-6">
              Delete this collection? The fics inside will not be deleted.
            </p>
            <div className="flex justify-end gap-3">
              <button
                onClick={() => setConfirmDeleteId(null)}
                className="px-4 py-2 text-sm font-medium text-gray-700 dark:text-gray-300 bg-gray-100 dark:bg-gray-700 rounded-md hover:bg-gray-200 dark:hover:bg-gray-600 transition-colors"
              >
                Cancel
              </button>
              <button
                onClick={() => deleteMutation.mutate(confirmDeleteId)}
                disabled={deleteMutation.isPending}
                className="px-4 py-2 text-sm font-medium text-white bg-red-600 rounded-md hover:bg-red-700 disabled:opacity-50 transition-colors"
              >
                Delete
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

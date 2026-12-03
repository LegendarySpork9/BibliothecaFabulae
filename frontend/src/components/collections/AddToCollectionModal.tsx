import { Plus, X } from "lucide-react";
import { useContext, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import {
  addFicToCollection,
  getCollections,
  removeFicFromCollection,
  type Collection,
} from "../../api/collections";
import { ToastContext } from "../../contexts/ToastContext";
import { CreateCollectionModal } from "./CreateCollectionModal";

interface AddToCollectionModalProps {
  ficId: number;
  ficCollectionIds: number[];
  onClose: () => void;
}

export function AddToCollectionModal({
  ficId,
  ficCollectionIds,
  onClose,
}: AddToCollectionModalProps) {
  const { showToast } = useContext(ToastContext);
  const queryClient = useQueryClient();
  const [showCreate, setShowCreate] = useState(false);

  const { data: allCollections = [] } = useQuery({
    queryKey: ["collections"],
    queryFn: () => getCollections(),
  });

  const ficColSet = new Set(ficCollectionIds);

  const addMutation = useMutation({
    mutationFn: (collectionId: number) => addFicToCollection(collectionId, ficId),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["fic"] });
      queryClient.invalidateQueries({ queryKey: ["collections"] });
      queryClient.invalidateQueries({ queryKey: ["collection-fics"] });
    },
    onError: () => showToast("Failed to add to collection", "error"),
  });

  const removeMutation = useMutation({
    mutationFn: (collectionId: number) =>
      removeFicFromCollection(collectionId, ficId),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["fic"] });
      queryClient.invalidateQueries({ queryKey: ["collections"] });
      queryClient.invalidateQueries({ queryKey: ["collection-fics"] });
    },
    onError: () => showToast("Failed to remove from collection", "error"),
  });

  const userCollections = allCollections.filter(
    (c: Collection) => c.collection_type === "user"
  );
  const sourceCollections = allCollections.filter(
    (c: Collection) => c.collection_type === "source"
  );

  const toggleCollection = (collectionId: number) => {
    if (ficColSet.has(collectionId)) {
      removeMutation.mutate(collectionId);
    } else {
      addMutation.mutate(collectionId);
    }
  };

  if (showCreate) {
    return (
      <CreateCollectionModal
        onClose={() => setShowCreate(false)}
        onCreated={(id) => {
          setShowCreate(false);
          addMutation.mutate(id);
        }}
      />
    );
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50">
      <div className="bg-white dark:bg-gray-800 rounded-lg shadow-xl w-full max-w-md mx-4">
        <div className="flex items-center justify-between px-6 py-4 border-b border-gray-200 dark:border-gray-700">
          <h3 className="text-lg font-semibold text-gray-900 dark:text-gray-100">
            Add to Collection
          </h3>
          <button
            onClick={onClose}
            className="p-1 rounded text-gray-400 hover:text-gray-600 dark:hover:text-gray-300"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <div className="px-6 py-4 space-y-4 max-h-[60vh] overflow-y-auto">
          <button
            onClick={() => setShowCreate(true)}
            className="w-full flex items-center gap-2 px-3 py-2 text-sm font-medium text-indigo-600 dark:text-indigo-400 border border-dashed border-indigo-300 dark:border-indigo-600 rounded-lg hover:bg-indigo-50 dark:hover:bg-indigo-900/20 transition-colors"
          >
            <Plus className="h-4 w-4" />
            Create New Collection
          </button>

          {sourceCollections.length > 0 && (
            <div>
              <p className="text-xs font-semibold uppercase tracking-wider text-gray-400 dark:text-gray-500 mb-2">
                Source Collections
              </p>
              <div className="space-y-1">
                {sourceCollections.map((col: Collection) => (
                  <div
                    key={col.id}
                    className="flex items-center gap-3 px-3 py-2 rounded-lg opacity-60"
                  >
                    <input
                      type="checkbox"
                      checked={ficColSet.has(col.id)}
                      disabled
                      className="h-4 w-4 rounded border-gray-300 text-gray-400"
                    />
                    <span className="text-sm text-gray-900 dark:text-gray-100">
                      {col.name}
                    </span>
                    <span className="text-xs text-gray-400 ml-auto">
                      {col.source_site?.toUpperCase()}
                    </span>
                  </div>
                ))}
              </div>
            </div>
          )}

          {userCollections.length > 0 && (
            <div>
              <p className="text-xs font-semibold uppercase tracking-wider text-gray-400 dark:text-gray-500 mb-2">
                Your Collections
              </p>
              <div className="space-y-1">
                {userCollections.map((col: Collection) => (
                  <label
                    key={col.id}
                    className="flex items-center gap-3 px-3 py-2 rounded-lg hover:bg-gray-50 dark:hover:bg-gray-700 cursor-pointer transition-colors"
                  >
                    <input
                      type="checkbox"
                      checked={ficColSet.has(col.id)}
                      onChange={() => toggleCollection(col.id)}
                      className="h-4 w-4 rounded border-gray-300 text-indigo-600 focus:ring-indigo-500"
                    />
                    <span className="text-sm text-gray-900 dark:text-gray-100">
                      {col.name}
                    </span>
                    <span className="text-xs text-gray-400 ml-auto">
                      {col.fic_count} fic{col.fic_count !== 1 ? "s" : ""}
                    </span>
                  </label>
                ))}
              </div>
            </div>
          )}

          {allCollections.length === 0 && (
            <p className="text-sm text-gray-500 dark:text-gray-400 text-center py-4">
              No collections yet. Create one to get started.
            </p>
          )}
        </div>

        <div className="px-6 py-4 border-t border-gray-200 dark:border-gray-700 flex justify-end">
          <button
            onClick={onClose}
            className="px-4 py-2 text-sm font-medium text-gray-700 dark:text-gray-300 bg-gray-100 dark:bg-gray-700 rounded-lg hover:bg-gray-200 dark:hover:bg-gray-600 transition-colors"
          >
            Done
          </button>
        </div>
      </div>
    </div>
  );
}

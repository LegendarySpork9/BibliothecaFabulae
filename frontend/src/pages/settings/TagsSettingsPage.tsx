import { Plus, Trash2 } from "lucide-react";
import { useContext, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { CardSkeleton } from "../../components/ui/LoadingSkeleton";
import { createTag, deleteTag, getTags, type Tag } from "../../api/tags";
import { ToastContext } from "../../contexts/ToastContext";

export function TagsSettingsPage() {
  const { showToast } = useContext(ToastContext);
  const queryClient = useQueryClient();
  const [newName, setNewName] = useState("");

  const { data: allTags = [], isLoading } = useQuery({
    queryKey: ["tags"],
    queryFn: () => getTags(),
  });

  const userTags = allTags.filter((t: Tag) => t.tag_type === "user_defined");
  const sourceTags = allTags.filter((t: Tag) => t.tag_type === "source");

  const createMutation = useMutation({
    mutationFn: (name: string) => createTag(name),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["tags"] });
      setNewName("");
      showToast("Tag created", "success");
    },
    onError: () => showToast("Failed to create tag", "error"),
  });

  const deleteMutation = useMutation({
    mutationFn: (id: number) => deleteTag(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["tags"] });
      showToast("Tag deleted", "success");
    },
    onError: () => showToast("Failed to delete tag", "error"),
  });

  if (isLoading) {
    return <CardSkeleton />;
  }

  return (
    <div className="space-y-6">
      <div className="rounded-xl bg-white dark:bg-gray-800 shadow-sm border border-gray-200 dark:border-gray-700 p-6">
        <h2 className="text-lg font-semibold text-gray-900 dark:text-gray-100 mb-4">
          User Tags
        </h2>
        <form
          onSubmit={(e) => {
            e.preventDefault();
            if (newName.trim()) createMutation.mutate(newName.trim());
          }}
          className="flex gap-2 mb-4"
        >
          <input
            type="text"
            value={newName}
            onChange={(e) => setNewName(e.target.value)}
            placeholder="New tag name..."
            className="flex-1 rounded-lg border border-gray-300 dark:border-gray-600 bg-white dark:bg-gray-700 px-3 py-2 text-sm text-gray-900 dark:text-gray-100 focus:outline-none focus:ring-2 focus:ring-indigo-500"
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
        {userTags.length === 0 ? (
          <p className="text-sm text-gray-400">No user tags created yet.</p>
        ) : (
          <div className="space-y-1">
            {userTags.map((tag: Tag) => (
              <div
                key={tag.id}
                className="flex items-center justify-between px-3 py-2 rounded-lg hover:bg-gray-50 dark:hover:bg-gray-700/50"
              >
                <span className="text-sm text-gray-900 dark:text-gray-100">
                  {tag.name}
                </span>
                <button
                  onClick={() => deleteMutation.mutate(tag.id)}
                  disabled={deleteMutation.isPending}
                  className="p-1 rounded text-gray-400 hover:text-red-500 transition-colors"
                  title="Delete tag"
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
          Source Tags ({sourceTags.length})
        </h2>
        <p className="text-sm text-gray-500 dark:text-gray-400 mb-3">
          These are imported from source sites and cannot be deleted.
        </p>
        {sourceTags.length === 0 ? (
          <p className="text-sm text-gray-400">No source tags yet.</p>
        ) : (
          <div className="flex flex-wrap gap-1.5">
            {sourceTags.map((tag: Tag) => (
              <span
                key={tag.id}
                className="inline-block px-2 py-0.5 text-xs rounded-full bg-green-100 dark:bg-green-900/40 text-green-700 dark:text-green-300"
              >
                {tag.name}
              </span>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}

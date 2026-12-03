import { Plus, X } from "lucide-react";
import { useContext, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import {
  addTagToFic,
  createTag,
  getTags,
  removeTagFromFic,
  type Tag,
} from "../../api/tags";
import { ToastContext } from "../../contexts/ToastContext";

interface TagManageModalProps {
  ficId: number;
  ficTags: { id: number; name: string; tag_type: string }[];
  onClose: () => void;
}

export function TagManageModal({ ficId, ficTags, onClose }: TagManageModalProps) {
  const { showToast } = useContext(ToastContext);
  const queryClient = useQueryClient();
  const [newTagName, setNewTagName] = useState("");
  const [search, setSearch] = useState("");

  const { data: allTags = [] } = useQuery({
    queryKey: ["tags", "user_defined"],
    queryFn: () => getTags("user_defined"),
  });

  const invalidate = () => {
    queryClient.invalidateQueries({ queryKey: ["fic"] });
    queryClient.invalidateQueries({ queryKey: ["fics"] });
    queryClient.invalidateQueries({ queryKey: ["tags"] });
  };

  const addMutation = useMutation({
    mutationFn: (tagId: number) => addTagToFic(ficId, tagId),
    onSuccess: invalidate,
    onError: () => showToast("Failed to add tag", "error"),
  });

  const removeMutation = useMutation({
    mutationFn: (tagId: number) => removeTagFromFic(ficId, tagId),
    onSuccess: invalidate,
    onError: () => showToast("Failed to remove tag", "error"),
  });

  const createMutation = useMutation({
    mutationFn: async (name: string) => {
      const tag = await createTag(name);
      await addTagToFic(ficId, tag.id);

      return tag;
    },
    onSuccess: () => {
      setNewTagName("");
      invalidate();
      showToast("Tag created and applied", "success");
    },
    onError: () => showToast("Failed to create tag", "error"),
  });

  const ficTagIds = new Set(ficTags.map((t) => t.id));
  const userTags = ficTags.filter((t) => t.tag_type === "user_defined");
  const sourceTags = ficTags.filter((t) => t.tag_type === "source");

  const availableTags = allTags.filter(
    (t: Tag) =>
      !ficTagIds.has(t.id) &&
      t.name.toLowerCase().includes(search.toLowerCase())
  );

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50">
      <div className="bg-white dark:bg-gray-800 rounded-lg shadow-xl w-full max-w-md mx-4">
        <div className="flex items-center justify-between px-6 py-4 border-b border-gray-200 dark:border-gray-700">
          <h3 className="text-lg font-semibold text-gray-900 dark:text-gray-100">
            Manage Tags
          </h3>
          <button
            onClick={onClose}
            className="p-1 rounded text-gray-400 hover:text-gray-600 dark:hover:text-gray-300"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <div className="px-6 py-4 space-y-4 max-h-[60vh] overflow-y-auto">
          {sourceTags.length > 0 && (
            <div>
              <p className="text-xs font-semibold uppercase tracking-wider text-gray-400 dark:text-gray-500 mb-2">
                Source Tags
              </p>
              <div className="flex flex-wrap gap-1.5">
                {sourceTags.map((tag) => (
                  <span
                    key={tag.id}
                    className="inline-block px-2 py-0.5 text-xs rounded-full bg-green-100 dark:bg-green-900/40 text-green-700 dark:text-green-300"
                  >
                    {tag.name}
                  </span>
                ))}
              </div>
            </div>
          )}

          <div>
            <p className="text-xs font-semibold uppercase tracking-wider text-gray-400 dark:text-gray-500 mb-2">
              User Tags
            </p>
            {userTags.length === 0 ? (
              <p className="text-sm text-gray-500 dark:text-gray-400">
                No user tags applied yet.
              </p>
            ) : (
              <div className="flex flex-wrap gap-1.5">
                {userTags.map((tag) => (
                  <span
                    key={tag.id}
                    className="inline-flex items-center gap-1 px-2 py-0.5 text-xs rounded-full bg-indigo-100 dark:bg-indigo-900/40 text-indigo-700 dark:text-indigo-300"
                  >
                    {tag.name}
                    <button
                      onClick={() => removeMutation.mutate(tag.id)}
                      disabled={removeMutation.isPending}
                      className="hover:text-red-500"
                    >
                      <X className="h-3 w-3" />
                    </button>
                  </span>
                ))}
              </div>
            )}
          </div>

          <div className="border-t border-gray-200 dark:border-gray-700 pt-4">
            <p className="text-xs font-semibold uppercase tracking-wider text-gray-400 dark:text-gray-500 mb-2">
              Add Existing Tag
            </p>
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search tags..."
              className="w-full rounded-lg border border-gray-300 dark:border-gray-600 bg-white dark:bg-gray-700 px-3 py-2 text-sm text-gray-900 dark:text-gray-100 focus:outline-none focus:ring-2 focus:ring-indigo-500"
            />
            {availableTags.length > 0 && (
              <div className="mt-2 max-h-32 overflow-y-auto space-y-1">
                {availableTags.map((tag: Tag) => (
                  <button
                    key={tag.id}
                    onClick={() => addMutation.mutate(tag.id)}
                    disabled={addMutation.isPending}
                    className="w-full text-left px-3 py-1.5 text-sm rounded hover:bg-gray-100 dark:hover:bg-gray-700 text-gray-700 dark:text-gray-300 transition-colors"
                  >
                    {tag.name}
                  </button>
                ))}
              </div>
            )}
          </div>

          <div className="border-t border-gray-200 dark:border-gray-700 pt-4">
            <p className="text-xs font-semibold uppercase tracking-wider text-gray-400 dark:text-gray-500 mb-2">
              Create New Tag
            </p>
            <form
              onSubmit={(e) => {
                e.preventDefault();

                if (newTagName.trim()) {
                  createMutation.mutate(newTagName.trim());
                }
              }}
              className="flex gap-2"
            >
              <input
                type="text"
                value={newTagName}
                onChange={(e) => setNewTagName(e.target.value)}
                placeholder="New tag name..."
                className="flex-1 rounded-lg border border-gray-300 dark:border-gray-600 bg-white dark:bg-gray-700 px-3 py-2 text-sm text-gray-900 dark:text-gray-100 focus:outline-none focus:ring-2 focus:ring-indigo-500"
              />
              <button
                type="submit"
                disabled={!newTagName.trim() || createMutation.isPending}
                className="flex items-center gap-1 px-3 py-2 text-sm font-medium text-white bg-indigo-600 rounded-lg hover:bg-indigo-700 disabled:opacity-50 transition-colors"
              >
                <Plus className="h-4 w-4" />
                Add
              </button>
            </form>
          </div>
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

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowRight, Plus, Trash2 } from "lucide-react";
import { useState } from "react";

import {
  createOverride,
  deleteOverride,
  listOverrides,
} from "../../api/pronunciation";
import { CardSkeleton } from "../../components/ui/LoadingSkeleton";
import { useToast } from "../../hooks/useToast";

export function PronunciationPage() {
  const { showToast } = useToast();
  const queryClient = useQueryClient();
  const [word, setWord] = useState("");
  const [replacement, setReplacement] = useState("");
  const [caseSensitive, setCaseSensitive] = useState(false);
  const [deletingId, setDeletingId] = useState<number | null>(null);

  const overridesQuery = useQuery({
    queryKey: ["pronunciation-overrides"],
    queryFn: listOverrides,
  });

  const createMutation = useMutation({
    mutationFn: createOverride,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["pronunciation-overrides"] });
      showToast("Pronunciation override added", "success");
      setWord("");
      setReplacement("");
      setCaseSensitive(false);
    },
    onError: (e: Error) =>
      showToast(e.message || "Failed to add override", "error"),
  });

  const deleteMutation = useMutation({
    mutationFn: deleteOverride,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["pronunciation-overrides"] });
      showToast("Override deleted", "success");
      setDeletingId(null);
    },
    onError: () => showToast("Failed to delete override", "error"),
  });

  const overrides = overridesQuery.data ?? [];

  if (overridesQuery.isLoading) return <CardSkeleton />;

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-lg font-semibold text-gray-100">
          Pronunciation Overrides
        </h2>
        <p className="text-sm text-gray-400 mt-1">
          Fix mispronunciations in XTTS character voices. These replacements are
          applied to text before XTTS synthesis only — edge-tts voices are not
          affected.
        </p>
      </div>

      <div className="bg-gray-800 rounded-lg border border-gray-700 p-6 space-y-4">
        <h3 className="text-sm font-medium text-gray-300">Add Override</h3>
        <div className="flex items-end gap-3">
          <div className="flex-1">
            <label className="block text-xs font-medium text-gray-400 mb-1">
              Word
            </label>
            <input
              type="text"
              value={word}
              onChange={(e) => setWord(e.target.value)}
              placeholder="e.g. Kara"
              className="w-full px-3 py-2 bg-gray-700 border border-gray-600 rounded-lg text-gray-100 placeholder-gray-500 focus:ring-2 focus:ring-indigo-500 focus:border-transparent text-sm"
            />
          </div>
          <ArrowRight className="h-5 w-5 text-gray-500 mb-2 flex-shrink-0" />
          <div className="flex-1">
            <label className="block text-xs font-medium text-gray-400 mb-1">
              Pronounce as
            </label>
            <input
              type="text"
              value={replacement}
              onChange={(e) => setReplacement(e.target.value)}
              placeholder="e.g. Karah"
              className="w-full px-3 py-2 bg-gray-700 border border-gray-600 rounded-lg text-gray-100 placeholder-gray-500 focus:ring-2 focus:ring-indigo-500 focus:border-transparent text-sm"
            />
          </div>
          <button
            onClick={() => {
              if (word.trim() && replacement.trim())
                createMutation.mutate({
                  word: word.trim(),
                  replacement: replacement.trim(),
                  case_sensitive: caseSensitive,
                });
            }}
            disabled={
              !word.trim() ||
              !replacement.trim() ||
              createMutation.isPending
            }
            className="flex items-center gap-1 px-4 py-2 bg-indigo-600 text-white text-sm font-medium rounded-lg hover:bg-indigo-500 disabled:opacity-50 transition-colors flex-shrink-0"
          >
            <Plus className="h-4 w-4" />
            Add
          </button>
        </div>
        <label className="flex items-center gap-2 text-xs text-gray-400">
          <input
            type="checkbox"
            checked={caseSensitive}
            onChange={(e) => setCaseSensitive(e.target.checked)}
            className="rounded border-gray-600 bg-gray-700 text-indigo-500 focus:ring-indigo-500"
          />
          Case sensitive
        </label>
      </div>

      <div className="bg-gray-800 rounded-lg border border-gray-700 p-6 space-y-3">
        <h3 className="text-sm font-medium text-gray-300">
          Active Overrides ({overrides.length})
        </h3>

        {overrides.length === 0 ? (
          <p className="text-sm text-gray-500">
            No pronunciation overrides yet. Add one above when XTTS
            mispronounces a word.
          </p>
        ) : (
          <div className="space-y-2">
            {overrides.map((o) => (
              <div
                key={o.id}
                className="flex items-center justify-between py-2.5 px-4 bg-gray-750 rounded-lg"
              >
                <div className="flex items-center gap-3 text-sm">
                  <span className="text-gray-200 font-medium">{o.word}</span>
                  <ArrowRight className="h-3.5 w-3.5 text-gray-500" />
                  <span className="text-indigo-400">{o.replacement}</span>
                  {o.case_sensitive && (
                    <span className="text-[10px] px-1.5 py-0.5 bg-gray-700 text-gray-400 rounded">
                      case sensitive
                    </span>
                  )}
                </div>

                <button
                  onClick={() => setDeletingId(o.id)}
                  className="p-1.5 rounded text-gray-500 hover:text-red-400 hover:bg-gray-700 transition-colors"
                >
                  <Trash2 className="h-4 w-4" />
                </button>
              </div>
            ))}
          </div>
        )}
      </div>

      {deletingId !== null &&
        (() => {
          const o = overrides.find((x) => x.id === deletingId);
          return (
            <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50">
              <div className="bg-white dark:bg-gray-800 rounded-lg shadow-xl w-full max-w-sm mx-4 p-6">
                <h3 className="text-lg font-semibold text-gray-900 dark:text-gray-100 mb-2">
                  Delete Override
                </h3>
                <p className="text-sm text-gray-600 dark:text-gray-400 mb-6">
                  Remove the pronunciation override &ldquo;{o?.word}&rdquo;
                  &rarr; &ldquo;{o?.replacement}&rdquo;? This cannot be undone.
                </p>
                <div className="flex justify-end gap-3">
                  <button
                    onClick={() => setDeletingId(null)}
                    className="px-4 py-2 text-sm font-medium text-gray-700 dark:text-gray-300 bg-gray-100 dark:bg-gray-700 rounded-md hover:bg-gray-200 dark:hover:bg-gray-600 transition-colors"
                  >
                    Cancel
                  </button>
                  <button
                    onClick={() => deleteMutation.mutate(deletingId)}
                    disabled={deleteMutation.isPending}
                    className="px-4 py-2 text-sm font-medium text-white bg-red-600 rounded-md hover:bg-red-700 disabled:opacity-50 transition-colors"
                  >
                    Delete
                  </button>
                </div>
              </div>
            </div>
          );
        })()}
    </div>
  );
}

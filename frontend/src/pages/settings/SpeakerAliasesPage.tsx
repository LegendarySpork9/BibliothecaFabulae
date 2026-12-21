import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Search, Trash2, Users } from "lucide-react";
import { useState } from "react";

import { deleteSpeakerAlias, getSpeakerAliases } from "../../api/dialogue";
import { CardSkeleton } from "../../components/ui/LoadingSkeleton";
import { useToast } from "../../hooks/useToast";

export function SpeakerAliasesPage() {
  const { showToast } = useToast();
  const queryClient = useQueryClient();
  const [filter, setFilter] = useState("");
  const [deletingId, setDeletingId] = useState<number | null>(null);

  const aliasesQuery = useQuery({
    queryKey: ["speaker-aliases"],
    queryFn: getSpeakerAliases,
  });

  const deleteMutation = useMutation({
    mutationFn: deleteSpeakerAlias,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["speaker-aliases"] });
      showToast("Alias deleted", "success");
      setDeletingId(null);
    },
    onError: () => showToast("Failed to delete alias", "error"),
  });

  const aliases = aliasesQuery.data ?? [];

  const filtered = filter
    ? aliases.filter(
        (a) =>
          a.speaker_name.toLowerCase().includes(filter.toLowerCase()) ||
          a.character_name.toLowerCase().includes(filter.toLowerCase()),
      )
    : aliases;

  if (aliasesQuery.isLoading) return <CardSkeleton />;

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-lg font-semibold text-gray-100">
          Speaker Aliases
        </h2>
        <p className="text-sm text-gray-400 mt-1">
          Manage mappings between speaker names detected by BookNLP and your
          characters. Create aliases in the reader's attribution panel.
        </p>
      </div>

      <div className="relative">
        <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-gray-500" />
        <input
          type="text"
          value={filter}
          onChange={(e) => setFilter(e.target.value)}
          placeholder="Filter by alias or character name..."
          className="w-full pl-10 pr-4 py-2 bg-gray-800 border border-gray-700 rounded-lg text-gray-100 placeholder-gray-500 focus:ring-2 focus:ring-indigo-500 focus:border-transparent"
        />
      </div>

      <div className="bg-gray-800 rounded-lg border border-gray-700 overflow-hidden">
        <table className="w-full">
          <thead>
            <tr className="border-b border-gray-700">
              <th className="text-left text-xs font-medium text-gray-400 uppercase tracking-wider px-4 py-3">
                Speaker Name
              </th>
              <th className="text-center text-xs font-medium text-gray-400 px-2 py-3">
                →
              </th>
              <th className="text-left text-xs font-medium text-gray-400 uppercase tracking-wider px-4 py-3">
                Character
              </th>
              <th className="w-12" />
            </tr>
          </thead>
          <tbody className="divide-y divide-gray-700/50">
            {filtered.length === 0 ? (
              <tr>
                <td
                  colSpan={4}
                  className="px-4 py-8 text-center text-sm text-gray-500"
                >
                  {filter
                    ? "No aliases match your filter."
                    : "No speaker aliases yet. Create them in the reader's attribution panel."}
                </td>
              </tr>
            ) : (
              filtered.map((alias) => (
                <tr
                  key={alias.id}
                  className="hover:bg-gray-750 transition-colors"
                >
                  <td className="px-4 py-3">
                    <span className="text-sm text-gray-200">
                      {alias.speaker_name}
                    </span>
                  </td>
                  <td className="text-center text-xs text-gray-600 px-2">→</td>
                  <td className="px-4 py-3">
                    <span className="text-sm text-green-400 flex items-center gap-1.5">
                      <Users className="h-3.5 w-3.5" />
                      {alias.character_name}
                    </span>
                  </td>
                  <td className="px-3 py-3">
                    <button
                      onClick={() => setDeletingId(alias.id)}
                      className="p-1 rounded text-gray-500 hover:text-red-400 hover:bg-gray-700 transition-colors"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </button>
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>

      {deletingId !== null && (() => {
        const alias = aliases.find((a) => a.id === deletingId);
        return (
          <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50">
            <div className="bg-white dark:bg-gray-800 rounded-lg shadow-xl w-full max-w-sm mx-4 p-6">
              <h3 className="text-lg font-semibold text-gray-900 dark:text-gray-100 mb-2">
                Delete Alias
              </h3>
              <p className="text-sm text-gray-600 dark:text-gray-400 mb-6">
                Delete the alias &ldquo;{alias?.speaker_name}&rdquo; →{" "}
                {alias?.character_name}? This cannot be undone.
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
                  className="px-4 py-2 text-sm font-medium text-white bg-red-600 rounded-md hover:bg-red-700 transition-colors"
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

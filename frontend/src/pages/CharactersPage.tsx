import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Mic, Search, Users } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router-dom";

import {
  assignVoiceToCharacter,
  getAllCharacterVoices,
  listVoiceProfiles,
  removeCharacterVoice,
} from "../api/voiceProfiles";
import { updateCharacterGender } from "../api/dialogue";
import { CardSkeleton } from "../components/ui/LoadingSkeleton";
import { useToast } from "../hooks/useToast";

export function CharactersPage() {
  const { showToast } = useToast();
  const queryClient = useQueryClient();
  const [searchQuery, setSearchQuery] = useState("");

  const charactersQuery = useQuery({
    queryKey: ["all-character-voices"],
    queryFn: getAllCharacterVoices,
  });

  const profilesQuery = useQuery({
    queryKey: ["voice-profiles"],
    queryFn: listVoiceProfiles,
  });

  const genderMutation = useMutation({
    mutationFn: ({ charId, gender }: { charId: number; gender: string | null }) =>
      updateCharacterGender(charId, gender),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["all-character-voices"] });
    },
    onError: () => showToast("Failed to update gender", "error"),
  });

  const voiceMutation = useMutation({
    mutationFn: ({
      charId,
      profileId,
    }: {
      charId: number;
      profileId: number | null;
    }) =>
      profileId
        ? assignVoiceToCharacter(charId, profileId)
        : removeCharacterVoice(charId),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["all-character-voices"] });
      showToast("Voice assignment updated", "success");
    },
    onError: () => showToast("Failed to update voice", "error"),
  });

  const characters = charactersQuery.data ?? [];
  const profiles = profilesQuery.data ?? [];

  const filtered = searchQuery
    ? characters.filter((c) =>
        c.character_name.toLowerCase().includes(searchQuery.toLowerCase()),
      )
    : characters;

  if (charactersQuery.isLoading) return <CardSkeleton />;

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-gray-100 flex items-center gap-2">
            <Users className="h-6 w-6" />
            Characters
          </h1>
          <p className="text-sm text-gray-400 mt-1">
            Manage gender and voice profiles for all characters across your
            library.
          </p>
        </div>
      </div>

      <div className="relative">
        <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-gray-500" />
        <input
          type="text"
          value={searchQuery}
          onChange={(e) => setSearchQuery(e.target.value)}
          placeholder="Search characters..."
          className="w-full pl-10 pr-4 py-2 bg-gray-800 border border-gray-700 rounded-lg text-gray-100 placeholder-gray-500 focus:ring-2 focus:ring-indigo-500 focus:border-transparent"
        />
      </div>

      {profiles.length === 0 && (
        <div className="bg-gray-800 rounded-lg border border-gray-700 p-4 flex items-center gap-3">
          <Mic className="h-5 w-5 text-gray-500 flex-shrink-0" />
          <div className="text-sm text-gray-400">
            No voice profiles yet.{" "}
            <Link
              to="/settings/voices"
              className="text-indigo-400 hover:text-indigo-300"
            >
              Upload reference clips
            </Link>{" "}
            to assign voices to characters.
          </div>
        </div>
      )}

      <div className="bg-gray-800 rounded-lg border border-gray-700 overflow-hidden">
        <table className="w-full">
          <thead>
            <tr className="border-b border-gray-700">
              <th className="text-left text-xs font-medium text-gray-400 uppercase tracking-wider px-4 py-3">
                Character
              </th>
              <th className="text-left text-xs font-medium text-gray-400 uppercase tracking-wider px-4 py-3">
                Gender
              </th>
              <th className="text-left text-xs font-medium text-gray-400 uppercase tracking-wider px-4 py-3">
                Voice Profile
              </th>
              <th className="text-right text-xs font-medium text-gray-400 uppercase tracking-wider px-4 py-3">
                Fics
              </th>
            </tr>
          </thead>
          <tbody className="divide-y divide-gray-700/50">
            {filtered.length === 0 ? (
              <tr>
                <td
                  colSpan={4}
                  className="px-4 py-8 text-center text-sm text-gray-500"
                >
                  {searchQuery
                    ? "No characters match your search."
                    : "No characters in your library yet."}
                </td>
              </tr>
            ) : (
              filtered.map((char) => (
                <tr
                  key={char.character_id}
                  className="hover:bg-gray-750 transition-colors"
                >
                  <td className="px-4 py-3">
                    <span className="text-sm font-medium text-gray-200">
                      {char.character_name}
                    </span>
                  </td>
                  <td className="px-4 py-3">
                    <select
                      value={char.gender ?? ""}
                      onChange={(e) =>
                        genderMutation.mutate({
                          charId: char.character_id,
                          gender: e.target.value || null,
                        })
                      }
                      className="px-2 py-1 bg-gray-700 border border-gray-600 rounded text-xs text-gray-200 focus:ring-2 focus:ring-indigo-500"
                    >
                      <option value="">Unknown</option>
                      <option value="Male">Male</option>
                      <option value="Female">Female</option>
                      <option value="Non-binary">Non-binary</option>
                    </select>
                  </td>
                  <td className="px-4 py-3">
                    <select
                      value={char.voice_profile_id ?? ""}
                      onChange={(e) =>
                        voiceMutation.mutate({
                          charId: char.character_id,
                          profileId: e.target.value
                            ? Number(e.target.value)
                            : null,
                        })
                      }
                      className="px-2 py-1 bg-gray-700 border border-gray-600 rounded text-xs text-gray-200 focus:ring-2 focus:ring-indigo-500"
                    >
                      <option value="">No profile</option>
                      {profiles.map((p) => (
                        <option key={p.id} value={p.id}>
                          {p.name}
                        </option>
                      ))}
                    </select>
                  </td>
                  <td className="px-4 py-3 text-right">
                    <span className="text-xs text-gray-500">
                      {char.fic_count ?? 0}
                    </span>
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}

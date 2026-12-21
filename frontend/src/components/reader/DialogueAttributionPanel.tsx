import { AlertTriangle, Loader2, Plus, RefreshCw, Save, X } from "lucide-react";
import { useCallback, useEffect, useState } from "react";

import {
  bulkUpdateAttributions,
  createSpeakerAlias,
  getChapterAttributions,
  getChapterNlpStatus,
  getUnresolvedSpeakers,
  processChapterDialogue,
  updateAttribution,
} from "../../api/dialogue";
import { getFicCharacterVoices } from "../../api/voiceProfiles";

import type { CharacterVoiceAssignment, DialogueAttribution } from "../../types";

interface DialogueAttributionPanelProps {
  chapterId: number;
  chapterTitle: string | null;
  paragraphs: string[];
  ficId: number;
  onClose: () => void;
  onAttributionsChanged: () => void;
}

const SEGMENT_OPTIONS = [
  { value: "narration", label: "Narration", color: "bg-blue-500/20 text-blue-300" },
  { value: "male_dialogue", label: "Male", color: "bg-indigo-500/20 text-indigo-300" },
  { value: "female_dialogue", label: "Female", color: "bg-pink-500/20 text-pink-300" },
  { value: "unknown_dialogue", label: "Unknown", color: "bg-gray-500/20 text-gray-300" },
] as const;

const GENERIC_SPEAKERS = new Set([
  "she", "he", "her", "him", "his", "they", "them",
  "her mother", "his mother", "her father", "his father",
  "the man", "the woman", "the boy", "the girl",
  "someone", "a voice",
]);

function getSegmentColor(type: string): string {
  return SEGMENT_OPTIONS.find((o) => o.value === type)?.color ?? "bg-gray-500/20 text-gray-300";
}

export function DialogueAttributionPanel({
  chapterId,
  chapterTitle,
  paragraphs,
  ficId,
  onClose,
  onAttributionsChanged,
}: DialogueAttributionPanelProps) {
  const [attributions, setAttributions] = useState<DialogueAttribution[]>([]);
  const [loading, setLoading] = useState(true);
  const [processing, setProcessing] = useState(false);
  const [saving, setSaving] = useState(false);
  const [nlpStatus, setNlpStatus] = useState<string>("pending");
  const [pendingChanges, setPendingChanges] = useState<
    Map<number, { segment_type: string; speaker_name?: string | null; character_id?: number | null }>
  >(new Map());

  const [unresolvedSpeakers, setUnresolvedSpeakers] = useState<string[]>([]);
  const [characters, setCharacters] = useState<CharacterVoiceAssignment[]>([]);
  const [aliasSelections, setAliasSelections] = useState<Record<string, number>>({});
  const [savingAliases, setSavingAliases] = useState(false);
  const [newAliasName, setNewAliasName] = useState("");
  const [newAliasCharId, setNewAliasCharId] = useState<number | null>(null);
  const [editingCharParagraph, setEditingCharParagraph] = useState<number | null>(null);

  const loadData = useCallback(async () => {
    setLoading(true);

    try {
      const [attrs, status] = await Promise.all([
        getChapterAttributions(chapterId),
        getChapterNlpStatus(chapterId),
      ]);
      setAttributions(attrs);
      setNlpStatus(status.status);

      const unresolved = await getUnresolvedSpeakers(chapterId);
      setUnresolvedSpeakers(
        unresolved.filter((n) => !GENERIC_SPEAKERS.has(n.toLowerCase().trim()))
      );
    } catch {
      
    } finally {
      setLoading(false);
    }
  }, [chapterId]);

  useEffect(() => {
    loadData();
    getFicCharacterVoices(ficId)
      .then(setCharacters)
      .catch(() => {});
  }, [loadData, ficId]);

  const handleReprocess = async () => {
    setProcessing(true);
    setAttributions([]);

    try {
      await processChapterDialogue(chapterId, true);
      await loadData();
      setPendingChanges(new Map());
      onAttributionsChanged();
    } finally {
      setProcessing(false);
    }
  };

  const handleChange = (paragraphIndex: number, segmentType: string) => {
    setPendingChanges((prev) => {
      const next = new Map(prev);
      const existing = next.get(paragraphIndex) ?? {};
      next.set(paragraphIndex, { ...existing, segment_type: segmentType });
      return next;
    });
  };

  const handleCharacterChange = async (paragraphIndex: number, characterId: number | null) => {
    setEditingCharParagraph(null);

    const char = characters.find((c) => c.character_id === characterId);
    const attr = attributions.find((a) => a.paragraph_index === paragraphIndex);
    if (!attr) return;

    let segmentType = attr.segment_type;
    if (characterId && char?.gender && attr.segment_type !== "narration") {
      const g = char.gender.toLowerCase();
      if (g === "male") segmentType = "male_dialogue";
      else if (g === "female") segmentType = "female_dialogue";
    }

    try {
      await updateAttribution(chapterId, paragraphIndex, {
        segment_type: segmentType,
        speaker_name: char?.character_name ?? attr.speaker_name,
        character_id: characterId,
      });
      setAttributions((prev) =>
        prev.map((a) =>
          a.paragraph_index === paragraphIndex
            ? { ...a, segment_type: segmentType as any, speaker_name: char?.character_name ?? a.speaker_name, character_id: characterId, is_manual_edit: true }
            : a,
        ),
      );
      onAttributionsChanged();
    } catch {
      
    }
  };

  const handleSave = async () => {
    if (pendingChanges.size === 0) return;
    setSaving(true);

    try {
      const updates = Array.from(pendingChanges.entries()).map(
        ([paragraph_index, data]) => ({
          paragraph_index,
          ...data,
        }),
      );
      await bulkUpdateAttributions(chapterId, updates);
      setPendingChanges(new Map());
      await loadData();
      onAttributionsChanged();
    } finally {
      setSaving(false);
    }
  };

  const handleSaveAliases = async () => {
    const entries = Object.entries(aliasSelections).filter(([, charId]) => charId > 0);
    if (entries.length === 0) return;
    setSavingAliases(true);

    try {
      for (const [speakerName, characterId] of entries) {
        await createSpeakerAlias(speakerName, characterId);
      }
      setAliasSelections({});
      await processChapterDialogue(chapterId, true);
      await loadData();
      onAttributionsChanged();
    } finally {
      setSavingAliases(false);
    }
  };

  const handleAddManualAlias = async () => {
    if (!newAliasName.trim() || !newAliasCharId) return;
    setSavingAliases(true);

    try {
      await createSpeakerAlias(newAliasName.trim(), newAliasCharId);
      setNewAliasName("");
      setNewAliasCharId(null);
    } finally {
      setSavingAliases(false);
    }
  };

  const getEffectiveType = (attr: DialogueAttribution): string => {
    const pending = pendingChanges.get(attr.paragraph_index);
    return pending ? pending.segment_type : attr.segment_type;
  };

  const narrationCount = attributions.filter(
    (a) => getEffectiveType(a) === "narration",
  ).length;
  const maleCount = attributions.filter(
    (a) => getEffectiveType(a) === "male_dialogue",
  ).length;
  const femaleCount = attributions.filter(
    (a) => getEffectiveType(a) === "female_dialogue",
  ).length;
  const unknownCount = attributions.filter(
    (a) => getEffectiveType(a) === "unknown_dialogue",
  ).length;

  return (
    <div className="fixed inset-y-0 right-0 z-50 w-full max-w-md bg-gray-800 border-l border-gray-700 shadow-xl flex flex-col">
      <div className="flex items-center justify-between px-4 py-3 border-b border-gray-700">
        <div>
          <h3 className="text-sm font-semibold text-gray-100">
            Dialogue Attribution
          </h3>
          {chapterTitle && (
            <p className="text-xs text-gray-400 mt-0.5 truncate">
              {chapterTitle}
            </p>
          )}
        </div>
        <div className="flex items-center gap-2">
          <span
            className={`text-xs px-2 py-0.5 rounded-full ${
              nlpStatus === "complete"
                ? "bg-green-500/10 text-green-400"
                : nlpStatus === "processing"
                  ? "bg-yellow-500/10 text-yellow-400"
                  : nlpStatus === "failed"
                    ? "bg-red-500/10 text-red-400"
                    : "bg-gray-500/10 text-gray-400"
            }`}
          >
            {nlpStatus}
          </span>
          <button
            onClick={onClose}
            className="p-1.5 rounded text-gray-400 hover:text-gray-200 hover:bg-gray-700"
          >
            <X className="h-4 w-4" />
          </button>
        </div>
      </div>

      <div className="px-4 py-2 border-b border-gray-700 flex items-center justify-between">
        <div className="flex items-center gap-3 text-xs text-gray-400">
          <span className="text-blue-300">{narrationCount} narr</span>
          <span className="text-indigo-300">{maleCount} male</span>
          <span className="text-pink-300">{femaleCount} female</span>
          {unknownCount > 0 && (
            <span className="text-gray-300">{unknownCount} unknown</span>
          )}
        </div>

        <div className="flex items-center gap-2">
          <button
            onClick={handleReprocess}
            disabled={processing}
            className="flex items-center gap-1 text-xs text-gray-400 hover:text-gray-200 disabled:opacity-50"
            title="Re-process (preserves manual edits)"
          >
            {processing ? (
              <Loader2 className="h-3 w-3 animate-spin" />
            ) : (
              <RefreshCw className="h-3 w-3" />
            )}
            Re-process
          </button>

          {pendingChanges.size > 0 && (
            <button
              onClick={handleSave}
              disabled={saving}
              className="flex items-center gap-1 text-xs bg-indigo-600 text-white px-2 py-1 rounded hover:bg-indigo-500 disabled:opacity-50"
            >
              {saving ? (
                <Loader2 className="h-3 w-3 animate-spin" />
              ) : (
                <Save className="h-3 w-3" />
              )}
              Save ({pendingChanges.size})
            </button>
          )}
        </div>
      </div>

      {unresolvedSpeakers.length > 0 && (
        <div className="px-4 py-3 border-b border-gray-700 bg-amber-900/10">
          <div className="flex items-center gap-2 mb-2">
            <AlertTriangle className="h-3.5 w-3.5 text-amber-400" />
            <span className="text-xs font-medium text-amber-300">
              Unresolved Speakers
            </span>
          </div>
          <div className="space-y-1.5">
            {unresolvedSpeakers.map((name) => (
              <div key={name} className="flex items-center gap-2">
                <span className="text-xs text-gray-300 min-w-0 truncate flex-shrink-0 max-w-[140px]">
                  {name}
                </span>
                <span className="text-xs text-gray-600">→</span>
                <select
                  value={aliasSelections[name] ?? ""}
                  onChange={(e) =>
                    setAliasSelections((prev) => ({
                      ...prev,
                      [name]: Number(e.target.value),
                    }))
                  }
                  className="flex-1 bg-gray-700 text-gray-200 text-xs rounded border border-gray-600 px-1.5 py-1"
                >
                  <option value="">Select character...</option>
                  {characters.map((c) => (
                    <option key={c.character_id} value={c.character_id}>
                      {c.character_name}
                    </option>
                  ))}
                </select>
              </div>
            ))}
          </div>
          {Object.values(aliasSelections).some((v) => v > 0) && (
            <button
              onClick={handleSaveAliases}
              disabled={savingAliases}
              className="mt-2 flex items-center gap-1 text-xs bg-amber-600 text-white px-3 py-1.5 rounded hover:bg-amber-500 disabled:opacity-50"
            >
              {savingAliases ? (
                <Loader2 className="h-3 w-3 animate-spin" />
              ) : (
                <Save className="h-3 w-3" />
              )}
              Save & Re-process
            </button>
          )}
        </div>
      )}

      <div className="px-4 py-3 border-b border-gray-700">
        <div className="flex items-center gap-2 mb-2">
          <Plus className="h-3.5 w-3.5 text-indigo-400" />
          <span className="text-xs font-medium text-indigo-300">
            Add Alias
          </span>
        </div>
        <div className="flex items-center gap-2">
          <input
            type="text"
            value={newAliasName}
            onChange={(e) => setNewAliasName(e.target.value)}
            placeholder="Speaker name..."
            className="flex-1 bg-gray-700 text-gray-200 text-xs rounded border border-gray-600 px-2 py-1.5 placeholder-gray-500"
          />
          <span className="text-xs text-gray-600">→</span>
          <select
            value={newAliasCharId ?? ""}
            onChange={(e) => setNewAliasCharId(e.target.value ? Number(e.target.value) : null)}
            className="flex-1 bg-gray-700 text-gray-200 text-xs rounded border border-gray-600 px-1.5 py-1.5"
          >
            <option value="">Character...</option>
            {characters.map((c) => (
              <option key={c.character_id} value={c.character_id}>
                {c.character_name}
              </option>
            ))}
          </select>
          <button
            onClick={handleAddManualAlias}
            disabled={!newAliasName.trim() || !newAliasCharId || savingAliases}
            className="px-2 py-1.5 text-xs bg-indigo-600 text-white rounded hover:bg-indigo-500 disabled:opacity-50"
          >
            {savingAliases ? <Loader2 className="h-3 w-3 animate-spin" /> : "Add"}
          </button>
        </div>
      </div>

      <div className="flex-1 overflow-y-auto">
        {loading ? (
          <div className="space-y-2 p-4">
            {Array.from({ length: 8 }, (_, i) => (
              <div key={i} className="space-y-1">
                <div className="flex items-center gap-2">
                  <div className="h-4 w-6 rounded bg-gray-700 animate-pulse" />
                  <div className="h-4 w-16 rounded-full bg-gray-700 animate-pulse" />
                  <div className="h-4 w-20 rounded bg-gray-700 animate-pulse" />
                </div>
                <div className="h-3 w-full rounded bg-gray-700/50 animate-pulse" />
              </div>
            ))}
          </div>
        ) : attributions.length === 0 ? (
          <div className="text-center py-8 text-gray-500 text-sm">
            No attributions yet. Click "Re-process" to analyse this chapter.
          </div>
        ) : (
          <div className="divide-y divide-gray-700/50">
            {attributions.map((attr) => {
              const effectiveType = getEffectiveType(attr);
              const hasChange = pendingChanges.has(attr.paragraph_index);
              const paraText =
                paragraphs[attr.paragraph_index] ?? `Paragraph ${attr.paragraph_index}`;
              const truncated =
                paraText.length > 80
                  ? paraText.slice(0, 80) + "..."
                  : paraText;

              return (
                <div
                  key={attr.paragraph_index}
                  className={`px-4 py-2 ${hasChange ? "bg-indigo-900/10" : ""}`}
                >
                  <div className="flex items-start justify-between gap-2">
                    <div className="min-w-0 flex-1">
                      <div className="flex items-center gap-2 mb-1 flex-wrap">
                        <span className="text-xs text-gray-500 font-mono">
                          #{attr.paragraph_index}
                        </span>
                        <span
                          className={`text-xs px-1.5 py-0.5 rounded-full ${getSegmentColor(effectiveType)}`}
                        >
                          {SEGMENT_OPTIONS.find((o) => o.value === effectiveType)
                            ?.label ?? effectiveType}
                        </span>
                        {attr.speaker_name && (
                          editingCharParagraph === attr.paragraph_index ? (
                            <select
                              autoFocus
                              value={attr.character_id ?? ""}
                              onChange={(e) =>
                                handleCharacterChange(
                                  attr.paragraph_index,
                                  e.target.value ? Number(e.target.value) : null,
                                )
                              }
                              onBlur={() => setEditingCharParagraph(null)}
                              className="bg-gray-700 text-gray-200 text-xs rounded border border-indigo-500 px-1 py-0.5"
                            >
                              <option value="">Unassigned</option>
                              {characters.map((c) => (
                                <option key={c.character_id} value={c.character_id}>
                                  {c.character_name}
                                </option>
                              ))}
                            </select>
                          ) : (
                            <button
                              onClick={() => setEditingCharParagraph(attr.paragraph_index)}
                              className={`text-xs hover:underline cursor-pointer ${attr.character_id ? "text-green-400" : "text-gray-400"}`}
                              title="Click to change character"
                            >
                              {attr.speaker_name}
                              {attr.character_id ? " ✓" : ""}
                            </button>
                          )
                        )}
                        {attr.is_manual_edit && (
                          <span className="text-xs text-amber-400/70">
                            edited
                          </span>
                        )}
                      </div>
                      <p className="text-xs text-gray-400 leading-relaxed">
                        {truncated}
                      </p>
                    </div>

                    <select
                      value={effectiveType}
                      onChange={(e) =>
                        handleChange(attr.paragraph_index, e.target.value)
                      }
                      className="bg-gray-700 text-gray-200 text-xs rounded border border-gray-600 px-1.5 py-1 flex-shrink-0"
                    >
                      {SEGMENT_OPTIONS.map((opt) => (
                        <option key={opt.value} value={opt.value}>
                          {opt.label}
                        </option>
                      ))}
                    </select>
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </div>
    </div>
  );
}

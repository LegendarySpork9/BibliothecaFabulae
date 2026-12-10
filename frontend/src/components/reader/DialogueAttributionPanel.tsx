import { Loader2, RefreshCw, Save, X } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import {
  bulkUpdateAttributions,
  getChapterAttributions,
  getChapterNlpStatus,
  processChapterDialogue,
} from "../../api/dialogue";
import type { DialogueAttribution } from "../../types";

interface DialogueAttributionPanelProps {
  chapterId: number;
  chapterTitle: string | null;
  paragraphs: string[];
  onClose: () => void;
  onAttributionsChanged: () => void;
}

const SEGMENT_OPTIONS = [
  { value: "narration", label: "Narration", color: "bg-blue-500/20 text-blue-300" },
  { value: "male_dialogue", label: "Male", color: "bg-indigo-500/20 text-indigo-300" },
  { value: "female_dialogue", label: "Female", color: "bg-pink-500/20 text-pink-300" },
  { value: "unknown_dialogue", label: "Unknown", color: "bg-gray-500/20 text-gray-300" },
] as const;

function getSegmentColor(type: string): string {
  return SEGMENT_OPTIONS.find((o) => o.value === type)?.color ?? "bg-gray-500/20 text-gray-300";
}

export function DialogueAttributionPanel({
  chapterId,
  chapterTitle,
  paragraphs,
  onClose,
  onAttributionsChanged,
}: DialogueAttributionPanelProps) {
  const [attributions, setAttributions] = useState<DialogueAttribution[]>([]);
  const [loading, setLoading] = useState(true);
  const [processing, setProcessing] = useState(false);
  const [saving, setSaving] = useState(false);
  const [nlpStatus, setNlpStatus] = useState<string>("pending");
  const [pendingChanges, setPendingChanges] = useState<
    Map<number, { segment_type: string; speaker_name?: string | null }>
  >(new Map());

  const loadData = useCallback(async () => {
    setLoading(true);

    try {
      const [attrs, status] = await Promise.all([
        getChapterAttributions(chapterId),
        getChapterNlpStatus(chapterId),
      ]);
      setAttributions(attrs);
      setNlpStatus(status.status);
    } catch {
      // may not be processed yet
    } finally {
      setLoading(false);
    }
  }, [chapterId]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const handleReprocess = async () => {
    setProcessing(true);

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
      next.set(paragraphIndex, { segment_type: segmentType });
      return next;
    });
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

      <div className="flex-1 overflow-y-auto">
        {loading ? (
          <div className="flex items-center justify-center py-8">
            <Loader2 className="h-6 w-6 animate-spin text-gray-400" />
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
                      <div className="flex items-center gap-2 mb-1">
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
                          <span className="text-xs text-gray-400">
                            {attr.speaker_name}
                          </span>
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

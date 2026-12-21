import { Loader2, Play, Square } from "lucide-react";
import { useCallback, useRef, useState } from "react";
import { useQuery } from "@tanstack/react-query";

import { getVoices, previewVoice } from "../../api/audio";

import type { EdgeTTSVoice } from "../../types";

function Pulse({ className = "" }: { className?: string }) {
  return (
    <div
      className={`rounded bg-gray-200 dark:bg-gray-700 animate-pulse ${className}`}
    />
  );
}

interface VoiceSelectorProps {
  value: string;
  onChange: (shortName: string) => void;
  compact?: boolean;
}

function groupByLocale(voices: EdgeTTSVoice[]) {
  const groups = new Map<string, EdgeTTSVoice[]>();

  for (const v of voices) {
    const locale = v.locale.split("-").slice(0, 2).join("-");
    const list = groups.get(locale) ?? [];
    list.push(v);
    groups.set(locale, list);
  }

  return groups;
}

export function VoiceSelector({ value, onChange, compact }: VoiceSelectorProps) {
  const [search, setSearch] = useState("");
  const [previewingVoice, setPreviewingVoice] = useState<string | null>(null);
  const [loadingPreview, setLoadingPreview] = useState<string | null>(null);
  const audioRef = useRef<HTMLAudioElement | null>(null);

  const { data: voices = [], isLoading } = useQuery({
    queryKey: ["edge-tts-voices"],
    queryFn: () => getVoices(),
    staleTime: Infinity,
  });

  const filtered = search
    ? voices.filter(
        (v) =>
          v.friendly_name.toLowerCase().includes(search.toLowerCase()) ||
          v.locale.toLowerCase().includes(search.toLowerCase()) ||
          v.short_name.toLowerCase().includes(search.toLowerCase()),
      )
    : voices;

  const groups = groupByLocale(filtered);

  const handlePreview = useCallback(async (shortName: string) => {
    if (audioRef.current) {
      audioRef.current.pause();
      audioRef.current = null;
    }

    if (previewingVoice === shortName || loadingPreview === shortName) {
      setPreviewingVoice(null);
      setLoadingPreview(null);
      return;
    }

    setLoadingPreview(shortName);

    try {
      const blob = await previewVoice(shortName);
      const url = URL.createObjectURL(blob);
      const audio = new Audio(url);
      audioRef.current = audio;
      setLoadingPreview(null);
      setPreviewingVoice(shortName);
      audio.onended = () => {
        setPreviewingVoice(null);
        URL.revokeObjectURL(url);
      };
      await audio.play();
    } catch {
      setLoadingPreview(null);
      setPreviewingVoice(null);
    }
  }, [previewingVoice, loadingPreview]);

  if (compact) {
    if (isLoading) {
      return <Pulse className="h-6 w-full" />;
    }

    return (
      <select
        value={value}
        onChange={(e) => onChange(e.target.value)}
        className="bg-gray-700 text-gray-200 text-xs rounded-lg border border-gray-600 px-2 py-1 w-full focus:outline-none focus:border-indigo-500"
      >
        {Array.from(groups.entries()).map(([locale, localeVoices]) => (
          <optgroup key={locale} label={locale}>
            {localeVoices.map((v) => (
              <option key={v.short_name} value={v.short_name}>
                {v.friendly_name} ({v.gender})
              </option>
            ))}
          </optgroup>
        ))}
      </select>
    );
  }

  if (isLoading) {
    return (
      <div className="space-y-2">
        <Pulse className="h-9 w-full" />
        <div className="space-y-1">
          <Pulse className="h-4 w-20" />
          <Pulse className="h-8 w-full" />
          <Pulse className="h-8 w-full" />
          <Pulse className="h-4 w-16" />
          <Pulse className="h-8 w-full" />
          <Pulse className="h-8 w-full" />
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-2">
      <input
        type="text"
        placeholder="Search voices..."
        value={search}
        onChange={(e) => setSearch(e.target.value)}
        className="w-full bg-gray-700 text-gray-200 text-sm rounded-lg border border-gray-600 px-3 py-2 focus:outline-none focus:border-indigo-500"
      />

      <div className="max-h-48 overflow-y-auto space-y-1">
        {Array.from(groups.entries()).map(([locale, localeVoices]) => (
          <div key={locale}>
            <div className="text-xs font-medium text-gray-400 px-2 py-1 sticky top-0 bg-gray-800">
              {locale}
            </div>
            {localeVoices.map((v) => (
              <div
                key={v.short_name}
                className={`flex items-center justify-between px-2 py-1.5 rounded cursor-pointer text-sm transition-colors ${
                  v.short_name === value
                    ? "bg-indigo-600/20 text-indigo-300"
                    : "text-gray-300 hover:bg-gray-700"
                }`}
                onClick={() => onChange(v.short_name)}
              >
                <div className="flex items-center gap-2 min-w-0">
                  <span className="truncate">{v.friendly_name}</span>
                  <span
                    className={`text-xs px-1.5 py-0.5 rounded-full flex-shrink-0 ${
                      v.gender === "Male"
                        ? "bg-blue-500/20 text-blue-300"
                        : "bg-pink-500/20 text-pink-300"
                    }`}
                  >
                    {v.gender}
                  </span>
                </div>
                <button
                  onClick={(e) => {
                    e.stopPropagation();
                    handlePreview(v.short_name);
                  }}
                  className="p-1 rounded text-gray-400 hover:text-white transition-colors flex-shrink-0 ml-2"
                  title="Preview"
                >
                  {loadingPreview === v.short_name ? (
                    <Loader2 className="h-3 w-3 animate-spin" />
                  ) : previewingVoice === v.short_name ? (
                    <Square className="h-3 w-3" />
                  ) : (
                    <Play className="h-3 w-3" />
                  )}
                </button>
              </div>
            ))}
          </div>
        ))}

        {filtered.length === 0 && (
          <div className="text-sm text-gray-500 text-center py-4">
            No voices found
          </div>
        )}
      </div>
    </div>
  );
}

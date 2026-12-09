import {
  Globe,
  Headphones,
  Pause,
  Play,
  SkipBack,
  SkipForward,
  Square,
  X,
} from "lucide-react";

import type { UseTTSReturn } from "../../hooks/useTTS";
import { VoiceSelector } from "./VoiceSelector";

interface TTSControlsProps {
  tts: UseTTSReturn;
  voiceURI: string | null;
  rate: number;
  onVoiceChange: (uri: string) => void;
  onRateChange: (rate: number) => void;
  onClose: () => void;
  mode?: "browser" | "server";
  edgeVoice?: string;
  onEdgeVoiceChange?: (shortName: string) => void;
  onSwitchMode?: () => void;
}

const RATES = [0.5, 0.75, 1, 1.25, 1.5, 2] as const;

function groupVoicesByLang(voices: SpeechSynthesisVoice[]) {
  const groups = new Map<string, SpeechSynthesisVoice[]>();

  for (const voice of voices) {
    const lang = voice.lang.split("-")[0];
    const list = groups.get(lang) ?? [];
    list.push(voice);
    groups.set(lang, list);
  }

  return groups;
}

export function TTSControls({
  tts,
  voiceURI,
  rate,
  onVoiceChange,
  onRateChange,
  onClose,
  mode = "browser",
  edgeVoice,
  onEdgeVoiceChange,
  onSwitchMode,
}: TTSControlsProps) {
  const voiceGroups = groupVoicesByLang(tts.availableVoices);

  return (
    <div className="fixed bottom-4 left-1/2 -translate-x-1/2 z-20 flex items-center gap-2 bg-gray-800/95 backdrop-blur border border-gray-700 rounded-full px-4 py-2 shadow-lg">
      {onSwitchMode && (
        <button
          onClick={onSwitchMode}
          className="p-1.5 rounded-full text-gray-400 hover:text-white hover:bg-gray-700 transition-colors"
          title={mode === "browser" ? "Browser TTS" : "Server TTS"}
        >
          {mode === "browser" ? (
            <Globe className="h-4 w-4" />
          ) : (
            <Headphones className="h-4 w-4" />
          )}
        </button>
      )}

      <button
        onClick={tts.skipBackward}
        className="p-1.5 rounded-full text-gray-300 hover:text-white hover:bg-gray-700 transition-colors"
        title="Previous paragraph"
      >
        <SkipBack className="h-4 w-4" />
      </button>

      {tts.isPlaying ? (
        <button
          onClick={tts.pause}
          className="p-2 rounded-full bg-indigo-600 text-white hover:bg-indigo-500 transition-colors"
          title="Pause"
        >
          <Pause className="h-5 w-5" />
        </button>
      ) : (
        <button
          onClick={tts.isPaused ? tts.resume : () => tts.play()}
          className="p-2 rounded-full bg-indigo-600 text-white hover:bg-indigo-500 transition-colors"
          title={tts.isPaused ? "Resume" : "Play"}
        >
          <Play className="h-5 w-5" />
        </button>
      )}

      <button
        onClick={tts.stop}
        className="p-1.5 rounded-full text-gray-300 hover:text-white hover:bg-gray-700 transition-colors"
        title="Stop"
      >
        <Square className="h-4 w-4" />
      </button>

      <button
        onClick={tts.skipForward}
        className="p-1.5 rounded-full text-gray-300 hover:text-white hover:bg-gray-700 transition-colors"
        title="Next paragraph"
      >
        <SkipForward className="h-4 w-4" />
      </button>

      <div className="w-px h-6 bg-gray-600 mx-1" />

      {mode === "server" && edgeVoice && onEdgeVoiceChange ? (
        <VoiceSelector
          value={edgeVoice}
          onChange={onEdgeVoiceChange}
          compact
        />
      ) : (
        <select
          value={voiceURI ?? ""}
          onChange={(e) => onVoiceChange(e.target.value)}
          className="bg-gray-700 text-gray-200 text-xs rounded-lg border border-gray-600 px-2 py-1 max-w-[160px] focus:outline-none focus:border-indigo-500"
          title="Voice"
        >
          <option value="">Default</option>
          {Array.from(voiceGroups.entries()).map(([lang, voices]) => (
            <optgroup key={lang} label={lang.toUpperCase()}>
              {voices.map((v) => (
                <option key={v.voiceURI} value={v.voiceURI}>
                  {v.name}
                </option>
              ))}
            </optgroup>
          ))}
        </select>
      )}

      <select
        value={rate}
        onChange={(e) => onRateChange(Number(e.target.value))}
        className="bg-gray-700 text-gray-200 text-xs rounded-lg border border-gray-600 px-2 py-1 w-16 focus:outline-none focus:border-indigo-500"
        title="Speed"
      >
        {RATES.map((r) => (
          <option key={r} value={r}>
            {r}x
          </option>
        ))}
      </select>

      <div className="w-px h-6 bg-gray-600 mx-1" />

      <button
        onClick={onClose}
        className="p-1.5 rounded-full text-gray-400 hover:text-white hover:bg-gray-700 transition-colors"
        title="Close"
      >
        <X className="h-4 w-4" />
      </button>
    </div>
  );
}

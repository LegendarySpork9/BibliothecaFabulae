import { Check, Globe, Headphones, Users, X } from "lucide-react";
import { useState } from "react";
import { VoiceSelector } from "./VoiceSelector";
import { GenderedVoiceConfigPanel } from "./GenderedVoiceConfigPanel";

interface TTSModeModalProps {
  isCached: boolean;
  isGenderedCached: boolean;
  edgeVoice: string;
  onEdgeVoiceChange: (voice: string) => void;
  onSelectBrowser: () => void;
  onSelectServer: (remember: boolean) => void;
  onSelectGendered: (remember: boolean) => void;
  onClose: () => void;
  genderedNarrator: string;
  genderedMale: string;
  genderedFemale: string;
  onGenderedNarratorChange: (voice: string) => void;
  onGenderedMaleChange: (voice: string) => void;
  onGenderedFemaleChange: (voice: string) => void;
}

export function TTSModeModal({
  isCached,
  isGenderedCached,
  edgeVoice,
  onEdgeVoiceChange,
  onSelectBrowser,
  onSelectServer,
  onSelectGendered,
  onClose,
  genderedNarrator,
  genderedMale,
  genderedFemale,
  onGenderedNarratorChange,
  onGenderedMaleChange,
  onGenderedFemaleChange,
}: TTSModeModalProps) {
  const [remember, setRemember] = useState(false);

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 backdrop-blur-sm">
      <div className="bg-gray-800 rounded-xl shadow-xl w-full max-w-5xl mx-4 border border-gray-700 max-h-[90vh] flex flex-col">
        <div className="flex items-center justify-between px-6 py-4 border-b border-gray-700 flex-shrink-0">
          <h2 className="text-lg font-semibold text-gray-100">
            Text-to-Speech
          </h2>
          <button
            onClick={onClose}
            className="p-1.5 rounded text-gray-400 hover:text-gray-200 hover:bg-gray-700 transition-colors"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <div className="p-6 space-y-4 overflow-y-auto">
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
            <button
              onClick={onSelectBrowser}
              className="flex flex-col items-center gap-3 p-4 rounded-lg border border-gray-600 hover:border-indigo-500 hover:bg-gray-750 transition-colors text-left"
            >
              <Globe className="h-8 w-8 text-gray-400" />
              <div className="text-center">
                <div className="font-medium text-gray-200">Browser TTS</div>
                <div className="text-xs text-gray-400 mt-1">
                  Uses your browser's built-in voices. Instant, no download
                  required. Quality varies by browser.
                </div>
              </div>
            </button>

            <div className="flex flex-col items-center gap-3 p-4 rounded-lg border border-gray-600 relative">
              {isCached && (
                <span className="absolute top-2 right-2 flex items-center gap-1 text-xs text-green-400 bg-green-500/10 px-2 py-0.5 rounded-full">
                  <Check className="h-3 w-3" />
                  Cached
                </span>
              )}
              <Headphones className="h-8 w-8 text-indigo-400" />
              <div className="text-center">
                <div className="font-medium text-gray-200">Basic</div>
                <div className="text-xs text-gray-400 mt-1">
                  High-quality neural voice via edge-tts. Requires generation (a
                  few seconds per chapter).
                </div>
              </div>

              <div className="w-full mt-2">
                <VoiceSelector
                  value={edgeVoice}
                  onChange={onEdgeVoiceChange}
                />
              </div>

              <button
                onClick={() => onSelectServer(remember)}
                className="w-full mt-2 px-4 py-2 bg-indigo-600 text-white text-sm font-medium rounded-lg hover:bg-indigo-500 transition-colors"
              >
                {isCached ? "Play" : "Generate & Play"}
              </button>
            </div>

            <div className="flex flex-col items-center gap-3 p-4 rounded-lg border border-gray-600 relative">
              {isGenderedCached && (
                <span className="absolute top-2 right-2 flex items-center gap-1 text-xs text-green-400 bg-green-500/10 px-2 py-0.5 rounded-full">
                  <Check className="h-3 w-3" />
                  Cached
                </span>
              )}
              <Users className="h-8 w-8 text-purple-400" />
              <div className="text-center">
                <div className="font-medium text-gray-200">Gendered</div>
                <div className="text-xs text-gray-400 mt-1">
                  Different voices for narration, male dialogue, and female
                  dialogue. Requires dialogue analysis.
                </div>
              </div>

              <div className="w-full mt-2">
                <GenderedVoiceConfigPanel
                  narratorVoice={genderedNarrator}
                  maleVoice={genderedMale}
                  femaleVoice={genderedFemale}
                  onNarratorChange={onGenderedNarratorChange}
                  onMaleChange={onGenderedMaleChange}
                  onFemaleChange={onGenderedFemaleChange}
                />
              </div>

              <button
                onClick={() => onSelectGendered(remember)}
                className="w-full mt-2 px-4 py-2 bg-purple-600 text-white text-sm font-medium rounded-lg hover:bg-purple-500 transition-colors"
              >
                {isGenderedCached ? "Play" : "Analyse & Generate"}
              </button>
            </div>
          </div>

          <div className="space-y-1">
            <label className="flex items-center gap-2 text-sm text-gray-400 cursor-pointer">
              <input
                type="checkbox"
                checked={remember}
                onChange={(e) => setRemember(e.target.checked)}
                className="rounded border-gray-600 bg-gray-700 text-indigo-600 focus:ring-indigo-500"
              />
              Remember my choice
            </label>
            {remember && (
              <p className="text-xs text-gray-500 ml-6">
                You can change this later using the mode icon in the playback
                controls.
              </p>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}

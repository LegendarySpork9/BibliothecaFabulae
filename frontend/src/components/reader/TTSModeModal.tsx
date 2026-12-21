import { Check, Fingerprint, Globe, Headphones, Link as LinkIcon, Users, X } from "lucide-react";
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";

import { getCharacterReadiness } from "../../api/audio";
import { GenderedVoiceConfigPanel } from "./GenderedVoiceConfigPanel";
import { VoiceSelector } from "./VoiceSelector";

import type { CharacterReadiness } from "../../types";

interface TTSModeModalProps {
  isCached: boolean;
  isGenderedCached: boolean;
  isCharacterCached: boolean;
  edgeVoice: string;
  onEdgeVoiceChange: (voice: string) => void;
  onSelectBrowser: () => void;
  onSelectServer: (remember: boolean) => void;
  onRegenerateServer: (remember: boolean) => void;
  onSelectGendered: (remember: boolean) => void;
  onRegenerateGendered: (remember: boolean) => void;
  onSelectCharacter: (remember: boolean) => void;
  onRegenerateCharacter: (remember: boolean) => void;
  onClose: () => void;
  genderedNarrator: string;
  genderedMale: string;
  genderedFemale: string;
  onGenderedNarratorChange: (voice: string) => void;
  onGenderedMaleChange: (voice: string) => void;
  onGenderedFemaleChange: (voice: string) => void;
  ficId: number;
  chapterId: number | null;
}

export function TTSModeModal({
  isCached,
  isGenderedCached,
  isCharacterCached,
  edgeVoice,
  onEdgeVoiceChange,
  onSelectBrowser,
  onSelectServer,
  onRegenerateServer,
  onSelectGendered,
  onRegenerateGendered,
  onSelectCharacter,
  onRegenerateCharacter,
  onClose,
  genderedNarrator,
  genderedMale,
  genderedFemale,
  onGenderedNarratorChange,
  onGenderedMaleChange,
  onGenderedFemaleChange,
  ficId,
  chapterId,
}: TTSModeModalProps) {
  const [remember, setRemember] = useState(false);
  const [readiness, setReadiness] = useState<CharacterReadiness | null>(null);
  const [readinessLoading, setReadinessLoading] = useState(true);

  useEffect(() => {
    if (!chapterId) {
      setReadinessLoading(false);
      return;
    }
    setReadinessLoading(true);
    getCharacterReadiness(ficId, chapterId)
      .then(setReadiness)
      .catch(() => setReadiness(null))
      .finally(() => setReadinessLoading(false));
  }, [ficId, chapterId]);

  const isDisabled = !readinessLoading && (!readiness || readiness.reason === "not_configured");
  const canGenerate = readiness?.can_generate ?? false;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 backdrop-blur-sm">
      <div className="bg-gray-800 rounded-xl shadow-xl w-full max-w-6xl mx-4 border border-gray-700 max-h-[90vh] flex flex-col">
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
          <div className="grid grid-cols-1 sm:grid-cols-4 gap-4">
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

              {isCached ? (
                <div className="w-full mt-2 flex gap-2">
                  <button
                    onClick={() => onSelectServer(remember)}
                    className="flex-1 px-4 py-2 bg-indigo-600 text-white text-sm font-medium rounded-lg hover:bg-indigo-500 transition-colors"
                  >
                    Play
                  </button>
                  <button
                    onClick={() => onRegenerateServer(remember)}
                    className="flex-1 px-4 py-2 bg-gray-700 text-indigo-300 text-sm font-medium rounded-lg hover:bg-gray-600 transition-colors"
                  >
                    Regenerate
                  </button>
                </div>
              ) : (
                <button
                  onClick={() => onSelectServer(remember)}
                  className="w-full mt-2 px-4 py-2 bg-indigo-600 text-white text-sm font-medium rounded-lg hover:bg-indigo-500 transition-colors"
                >
                  Generate & Play
                </button>
              )}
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

              {isGenderedCached ? (
                <div className="w-full mt-2 flex gap-2">
                  <button
                    onClick={() => onSelectGendered(remember)}
                    className="flex-1 px-4 py-2 bg-purple-600 text-white text-sm font-medium rounded-lg hover:bg-purple-500 transition-colors"
                  >
                    Play
                  </button>
                  <button
                    onClick={() => onRegenerateGendered(remember)}
                    className="flex-1 px-4 py-2 bg-gray-700 text-purple-300 text-sm font-medium rounded-lg hover:bg-gray-600 transition-colors"
                  >
                    Regenerate
                  </button>
                </div>
              ) : (
                <button
                  onClick={() => onSelectGendered(remember)}
                  className="w-full mt-2 px-4 py-2 bg-purple-600 text-white text-sm font-medium rounded-lg hover:bg-purple-500 transition-colors"
                >
                  Analyse & Generate
                </button>
              )}
            </div>

            <div
              className={`flex flex-col items-center gap-3 p-4 rounded-lg border relative ${
                isDisabled
                  ? "border-gray-700 opacity-60"
                  : "border-gray-600"
              }`}
            >
              {readinessLoading ? (
                <>
                  <div className="h-8 w-8 rounded-full bg-gray-700 animate-pulse" />
                  <div className="w-full space-y-2">
                    <div className="h-5 w-32 mx-auto rounded bg-gray-700 animate-pulse" />
                    <div className="h-3 w-full rounded bg-gray-700 animate-pulse" />
                    <div className="h-3 w-3/4 mx-auto rounded bg-gray-700 animate-pulse" />
                  </div>
                  <div className="w-full mt-2 space-y-1.5">
                    <div className="h-4 w-24 rounded bg-gray-700 animate-pulse" />
                    <div className="h-3 w-40 rounded bg-gray-700 animate-pulse" />
                  </div>
                  <div className="w-full mt-2 h-10 rounded-lg bg-gray-700 animate-pulse" />
                </>
              ) : (
                <>
                  {isCharacterCached && !isDisabled && (
                    <span className="absolute top-2 right-2 flex items-center gap-1 text-xs text-green-400 bg-green-500/10 px-2 py-0.5 rounded-full">
                      <Check className="h-3 w-3" />
                      Cached
                    </span>
                  )}

                  {isDisabled && (
                    <span className="absolute top-2 right-2 text-xs text-gray-500 bg-gray-700 px-2 py-0.5 rounded-full">
                      Not configured
                    </span>
                  )}

                  <Fingerprint
                    className={`h-8 w-8 ${isDisabled ? "text-gray-600" : "text-amber-400"}`}
                  />
                  <div className="text-center">
                    <div className={`font-medium ${isDisabled ? "text-gray-500" : "text-gray-200"}`}>
                      Character Voices
                    </div>
                    <div className="text-xs text-gray-400 mt-1">
                      Unique AI-cloned voices for each character via Coqui XTTS v2.
                    </div>
                    <div className="text-xs text-amber-500/70 mt-1">
                      Experimental — quality varies. Pacing, pronunciation and clarity may be inconsistent.
                    </div>
                  </div>

                  {isDisabled ? (
                    <div className="w-full mt-2 text-center">
                      <Link
                        to="/settings/gpu"
                        onClick={onClose}
                        className="inline-flex items-center gap-1 text-xs text-indigo-400 hover:text-indigo-300"
                      >
                        <LinkIcon className="h-3 w-3" />
                        Enable in Settings &rarr; GPU
                      </Link>
                    </div>
                  ) : (
                    <>
                      <div className="w-full mt-2 space-y-1">
                        <div className="flex items-center gap-2 text-xs">
                          <span
                            className={`h-2 w-2 rounded-full ${
                              readiness?.gpu_status === "online"
                                ? "bg-green-500"
                                : "bg-red-500"
                            }`}
                          />
                          <span className="text-gray-400">
                            {readiness?.mode === "local_cpu" ? "CPU" : "GPU"}{" "}
                            {readiness?.gpu_status}
                          </span>
                        </div>
                        <div className="text-xs text-gray-500">
                          {readiness?.profiles_assigned}/{readiness?.profiles_needed}{" "}
                          characters have voice profiles
                        </div>
                        {readiness?.mode === "local_cpu" && (
                          <div className="text-xs text-amber-500">
                            Slow on CPU (~1 min per paragraph)
                          </div>
                        )}
                      </div>

                      {isCharacterCached ? (
                        <div className="w-full mt-2 flex gap-2">
                          <button
                            onClick={() => onSelectCharacter(remember)}
                            className="flex-1 px-4 py-2 bg-amber-600 text-white text-sm font-medium rounded-lg hover:bg-amber-500 transition-colors"
                          >
                            Play
                          </button>
                          <button
                            onClick={() => onRegenerateCharacter(remember)}
                            className="flex-1 px-4 py-2 bg-gray-700 text-amber-300 text-sm font-medium rounded-lg hover:bg-gray-600 transition-colors"
                          >
                            Regenerate
                          </button>
                        </div>
                      ) : (
                        <button
                          onClick={() => onSelectCharacter(remember)}
                          disabled={!canGenerate}
                          className="w-full mt-2 px-4 py-2 bg-amber-600 text-white text-sm font-medium rounded-lg hover:bg-amber-500 disabled:opacity-50 transition-colors"
                        >
                          {canGenerate
                            ? "Generate & Play"
                            : readiness?.gpu_status === "offline"
                              ? "GPU Offline"
                              : "Generate & Play"}
                        </button>
                      )}
                    </>
                  )}
                </>
              )}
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

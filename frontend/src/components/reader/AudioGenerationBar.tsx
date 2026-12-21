import { useEffect, useState } from "react";

import type { GenerationStatus } from "../../hooks/useServerTTS";

interface AudioGenerationBarProps {
  status: GenerationStatus;
  progress: { completed: number; total: number } | null;
  errorMessage: string | null;
}

export function AudioGenerationBar({
  status,
  progress,
  errorMessage,
}: AudioGenerationBarProps) {
  const [showReady, setShowReady] = useState(false);
  const [wasGenerating, setWasGenerating] = useState(false);

  useEffect(() => {
    if (status === "generating") {
      setWasGenerating(true);
    }

    if (status === "ready" && wasGenerating) {
      setShowReady(true);
      const timer = setTimeout(() => {
        setShowReady(false);
        setWasGenerating(false);
      }, 2000);
      return () => clearTimeout(timer);
    }
  }, [status, wasGenerating]);

  if (status === "idle") return null;

  if (status === "error") {
    return (
      <div className="w-full bg-red-900/50 border-b border-red-700 px-4 py-2 flex items-center justify-between">
        <span className="text-sm text-red-300">
          {errorMessage || "Audio generation failed"}
        </span>
      </div>
    );
  }

  if (showReady) {
    return (
      <div className="w-full bg-green-900/50 border-b border-green-700 px-4 py-2 flex items-center justify-center">
        <span className="text-sm text-green-300 font-medium">
          Audio ready!
        </span>
      </div>
    );
  }

  if (status === "queued_gpu") {
    return (
      <div className="w-full bg-amber-900/50 border-b border-amber-700 px-4 py-2 flex items-center gap-3">
        <div className="animate-pulse h-2.5 w-2.5 rounded-full bg-amber-500 flex-shrink-0" />
        <span className="text-sm text-amber-300">
          {errorMessage || "Waiting for GPU machine..."}
        </span>
      </div>
    );
  }

  if (status === "generating") {
    const pct =
      progress && progress.total > 0
        ? (progress.completed / progress.total) * 100
        : 0;

    return (
      <div className="w-full bg-gray-800 border-b border-gray-700 px-4 flex items-center gap-3 h-8">
        <div className="animate-spin rounded-full h-4 w-4 border-2 border-indigo-500 border-t-transparent flex-shrink-0" />
        <div className="flex-1 h-1.5 bg-gray-700 rounded-full overflow-hidden">
          <div
            className="h-full bg-indigo-500 rounded-full transition-all duration-300"
            style={{ width: `${pct}%` }}
          />
        </div>
        <span className="text-xs text-gray-400 flex-shrink-0 -translate-y-0.5">
          {progress
            ? `${progress.completed} / ${progress.total} paragraphs`
            : "Starting..."}
        </span>
      </div>
    );
  }

  return null;
}

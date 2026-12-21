import { useCallback, useEffect, useRef, useState } from "react";
import { useQuery } from "@tanstack/react-query";

import {
  getAudioFileBlob,
  getChapterAudioCache,
  getJobStatus,
  startGeneration,
} from "../api/audio";

import type { UseTTSReturn } from "./useTTS";

export interface UseServerTTSOptions {
  ficId: number;
  chapterId: number | null;
  nextChapterId: number | null;
  contentRef: React.RefObject<HTMLDivElement | null>;
  contentLoaded: boolean;
  chapterIndex: number;
  totalChapters: number;
  voiceShortName: string;
  rate: number;
  audioType?: "basic" | "gendered" | "character";
  onChapterAdvance: () => void;
  onParagraphChange: (idx: number) => void;
}

export type GenerationStatus = "idle" | "generating" | "ready" | "error" | "queued_gpu";

export interface UseServerTTSReturn extends UseTTSReturn {
  generationStatus: GenerationStatus;
  generationProgress: { completed: number; total: number } | null;
  generateAudio: (overrideAudioType?: "basic" | "gendered" | "character") => void;
  errorMessage: string | null;
}

const PREFETCH_AHEAD = 5;
const NEXT_CHAPTER_TRIGGER_PCT = 0.5;

export function useServerTTS({
  ficId,
  chapterId,
  nextChapterId,
  contentRef,
  contentLoaded,
  chapterIndex,
  totalChapters,
  voiceShortName,
  rate,
  audioType = "basic",
  onChapterAdvance,
  onParagraphChange,
}: UseServerTTSOptions): UseServerTTSReturn {
  const [isPlaying, setIsPlaying] = useState(false);
  const [isPaused, setIsPaused] = useState(false);
  const [currentParagraph, setCurrentParagraph] = useState(0);
  const [generationStatus, setGenerationStatus] =
    useState<GenerationStatus>("idle");
  const [generationProgress, setGenerationProgress] = useState<{
    completed: number;
    total: number;
  } | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [activeJobId, setActiveJobId] = useState<number | null>(null);

  const audioRef = useRef<HTMLAudioElement | null>(null);
  const paragraphCountRef = useRef(0);
  const speakingIdxRef = useRef(0);
  const isPlayingRef = useRef(false);
  const pendingAutoPlay = useRef(false);
  const blobCache = useRef<Map<string, string>>(new Map());
  const paragraphIndicesRef = useRef<number[]>([]);
  const nextChapterTriggered = useRef(false);

  const onChapterAdvanceRef = useRef(onChapterAdvance);
  onChapterAdvanceRef.current = onChapterAdvance;
  const onParagraphChangeRef = useRef(onParagraphChange);
  onParagraphChangeRef.current = onParagraphChange;
  const rateRef = useRef(rate);
  rateRef.current = rate;
  const chapterIndexRef = useRef(chapterIndex);
  chapterIndexRef.current = chapterIndex;
  const totalChaptersRef = useRef(totalChapters);
  totalChaptersRef.current = totalChapters;
  const ficIdRef = useRef(ficId);
  ficIdRef.current = ficId;
  const chapterIdRef = useRef(chapterId);
  chapterIdRef.current = chapterId;
  const voiceRef = useRef(voiceShortName);
  voiceRef.current = voiceShortName;
  const audioTypeRef = useRef(audioType);
  audioTypeRef.current = audioType;
  const nextChapterIdRef = useRef(nextChapterId);
  nextChapterIdRef.current = nextChapterId;

  useQuery({
    queryKey: ["audio-job", activeJobId],
    queryFn: async () => {
      if (!activeJobId) return null;
      const job = await getJobStatus(activeJobId);

      if (job.status === "generating" || job.status === "queued") {
        setGenerationProgress(
          job.total_paragraphs
            ? { completed: job.completed_paragraphs, total: job.total_paragraphs }
            : null,
        );
      }

      if (job.status === "queued_gpu") {
        setGenerationStatus("queued_gpu");
        setErrorMessage(job.status_message || "Waiting for GPU machine...");
      }

      if (job.status === "complete") {
        revokeBlobUrls();
        setGenerationStatus("ready");
        setActiveJobId(null);
        paragraphCountRef.current = job.total_paragraphs ?? 0;
      }

      if (job.status === "failed") {
        setGenerationStatus("error");
        setErrorMessage(job.status_message || "Audio generation failed");
        setActiveJobId(null);
      }

      return job;
    },
    enabled: activeJobId !== null,
    refetchInterval: activeJobId !== null ? 2000 : false,
  });

  const checkCache = useCallback(async () => {
    if (!chapterId) return false;

    try {
      const currentAudioType = audioTypeRef.current;
      const cache = await getChapterAudioCache(ficId, chapterId, currentAudioType);

      if (cache.cached && (currentAudioType === "gendered" || cache.voice_short_name === voiceShortName)) {
        paragraphCountRef.current = cache.paragraph_count ?? 0;
        setGenerationStatus("ready");
        return true;
      }
    } catch {
      // not cached
    }

    return false;
  }, [ficId, chapterId, voiceShortName, audioType]);

  useEffect(() => {
    setGenerationStatus("idle");
    setGenerationProgress(null);
    setErrorMessage(null);
    setActiveJobId(null);
    paragraphCountRef.current = 0;
    nextChapterTriggered.current = false;

    revokeBlobUrls();

    if (chapterId) {
      checkCache();
    }
  }, [chapterId, checkCache]);

  function revokeBlobUrls() {
    blobCache.current.forEach((url) => URL.revokeObjectURL(url));
    blobCache.current.clear();
  }

  function extractParagraphIndices() {
    if (!contentRef.current) return;

    const elements = contentRef.current.querySelectorAll("p");
    const indices: number[] = [];

    elements.forEach((p, idx) => {
      const text = p.textContent?.trim();

      if (text) {
        indices.push(idx);
      }
    });

    paragraphIndicesRef.current = indices;
  }

  const getBlobUrl = useCallback(
    async (paragraphIndex: number): Promise<string | null> => {
      if (!chapterIdRef.current) return null;

      const key = `${ficIdRef.current}-${chapterIdRef.current}-${audioTypeRef.current}-${paragraphIndex}`;
      const cached = blobCache.current.get(key);

      if (cached) return cached;

      try {
        const blob = await getAudioFileBlob(
          ficIdRef.current,
          chapterIdRef.current,
          paragraphIndex,
          audioTypeRef.current,
        );
        const url = URL.createObjectURL(blob);
        blobCache.current.set(key, url);
        return url;
      } catch {
        return null;
      }
    },
    [],
  );

  const prefetch = useCallback(
    (fromIdx: number) => {
      const end = Math.min(fromIdx + PREFETCH_AHEAD, paragraphCountRef.current);

      for (let i = fromIdx; i < end; i++) {
        getBlobUrl(i);
      }
    },
    [getBlobUrl],
  );

  const triggerNextChapterGeneration = useCallback(() => {
    if (nextChapterTriggered.current) return;

    const nextId = nextChapterIdRef.current;

    if (!nextId) return;

    nextChapterTriggered.current = true;

    startGeneration({
      fic_id: ficIdRef.current,
      chapter_id: nextId,
      voice_short_name: voiceRef.current,
      audio_type: audioTypeRef.current,
    }).catch(() => {});
  }, []);

  const playParagraphRef = useRef<(internalIdx: number) => Promise<void>>(
    async () => {},
  );

  playParagraphRef.current = async (internalIdx: number) => {
    if (internalIdx >= paragraphCountRef.current) {
      isPlayingRef.current = false;
      setIsPlaying(false);
      setIsPaused(false);

      if (chapterIndexRef.current < totalChaptersRef.current - 1) {
        pendingAutoPlay.current = true;
        onChapterAdvanceRef.current();
      }

      return;
    }

    const total = paragraphCountRef.current;

    if (
      total > 0 &&
      internalIdx / total >= NEXT_CHAPTER_TRIGGER_PCT
    ) {
      triggerNextChapterGeneration();
    }

    prefetch(internalIdx + 1);

    const url = await getBlobUrl(internalIdx);

    if (!url) {
      if (isPlayingRef.current && internalIdx + 1 < paragraphCountRef.current) {
        playParagraphRef.current(internalIdx + 1);
        return;
      }

      isPlayingRef.current = false;
      setIsPlaying(false);
      setErrorMessage(`Failed to load audio for paragraph ${internalIdx + 1}`);
      return;
    }

    const prevAudio = audioRef.current;

    if (prevAudio) {
      prevAudio.onended = null;
      prevAudio.onerror = null;
      prevAudio.pause();
    }

    const audio = new Audio(url);
    audio.playbackRate = Math.min(4, Math.max(0.25, rateRef.current));
    audioRef.current = audio;

    speakingIdxRef.current = internalIdx;
    const domIdx = paragraphIndicesRef.current[internalIdx] ?? internalIdx;
    setCurrentParagraph(domIdx);
    onParagraphChangeRef.current(domIdx);

    highlightParagraph(domIdx);

    audio.onended = () => {
      if (!isPlayingRef.current) return;
      playParagraphRef.current(internalIdx + 1);
    };

    audio.onerror = () => {
      if (!isPlayingRef.current) return;

      if (internalIdx + 1 < paragraphCountRef.current) {
        playParagraphRef.current(internalIdx + 1);
      } else {
        isPlayingRef.current = false;
        setIsPlaying(false);
        setIsPaused(false);
      }
    };

    try {
      await audio.play();
    } catch {
      // browser blocked autoplay
    }
  };

  function highlightParagraph(domIdx: number) {
    if (!contentRef.current) return;

    const paragraphs = contentRef.current.querySelectorAll("p");
    paragraphs.forEach((p) => p.classList.remove("tts-speaking"));

    if (paragraphs[domIdx]) {
      paragraphs[domIdx].classList.add("tts-speaking");
      paragraphs[domIdx].scrollIntoView({ behavior: "smooth", block: "center" });
    }
  }

  function clearHighlight() {
    if (!contentRef.current) return;

    contentRef.current
      .querySelectorAll("p.tts-speaking")
      .forEach((p) => p.classList.remove("tts-speaking"));
  }

  const generateAudio = useCallback(async (overrideAudioType?: "basic" | "gendered" | "character") => {
    if (!chapterId) return;

    const effectiveType = overrideAudioType || audioTypeRef.current;
    if (overrideAudioType) audioTypeRef.current = overrideAudioType;

    revokeBlobUrls();
    setGenerationStatus("generating");
    setGenerationProgress(null);
    setErrorMessage(null);

    try {
      const result = await startGeneration({
        fic_id: ficId,
        chapter_id: chapterId,
        voice_short_name: voiceShortName,
        audio_type: effectiveType,
      });

      if (result.status === "cached") {
        const cache = await getChapterAudioCache(ficId, chapterId, effectiveType);
        paragraphCountRef.current = cache.paragraph_count ?? 0;
        setGenerationStatus("ready");
      } else if ("job_id" in result) {
        setActiveJobId(result.job_id);
      }
    } catch {
      setGenerationStatus("error");
      setErrorMessage("Failed to start audio generation");
    }
  }, [ficId, chapterId, voiceShortName, audioType]);

  const play = useCallback(
    (fromParagraph?: number) => {
      if (generationStatus !== "ready" || paragraphCountRef.current === 0) return;

      extractParagraphIndices();

      let startIdx = 0;

      if (fromParagraph !== undefined) {
        const found = paragraphIndicesRef.current.indexOf(fromParagraph);
        startIdx = found >= 0 ? found : 0;
      }

      isPlayingRef.current = true;
      setIsPlaying(true);
      setIsPaused(false);
      playParagraphRef.current(startIdx);
    },
    [generationStatus],
  );

  const pause = useCallback(() => {
    if (!audioRef.current || !isPlayingRef.current) return;
    audioRef.current.pause();
    setIsPlaying(false);
    setIsPaused(true);
  }, []);

  const resume = useCallback(() => {
    if (!audioRef.current || !isPaused) return;
    audioRef.current.play();
    setIsPlaying(true);
    setIsPaused(false);
  }, [isPaused]);

  const stop = useCallback(() => {
    isPlayingRef.current = false;
    pendingAutoPlay.current = false;

    if (audioRef.current) {
      audioRef.current.onended = null;
      audioRef.current.onerror = null;
      audioRef.current.pause();
      audioRef.current = null;
    }

    setIsPlaying(false);
    setIsPaused(false);
    setCurrentParagraph(0);
    clearHighlight();
  }, []);

  const skipForward = useCallback(() => {
    if (!isPlayingRef.current) return;

    const next = speakingIdxRef.current + 1;

    if (audioRef.current) {
      audioRef.current.onended = null;
      audioRef.current.onerror = null;
      audioRef.current.pause();
    }

    if (next >= paragraphCountRef.current) {
      if (chapterIndexRef.current < totalChaptersRef.current - 1) {
        pendingAutoPlay.current = true;
        onChapterAdvanceRef.current();
      } else {
        isPlayingRef.current = false;
        setIsPlaying(false);
        setIsPaused(false);
        clearHighlight();
      }

      return;
    }

    isPlayingRef.current = true;
    setIsPlaying(true);
    setIsPaused(false);
    playParagraphRef.current(next);
  }, []);

  const skipBackward = useCallback(() => {
    if (!isPlayingRef.current) return;

    const prev = Math.max(0, speakingIdxRef.current - 1);

    if (audioRef.current) {
      audioRef.current.onended = null;
      audioRef.current.onerror = null;
      audioRef.current.pause();
    }

    isPlayingRef.current = true;
    setIsPlaying(true);
    setIsPaused(false);
    playParagraphRef.current(prev);
  }, []);

  useEffect(() => {
    if (audioRef.current) {
      audioRef.current.playbackRate = Math.min(4, Math.max(0.25, rate));
    }
  }, [rate]);

  useEffect(() => {
    if (!pendingAutoPlay.current || !contentLoaded) return;

    if (generationStatus === "ready" && paragraphCountRef.current > 0) {
      pendingAutoPlay.current = false;
      play(0);
    } else if (generationStatus === "idle") {
      generateAudio();
    }
  }, [contentLoaded, chapterIndex, generationStatus, play, generateAudio]);

  useEffect(() => {
    return () => {
      isPlayingRef.current = false;

      if (audioRef.current) {
        audioRef.current.onended = null;
        audioRef.current.onerror = null;
        audioRef.current.pause();
        audioRef.current = null;
      }

      clearHighlight();
    };
  }, [chapterIndex]);

  useEffect(() => {
    return () => {
      revokeBlobUrls();
    };
  }, []);

  return {
    isSupported: true,
    isPlaying,
    isPaused,
    currentParagraph,
    availableVoices: [],
    play,
    pause,
    resume,
    stop,
    skipForward,
    skipBackward,
    generationStatus,
    generationProgress,
    generateAudio,
    errorMessage,
  };
}

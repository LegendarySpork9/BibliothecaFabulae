import { useCallback, useEffect, useRef, useState } from "react";

export interface UseTTSOptions {
  contentRef: React.RefObject<HTMLDivElement | null>;
  contentLoaded: boolean;
  chapterIndex: number;
  totalChapters: number;
  voiceURI: string | null;
  rate: number;
  onChapterAdvance: () => void;
  onParagraphChange: (idx: number) => void;
}

export interface UseTTSReturn {
  isSupported: boolean;
  isPlaying: boolean;
  isPaused: boolean;
  currentParagraph: number;
  availableVoices: SpeechSynthesisVoice[];
  play: (fromParagraph?: number) => void;
  pause: () => void;
  resume: () => void;
  stop: () => void;
  skipForward: () => void;
  skipBackward: () => void;
}

const supported =
  typeof window !== "undefined" && "speechSynthesis" in window;

const SEPARATOR_RE = /^[\s*~\-=_·•—–#+.]{1,10}$/;

function getVoices(): SpeechSynthesisVoice[] {
  if (!supported) return [];
  return speechSynthesis.getVoices();
}

export function useTTS({
  contentRef,
  contentLoaded,
  chapterIndex,
  totalChapters,
  voiceURI,
  rate,
  onChapterAdvance,
  onParagraphChange,
}: UseTTSOptions): UseTTSReturn {
  const [availableVoices, setAvailableVoices] = useState<SpeechSynthesisVoice[]>(getVoices);
  const [isPlaying, setIsPlaying] = useState(false);
  const [isPaused, setIsPaused] = useState(false);
  const [currentParagraph, setCurrentParagraph] = useState(0);

  const paragraphTexts = useRef<string[]>([]);
  const paragraphIndices = useRef<number[]>([]);
  const speakingIdx = useRef(0);
  const isSpeaking = useRef(false);
  const pendingAutoPlay = useRef(false);
  const keepaliveTimer = useRef<ReturnType<typeof setInterval> | null>(null);

  const onChapterAdvanceRef = useRef(onChapterAdvance);
  onChapterAdvanceRef.current = onChapterAdvance;
  const onParagraphChangeRef = useRef(onParagraphChange);
  onParagraphChangeRef.current = onParagraphChange;
  const voiceURIRef = useRef(voiceURI);
  voiceURIRef.current = voiceURI;
  const rateRef = useRef(rate);
  rateRef.current = rate;
  const chapterIndexRef = useRef(chapterIndex);
  chapterIndexRef.current = chapterIndex;
  const totalChaptersRef = useRef(totalChapters);
  totalChaptersRef.current = totalChapters;

  useEffect(() => {
    if (!supported) return;

    const update = () => setAvailableVoices(speechSynthesis.getVoices());

    // Firefox returns voices synchronously; Chrome fires voiceschanged
    const voices = speechSynthesis.getVoices();
    if (voices.length > 0) setAvailableVoices(voices);

    speechSynthesis.addEventListener("voiceschanged", update);
    return () => speechSynthesis.removeEventListener("voiceschanged", update);
  }, []);

  const availableVoicesRef = useRef(availableVoices);
  availableVoicesRef.current = availableVoices;

  const resolveVoice = (): SpeechSynthesisVoice | null => {
    if (!voiceURIRef.current) return null;
    return availableVoicesRef.current.find((v) => v.voiceURI === voiceURIRef.current) ?? null;
  };

  const clampRate = (r: number) => Math.min(2, Math.max(0.5, r));

  const startKeepAlive = useCallback(() => {
    stopKeepAlive();
    keepaliveTimer.current = setInterval(() => {
      if (supported && speechSynthesis.speaking && !speechSynthesis.paused) {
        speechSynthesis.pause();
        speechSynthesis.resume();
      }
    }, 10_000);
  }, []);

  function stopKeepAlive() {
    if (keepaliveTimer.current) {
      clearInterval(keepaliveTimer.current);
      keepaliveTimer.current = null;
    }
  }

  const extractParagraphs = useCallback(() => {
    if (!contentRef.current) return;

    const elements = contentRef.current.querySelectorAll("p");
    const texts: string[] = [];
    const indices: number[] = [];

    elements.forEach((p, idx) => {
      const text = p.textContent?.trim();
      if (text) {
        texts.push(text);
        indices.push(idx);
      }
    });

    paragraphTexts.current = texts;
    paragraphIndices.current = indices;
  }, [contentRef]);

  const speakParagraphRef = useRef<(internalIdx: number) => void>(() => {});

  speakParagraphRef.current = (internalIdx: number) => {
    if (!supported || internalIdx >= paragraphTexts.current.length) {
      isSpeaking.current = false;
      setIsPlaying(false);
      setIsPaused(false);
      stopKeepAlive();

      if (chapterIndexRef.current < totalChaptersRef.current - 1) {
        pendingAutoPlay.current = true;
        onChapterAdvanceRef.current();
      }
      return;
    }

    const text = paragraphTexts.current[internalIdx];
    const domIdx = paragraphIndices.current[internalIdx];
    speakingIdx.current = internalIdx;
    setCurrentParagraph(domIdx);
    onParagraphChangeRef.current(domIdx);

    if (SEPARATOR_RE.test(text.trim())) {
      setTimeout(() => {
        if (!isSpeaking.current) return;
        speakParagraphRef.current(internalIdx + 1);
      }, 2500);
      return;
    }

    const utterance = new SpeechSynthesisUtterance(text);

    const voice = resolveVoice();
    if (voice) utterance.voice = voice;
    utterance.rate = clampRate(rateRef.current);

    utterance.onend = () => {
      if (!isSpeaking.current) return;
      speakParagraphRef.current(internalIdx + 1);
    };

    utterance.onerror = (e) => {
      if (e.error === "canceled" || e.error === "interrupted") return;
      isSpeaking.current = false;
      setIsPlaying(false);
      setIsPaused(false);
      stopKeepAlive();
    };

    speechSynthesis.speak(utterance);
  };

  const speakParagraph = useCallback(
    (internalIdx: number) => speakParagraphRef.current(internalIdx),
    []
  );

  const play = useCallback(
    (fromParagraph?: number) => {
      if (!supported) return;

      speechSynthesis.cancel();
      extractParagraphs();

      if (paragraphTexts.current.length === 0) return;

      let startInternal = 0;
      if (fromParagraph !== undefined) {
        const found = paragraphIndices.current.indexOf(fromParagraph);
        startInternal = found >= 0 ? found : 0;
      }

      isSpeaking.current = true;
      setIsPlaying(true);
      setIsPaused(false);
      startKeepAlive();
      speakParagraph(startInternal);
    },
    [extractParagraphs, speakParagraph, startKeepAlive]
  );

  const pause = useCallback(() => {
    if (!supported || !isSpeaking.current) return;
    speechSynthesis.pause();
    setIsPlaying(false);
    setIsPaused(true);
    stopKeepAlive();
  }, []);

  const resume = useCallback(() => {
    if (!supported || !isPaused) return;
    speechSynthesis.resume();
    setIsPlaying(true);
    setIsPaused(false);
    startKeepAlive();
  }, [isPaused, startKeepAlive]);

  const stop = useCallback(() => {
    if (!supported) return;
    isSpeaking.current = false;
    pendingAutoPlay.current = false;
    speechSynthesis.cancel();
    setIsPlaying(false);
    setIsPaused(false);
    setCurrentParagraph(0);
    stopKeepAlive();
  }, []);

  const skipForward = useCallback(() => {
    if (!supported || !isSpeaking.current) return;
    const next = speakingIdx.current + 1;
    speechSynthesis.cancel();

    if (next >= paragraphTexts.current.length) {
      if (chapterIndexRef.current < totalChaptersRef.current - 1) {
        pendingAutoPlay.current = true;
        onChapterAdvanceRef.current();
      } else {
        isSpeaking.current = false;
        setIsPlaying(false);
        setIsPaused(false);
        stopKeepAlive();
      }
      return;
    }

    isSpeaking.current = true;
    setIsPlaying(true);
    setIsPaused(false);
    speakParagraph(next);
  }, [speakParagraph]);

  const skipBackward = useCallback(() => {
    if (!supported || !isSpeaking.current) return;
    const prev = Math.max(0, speakingIdx.current - 1);
    speechSynthesis.cancel();
    isSpeaking.current = true;
    setIsPlaying(true);
    setIsPaused(false);
    speakParagraph(prev);
  }, [speakParagraph]);

  // Auto-play after chapter advance
  useEffect(() => {
    if (!pendingAutoPlay.current || !contentLoaded) return;
    pendingAutoPlay.current = false;
    play(0);
  }, [contentLoaded, chapterIndex, play]);

  // Cleanup on unmount or chapter change
  useEffect(() => {
    return () => {
      if (supported) {
        isSpeaking.current = false;
        speechSynthesis.cancel();
        stopKeepAlive();
      }
    };
  }, [chapterIndex]);

  return {
    isSupported: supported,
    isPlaying,
    isPaused,
    currentParagraph,
    availableVoices,
    play,
    pause,
    resume,
    stop,
    skipForward,
    skipBackward,
  };
}

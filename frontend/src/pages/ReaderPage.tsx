import {
  ArrowLeft,
  ChevronLeft,
  ChevronRight,
  Settings,
  Volume2,
  X,
} from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";
import { Link, useNavigate, useParams, useSearchParams } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";

import { clearReadingPosition, getChapterContent, getFic, getReadingPosition, saveReadingPosition } from "../api/fics";
import { getChapterAudioCache } from "../api/audio";
import { AudioGenerationBar } from "../components/reader/AudioGenerationBar";
import { DialogueAttributionPanel } from "../components/reader/DialogueAttributionPanel";
import { TTSControls } from "../components/reader/TTSControls";
import { TTSModeModal } from "../components/reader/TTSModeModal";
import { useReadingPosition } from "../hooks/useReadingPosition";
import {
  FONT_FAMILY_CLASSES,
  FONT_SIZE_CLASSES,
  LINE_SPACING_CLASSES,
  THEME_CLASSES,
  WIDTH_CLASSES,
  useReaderSettings,
} from "../hooks/useReaderSettings";
import { useTTS } from "../hooks/useTTS";
import { useServerTTS } from "../hooks/useServerTTS";

export function ReaderPage() {
  const { ficId } = useParams<{ ficId: string }>();
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();
  const contentRef = useRef<HTMLDivElement>(null);
  const [showSettings, setShowSettings] = useState(false);
  const { settings, updateSetting } = useReaderSettings();

  const { data: fic } = useQuery({
    queryKey: ["fic", ficId],
    queryFn: () => getFic(Number(ficId)),
    enabled: !!ficId,
  });

  const { data: savedPosition, isLoading: loadingPosition } = useQuery({
    queryKey: ["reading-position", ficId],
    queryFn: () => getReadingPosition(Number(ficId)),
    enabled: !!ficId,
    staleTime: 0,
    gcTime: 0,
  });

  const chapterParam = searchParams.get("chapter");
  const initialChapter = chapterParam ? Number(chapterParam) : null;

  const [currentChapterIdx, setCurrentChapterIdx] = useState<number | null>(null);
  const [initialised, setInitialised] = useState(false);

  useEffect(() => {
    if (initialised) return;
    if (!fic) return;

    if (initialChapter !== null) {
      const idx = fic.chapters.findIndex(
        (c) => c.chapter_number === initialChapter
      );
      setCurrentChapterIdx(idx >= 0 ? idx : 0);
      setInitialised(true);
    } else if (!loadingPosition) {
      if (savedPosition?.chapter_index != null) {
        setCurrentChapterIdx(savedPosition.chapter_index);
      } else {
        setCurrentChapterIdx(0);
      }
      setInitialised(true);
    }
  }, [fic, savedPosition, loadingPosition, initialChapter, initialised]);

  const currentChapter =
    fic && currentChapterIdx !== null ? fic.chapters[currentChapterIdx] : null;

  const nextChapter =
    fic && currentChapterIdx !== null && currentChapterIdx + 1 < fic.chapters.length
      ? fic.chapters[currentChapterIdx + 1]
      : null;

  const { data: chapterContent, isLoading: loadingContent } = useQuery({
    queryKey: ["chapter-content", ficId, currentChapter?.id],
    queryFn: () =>
      getChapterContent(Number(ficId), currentChapter!.id),
    enabled: !!ficId && !!currentChapter,
  });

  const isLastChapter = fic
    ? currentChapterIdx === fic.chapters.length - 1
    : false;

  const handleFinished = useCallback(() => {
    clearReadingPosition(Number(ficId)).catch(() => {});
  }, [ficId]);

  useReadingPosition({
    ficId: Number(ficId),
    chapterIndex: currentChapterIdx ?? 0,
    contentRef,
    enabled: currentChapterIdx !== null,
    contentLoaded: !!chapterContent && !loadingContent,
    isLastChapter,
    onFinished: handleFinished,
  });

  const [ttsActive, setTtsActive] = useState(false);
  const [ttsMode, setTtsMode] = useState<"browser" | "server" | null>(
    settings.ttsMode,
  );
  const [showTtsModeModal, setShowTtsModeModal] = useState(false);
  const [isCached, setIsCached] = useState(false);
  const [isGenderedCached, setIsGenderedCached] = useState(false);
  const [isCharacterCached, setIsCharacterCached] = useState(false);
  const [showAttributionPanel, setShowAttributionPanel] = useState(false);

  useEffect(() => {
    if (!currentChapter) return;
    setIsCached(false);
    setIsGenderedCached(false);
    setIsCharacterCached(false);
    getChapterAudioCache(Number(ficId), currentChapter.id, "basic")
      .then((cache) => setIsCached(cache.cached))
      .catch(() => setIsCached(false));
    getChapterAudioCache(Number(ficId), currentChapter.id, "gendered")
      .then((cache) => setIsGenderedCached(cache.cached))
      .catch(() => setIsGenderedCached(false));
    getChapterAudioCache(Number(ficId), currentChapter.id, "character")
      .then((cache) => setIsCharacterCached(cache.cached))
      .catch(() => setIsCharacterCached(false));
  }, [ficId, currentChapter?.id]);

  useEffect(() => {
    if (!showTtsModeModal || !currentChapter) return;
    getChapterAudioCache(Number(ficId), currentChapter.id, "basic")
      .then((cache) => setIsCached(cache.cached))
      .catch(() => setIsCached(false));
    getChapterAudioCache(Number(ficId), currentChapter.id, "gendered")
      .then((cache) => setIsGenderedCached(cache.cached))
      .catch(() => setIsGenderedCached(false));
    getChapterAudioCache(Number(ficId), currentChapter.id, "character")
      .then((cache) => setIsCharacterCached(cache.cached))
      .catch(() => setIsCharacterCached(false));
  }, [showTtsModeModal, ficId, currentChapter?.id]);

  const handleChapterAdvance = useCallback(() => {
    setCurrentChapterIdx((prev) => {
      const next = (prev ?? 0) + 1;
      if (next < (fic?.chapters.length ?? 0)) {
        window.scrollTo(0, 0);
        return next;
      }
      return prev;
    });
  }, [fic?.chapters.length]);

  const handleParagraphChange = useCallback(
    (idx: number) => {
      saveReadingPosition(Number(ficId), {
        chapter_index: currentChapterIdx ?? 0,
        paragraph_index: idx,
        char_offset: 0,
      }).catch(() => {});
    },
    [ficId, currentChapterIdx],
  );

  const browserTts = useTTS({
    contentRef,
    contentLoaded: !!chapterContent && !loadingContent,
    chapterIndex: currentChapterIdx ?? 0,
    totalChapters: fic?.chapters.length ?? 0,
    voiceURI: settings.ttsVoiceURI,
    rate: settings.ttsRate,
    onChapterAdvance: handleChapterAdvance,
    onParagraphChange: handleParagraphChange,
  });

  const serverTts = useServerTTS({
    ficId: Number(ficId),
    chapterId: currentChapter?.id ?? null,
    nextChapterId: nextChapter?.id ?? null,
    contentRef,
    contentLoaded: !!chapterContent && !loadingContent,
    chapterIndex: currentChapterIdx ?? 0,
    totalChapters: fic?.chapters.length ?? 0,
    voiceShortName: settings.ttsEdgeVoice,
    rate: settings.ttsRate,
    audioType: settings.ttsAudioType,
    onChapterAdvance: handleChapterAdvance,
    onParagraphChange: handleParagraphChange,
  });

  const activeTts = ttsMode === "server" ? serverTts : browserTts;

  useEffect(() => {
    if (!chapterContent || !contentRef.current) return;

    const shouldResume =
      !chapterParam &&
      savedPosition?.chapter_index === currentChapterIdx &&
      savedPosition?.paragraph_index != null &&
      savedPosition.paragraph_index > 0;

    if (!shouldResume) {
      window.scrollTo(0, 0);
      return;
    }

    const tryScroll = () => {
      if (!contentRef.current) return;

      const paragraphs = contentRef.current.querySelectorAll("p");
      paragraphs.forEach((p, idx) => {
        p.setAttribute("data-paragraph-index", String(idx));
      });

      const target = contentRef.current.querySelector(
        `[data-paragraph-index="${savedPosition.paragraph_index}"]`
      );

      if (target) {
        target.scrollIntoView({ behavior: "smooth", block: "start" });
      }
    };

    setTimeout(tryScroll, 200);
  }, [chapterContent, currentChapterIdx, savedPosition, chapterParam]);

  useEffect(() => {
    if (!contentRef.current || !chapterContent) return;

    const separatorPattern = /^[\s*~\-=_·•—–#+]{1,10}$/;

    contentRef.current.querySelectorAll("p").forEach((p) => {
      const text = p.textContent?.trim() ?? "";

      if (text && separatorPattern.test(text)) {
        p.style.textAlign = "center";
      }
    });
  }, [chapterContent]);

  const goToChapter = useCallback(
    (idx: number) => {
      if (activeTts.isPlaying || activeTts.isPaused) activeTts.stop();
      setCurrentChapterIdx(idx);
      window.scrollTo(0, 0);
    },
    [activeTts]
  );

  const getSavedParagraph = useCallback(() => {
    if (
      savedPosition?.chapter_index === currentChapterIdx &&
      savedPosition?.paragraph_index != null &&
      savedPosition.paragraph_index > 0
    ) {
      return savedPosition.paragraph_index;
    }

    return undefined;
  }, [savedPosition, currentChapterIdx]);

  const handleVolumeClick = useCallback(() => {
    if (ttsActive) {
      activeTts.stop();
      setTtsActive(false);
      return;
    }

    const resumeFrom = getSavedParagraph();

    if (ttsMode !== null) {
      setTtsActive(true);

      if (ttsMode === "browser") {
        browserTts.play(resumeFrom);
      } else if (ttsMode === "server") {
        const cached = settings.ttsAudioType === "character" ? isCharacterCached : settings.ttsAudioType === "gendered" ? isGenderedCached : isCached;
        if (cached) {
          serverTts.play(resumeFrom);
        } else {
          serverTts.generateAudio();
        }
      }
    } else {
      setShowTtsModeModal(true);
    }
  }, [ttsActive, ttsMode, activeTts, browserTts, serverTts, getSavedParagraph, settings.ttsAudioType, isCached, isGenderedCached, isCharacterCached]);

  const handleSelectBrowser = useCallback(() => {
    setTtsMode("browser");
    setShowTtsModeModal(false);
    setTtsActive(true);
    browserTts.play(getSavedParagraph());
  }, [browserTts, getSavedParagraph]);

  const handleSelectServer = useCallback(
    (remember: boolean) => {
      setTtsMode("server");
      setShowTtsModeModal(false);
      setTtsActive(true);

      if (remember) {
        updateSetting("ttsMode", "server");
      }

      if (isCached) {
        serverTts.play(getSavedParagraph());
      } else {
        serverTts.generateAudio();
      }
    },
    [serverTts, updateSetting, isCached, getSavedParagraph],
  );

  const handleRegenerateServer = useCallback(
    async (remember: boolean) => {
      updateSetting("ttsAudioType", "basic");
      setTtsMode("server");
      setShowTtsModeModal(false);
      setTtsActive(true);

      if (remember) updateSetting("ttsMode", "server");

      if (currentChapter) {
        const { deleteChapterAudio } = await import("../api/audio");
        await deleteChapterAudio(Number(ficId), currentChapter.id, "basic").catch(() => {});
        setIsCached(false);
      }

      serverTts.generateAudio("basic");
    },
    [serverTts, updateSetting, ficId, currentChapter],
  );

  const handleSelectGendered = useCallback(
    async (remember: boolean) => {
      updateSetting("ttsAudioType", "gendered");
      setTtsMode("server");
      setShowTtsModeModal(false);
      setTtsActive(true);

      if (remember) {
        updateSetting("ttsMode", "server");
      }

      const { updateVoiceConfig } = await import("../api/dialogue");
      await updateVoiceConfig({
        narrator_voice: settings.ttsGenderedNarrator,
        male_voice: settings.ttsGenderedMale,
        female_voice: settings.ttsGenderedFemale,
      }).catch(() => {});

      if (isGenderedCached) {
        serverTts.play(getSavedParagraph());
      } else {
        serverTts.generateAudio("gendered");
      }
    },
    [serverTts, updateSetting, getSavedParagraph, isGenderedCached, settings.ttsGenderedNarrator, settings.ttsGenderedMale, settings.ttsGenderedFemale],
  );

  const handleRegenerateGendered = useCallback(
    async (remember: boolean) => {
      updateSetting("ttsAudioType", "gendered");
      setTtsMode("server");
      setShowTtsModeModal(false);
      setTtsActive(true);

      if (remember) updateSetting("ttsMode", "server");

      const { updateVoiceConfig } = await import("../api/dialogue");
      await updateVoiceConfig({
        narrator_voice: settings.ttsGenderedNarrator,
        male_voice: settings.ttsGenderedMale,
        female_voice: settings.ttsGenderedFemale,
      }).catch(() => {});

      if (currentChapter) {
        const { deleteChapterAudio } = await import("../api/audio");
        await deleteChapterAudio(Number(ficId), currentChapter.id, "gendered").catch(() => {});
        setIsGenderedCached(false);
      }

      serverTts.generateAudio("gendered");
    },
    [serverTts, updateSetting, ficId, currentChapter, settings.ttsGenderedNarrator, settings.ttsGenderedMale, settings.ttsGenderedFemale],
  );

  const handleSelectCharacter = useCallback(
    (remember: boolean) => {
      updateSetting("ttsAudioType", "character");
      setTtsMode("server");
      setShowTtsModeModal(false);
      setTtsActive(true);

      if (remember) {
        updateSetting("ttsMode", "server");
      }

      if (isCharacterCached) {
        serverTts.play(getSavedParagraph());
      } else {
        serverTts.generateAudio("character");
      }
    },
    [serverTts, updateSetting, getSavedParagraph, isCharacterCached],
  );

  const handleRegenerateCharacter = useCallback(
    async (remember: boolean) => {
      updateSetting("ttsAudioType", "character");
      setTtsMode("server");
      setShowTtsModeModal(false);
      setTtsActive(true);

      if (remember) {
        updateSetting("ttsMode", "server");
      }

      if (currentChapter) {
        const { deleteChapterAudio } = await import("../api/audio");
        await deleteChapterAudio(Number(ficId), currentChapter.id, "character").catch(() => {});
        setIsCharacterCached(false);
      }

      serverTts.generateAudio("character");
    },
    [serverTts, updateSetting, ficId, currentChapter],
  );

  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if (!fic || currentChapterIdx === null) return;

      if (ttsActive && e.key === " " && !e.shiftKey) {
        e.preventDefault();
        if (activeTts.isPlaying) activeTts.pause();
        else if (activeTts.isPaused) activeTts.resume();
        else activeTts.play();
        return;
      }

      if (ttsActive && e.shiftKey && e.key === "ArrowLeft") {
        activeTts.skipBackward();
        return;
      }

      if (ttsActive && e.shiftKey && e.key === "ArrowRight") {
        activeTts.skipForward();
        return;
      }

      if (e.key === "ArrowLeft" && currentChapterIdx > 0) {
        goToChapter(currentChapterIdx - 1);
      } else if (
        e.key === "ArrowRight" &&
        currentChapterIdx < fic.chapters.length - 1
      ) {
        goToChapter(currentChapterIdx + 1);
      } else if (e.key === "Escape") {
        navigate(`/library/${ficId}`);
      }
    };

    window.addEventListener("keydown", handleKeyDown);

    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [fic, currentChapterIdx, ficId, navigate, goToChapter, ttsActive, activeTts]);

  useEffect(() => {
    if (!contentRef.current) return;
    if (ttsMode === "server") return;

    const paragraphs = contentRef.current.querySelectorAll("p");

    paragraphs.forEach((p) => p.classList.remove("tts-speaking"));

    if ((browserTts.isPlaying || browserTts.isPaused) && paragraphs[browserTts.currentParagraph]) {
      paragraphs[browserTts.currentParagraph].classList.add("tts-speaking");
      paragraphs[browserTts.currentParagraph].scrollIntoView({
        behavior: "smooth",
        block: "center",
      });
    }

    return () => {
      paragraphs.forEach((p) => p.classList.remove("tts-speaking"));
    };
  }, [browserTts.currentParagraph, browserTts.isPlaying, browserTts.isPaused, ttsMode]);

  if (!fic || currentChapterIdx === null) {
    return (
      <div className="min-h-screen bg-gray-900 flex items-center justify-center">
        <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-indigo-600" />
      </div>
    );
  }

  const hasPrev = currentChapterIdx > 0;
  const hasNext = currentChapterIdx < fic.chapters.length - 1;

  const ChapterNav = () => (
    <div className="flex items-center justify-between py-4">
      <button
        onClick={() => hasPrev && goToChapter(currentChapterIdx - 1)}
        disabled={!hasPrev}
        className="flex items-center gap-1 px-3 py-2 text-sm rounded-lg border border-gray-300 dark:border-gray-600 bg-white dark:bg-gray-800 text-gray-700 dark:text-gray-300 hover:bg-gray-50 dark:hover:bg-gray-700 disabled:opacity-30 disabled:cursor-not-allowed transition-colors"
      >
        <ChevronLeft className="h-4 w-4" />
        Previous
      </button>
      <select
        value={currentChapterIdx}
        onChange={(e) => goToChapter(Number(e.target.value))}
        className="rounded-lg border border-gray-300 dark:border-gray-600 bg-white dark:bg-gray-800 text-gray-900 dark:text-gray-100 px-3 py-2 text-sm max-w-[200px]"
      >
        {fic.chapters.map((ch, idx) => (
          <option key={ch.id} value={idx}>
            {ch.title || `Chapter ${ch.chapter_number}`}
          </option>
        ))}
      </select>
      <button
        onClick={() => hasNext && goToChapter(currentChapterIdx + 1)}
        disabled={!hasNext}
        className="flex items-center gap-1 px-3 py-2 text-sm rounded-lg border border-gray-300 dark:border-gray-600 bg-white dark:bg-gray-800 text-gray-700 dark:text-gray-300 hover:bg-gray-50 dark:hover:bg-gray-700 disabled:opacity-30 disabled:cursor-not-allowed transition-colors"
      >
        Next
        <ChevronRight className="h-4 w-4" />
      </button>
    </div>
  );

  return (
    <div className={`min-h-screen ${THEME_CLASSES[settings.theme]}`}>
      <div className="sticky top-0 z-10 border-b border-gray-200 dark:border-gray-700 bg-inherit">
        <div className={`mx-auto px-4 ${WIDTH_CLASSES[settings.width]}`}>
          <div className="flex items-center justify-between h-12">
            <Link
              to={`/library/${ficId}`}
              className="flex items-center gap-2 text-sm text-gray-500 hover:text-gray-700 dark:hover:text-gray-300"
            >
              <ArrowLeft className="h-4 w-4" />
              Back
            </Link>
            <span className="text-sm font-medium truncate mx-4 max-w-[50%]">
              {fic.title}
            </span>
            <div className="flex items-center gap-1">
              <button
                onClick={handleVolumeClick}
                className={`p-1.5 rounded transition-colors ${
                  ttsActive
                    ? "text-indigo-500 hover:text-indigo-400"
                    : "text-gray-500 hover:text-gray-700 dark:hover:text-gray-300"
                }`}
                title="Text-to-Speech"
              >
                <Volume2 className="h-4 w-4" />
              </button>
              <button
                onClick={() => setShowSettings(!showSettings)}
                className="p-1.5 rounded text-gray-500 hover:text-gray-700 dark:hover:text-gray-300"
              >
                <Settings className="h-4 w-4" />
              </button>
            </div>
          </div>
        </div>
      </div>

      {ttsActive && ttsMode === "server" && (
        <AudioGenerationBar
          status={serverTts.generationStatus}
          progress={serverTts.generationProgress}
          errorMessage={serverTts.errorMessage}
        />
      )}

      {showSettings && (
        <div className="border-b border-gray-200 dark:border-gray-700 bg-inherit">
          <div className={`mx-auto px-4 py-4 ${WIDTH_CLASSES[settings.width]}`}>
            <div className="flex items-center justify-between mb-3">
              <span className="text-sm font-medium">Reader Settings</span>
              <button onClick={() => setShowSettings(false)}>
                <X className="h-4 w-4 text-gray-400" />
              </button>
            </div>
            <div className="grid grid-cols-2 sm:grid-cols-5 gap-3">
              <SettingGroup label="Font Size">
                {(["small", "medium", "large", "xlarge"] as const).map((v) => (
                  <SettingBtn
                    key={v}
                    active={settings.fontSize === v}
                    onClick={() => updateSetting("fontSize", v)}
                  >
                    {v === "xlarge" ? "XL" : v.charAt(0).toUpperCase() + v.slice(1)}
                  </SettingBtn>
                ))}
              </SettingGroup>
              <SettingGroup label="Font">
                {(["serif", "sans", "mono", "dyslexic"] as const).map((v) => (
                  <SettingBtn
                    key={v}
                    active={settings.fontFamily === v}
                    onClick={() => updateSetting("fontFamily", v)}
                  >
                    {v.charAt(0).toUpperCase() + v.slice(1)}
                  </SettingBtn>
                ))}
              </SettingGroup>
              <SettingGroup label="Spacing">
                {(["compact", "normal", "relaxed"] as const).map((v) => (
                  <SettingBtn
                    key={v}
                    active={settings.lineSpacing === v}
                    onClick={() => updateSetting("lineSpacing", v)}
                  >
                    {v.charAt(0).toUpperCase() + v.slice(1)}
                  </SettingBtn>
                ))}
              </SettingGroup>
              <SettingGroup label="Theme">
                {(["light", "dark", "sepia", "dyslexia"] as const).map((v) => (
                  <SettingBtn
                    key={v}
                    active={settings.theme === v}
                    onClick={() => updateSetting("theme", v)}
                  >
                    {v.charAt(0).toUpperCase() + v.slice(1)}
                  </SettingBtn>
                ))}
              </SettingGroup>
              <SettingGroup label="Width">
                {(["narrow", "medium", "wide"] as const).map((v) => (
                  <SettingBtn
                    key={v}
                    active={settings.width === v}
                    onClick={() => updateSetting("width", v)}
                  >
                    {v.charAt(0).toUpperCase() + v.slice(1)}
                  </SettingBtn>
                ))}
              </SettingGroup>
            </div>
          </div>
        </div>
      )}

      <div className={`mx-auto px-4 ${WIDTH_CLASSES[settings.width]}`}>
        <ChapterNav />

        {loadingContent ? (
          <div className="min-h-screen" />
        ) : (
          <>
            {chapterContent?.chapter_summary && (
              <div className="mb-4 border-l-4 border-amber-400 dark:border-amber-500 bg-amber-50 dark:bg-amber-950/30 rounded-r-lg px-4 py-3">
                <p className="text-xs font-semibold uppercase tracking-wide text-amber-600 dark:text-amber-400 mb-2">
                  Chapter Summary
                </p>
                <div
                  className={`prose dark:prose-invert prose-sm max-w-none text-gray-700 dark:text-gray-300 ${FONT_FAMILY_CLASSES[settings.fontFamily]}`}
                  dangerouslySetInnerHTML={{ __html: chapterContent.chapter_summary }}
                />
              </div>
            )}
            {chapterContent?.author_note && (
              <div className="mb-6 border-l-4 border-indigo-400 dark:border-indigo-500 bg-indigo-50 dark:bg-indigo-950/30 rounded-r-lg px-4 py-3">
                <p className="text-xs font-semibold uppercase tracking-wide text-indigo-600 dark:text-indigo-400 mb-2">
                  Author's Note
                </p>
                <div
                  className={`prose dark:prose-invert prose-sm max-w-none text-gray-700 dark:text-gray-300 ${FONT_FAMILY_CLASSES[settings.fontFamily]}`}
                  dangerouslySetInnerHTML={{ __html: chapterContent.author_note }}
                />
              </div>
            )}
            <div
              ref={contentRef}
              className={`reader-content max-w-none pb-12 ${FONT_SIZE_CLASSES[settings.fontSize]} ${FONT_FAMILY_CLASSES[settings.fontFamily]} ${LINE_SPACING_CLASSES[settings.lineSpacing]}`}
              dangerouslySetInnerHTML={{
                __html: (chapterContent?.content || "")
                  .replace(/<h[1-6][^>]*class="fff_chapter_title"[^>]*>[\s\S]*?<\/h[1-6]>/gi, ""),
              }}
            />
            {chapterContent?.author_note_end && (
              <div className="mt-8 mb-6 border-l-4 border-indigo-400 dark:border-indigo-500 bg-indigo-50 dark:bg-indigo-950/30 rounded-r-lg px-4 py-3">
                <p className="text-xs font-semibold uppercase tracking-wide text-indigo-600 dark:text-indigo-400 mb-2">
                  End Notes
                </p>
                <div
                  className={`prose dark:prose-invert prose-sm max-w-none text-gray-700 dark:text-gray-300 ${FONT_FAMILY_CLASSES[settings.fontFamily]}`}
                  dangerouslySetInnerHTML={{ __html: chapterContent.author_note_end }}
                />
              </div>
            )}
            <ChapterNav />
          </>
        )}

        <div className="pb-12" />
      </div>

      {ttsActive && (
        <TTSControls
          tts={activeTts}
          voiceURI={settings.ttsVoiceURI}
          rate={settings.ttsRate}
          onVoiceChange={(uri) => updateSetting("ttsVoiceURI", uri)}
          onRateChange={(r) => updateSetting("ttsRate", r)}
          onClose={() => {
            activeTts.stop();
            setTtsActive(false);
          }}
          mode={ttsMode ?? "browser"}
          audioType={settings.ttsAudioType}
          edgeVoice={settings.ttsEdgeVoice}
          onEdgeVoiceChange={(v) => updateSetting("ttsEdgeVoice", v)}
          onSwitchMode={() => {
            activeTts.stop();
            setTtsActive(false);
            setTtsMode(null);
            updateSetting("ttsMode", null);
            setShowTtsModeModal(true);
          }}
          onOpenAttributions={() => setShowAttributionPanel(true)}
        />
      )}

      {showTtsModeModal && (
        <TTSModeModal
          isCached={isCached}
          isGenderedCached={isGenderedCached}
          isCharacterCached={isCharacterCached}
          edgeVoice={settings.ttsEdgeVoice}
          onEdgeVoiceChange={(v) => updateSetting("ttsEdgeVoice", v)}
          onSelectBrowser={handleSelectBrowser}
          onSelectServer={(remember) => {
            updateSetting("ttsAudioType", "basic");
            handleSelectServer(remember);
          }}
          onRegenerateServer={handleRegenerateServer}
          onSelectGendered={handleSelectGendered}
          onRegenerateGendered={handleRegenerateGendered}
          onSelectCharacter={handleSelectCharacter}
          onRegenerateCharacter={handleRegenerateCharacter}
          onClose={() => setShowTtsModeModal(false)}
          genderedNarrator={settings.ttsGenderedNarrator}
          genderedMale={settings.ttsGenderedMale}
          genderedFemale={settings.ttsGenderedFemale}
          onGenderedNarratorChange={(v) => updateSetting("ttsGenderedNarrator", v)}
          onGenderedMaleChange={(v) => updateSetting("ttsGenderedMale", v)}
          onGenderedFemaleChange={(v) => updateSetting("ttsGenderedFemale", v)}
          ficId={Number(ficId)}
          chapterId={currentChapter?.id ?? null}
        />
      )}

      {showAttributionPanel && currentChapter && (
        <DialogueAttributionPanel
          chapterId={currentChapter.id}
          chapterTitle={currentChapter.title}
          ficId={Number(ficId)}
          paragraphs={
            contentRef.current
              ? Array.from(contentRef.current.querySelectorAll("p")).map(
                  (p) => p.textContent?.trim() ?? "",
                )
              : []
          }
          onClose={() => setShowAttributionPanel(false)}
          onAttributionsChanged={() => {
            setIsGenderedCached(false);
            setIsCharacterCached(false);
          }}
        />
      )}
    </div>
  );
}

function SettingGroup({
  label,
  children,
}: {
  label: string;
  children: React.ReactNode;
}) {
  return (
    <div>
      <p className="text-xs text-gray-400 mb-1">{label}</p>
      <div className="flex flex-wrap gap-1">{children}</div>
    </div>
  );
}

function SettingBtn({
  active,
  onClick,
  children,
}: {
  active: boolean;
  onClick: () => void;
  children: React.ReactNode;
}) {
  return (
    <button
      onClick={onClick}
      className={`px-2 py-1 text-xs rounded ${
        active
          ? "bg-indigo-600 text-white"
          : "bg-gray-100 dark:bg-gray-700 text-gray-700 dark:text-gray-300 hover:bg-gray-200 dark:hover:bg-gray-600"
      } transition-colors`}
    >
      {children}
    </button>
  );
}

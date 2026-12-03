import { useEffect, useRef } from "react";

import { saveReadingPosition } from "../api/fics";

interface UseReadingPositionOptions {
  ficId: number;
  chapterIndex: number;
  contentRef: React.RefObject<HTMLDivElement | null>;
  enabled: boolean;
  contentLoaded: boolean;
  isLastChapter: boolean;
  onFinished?: () => void;
}

export function useReadingPosition({
  ficId,
  chapterIndex,
  contentRef,
  enabled,
  contentLoaded,
  isLastChapter,
  onFinished,
}: UseReadingPositionOptions) {
  const state = useRef({
    paragraph: 0,
    chapter: chapterIndex,
    ficId: ficId,
    dirty: false,
    lastSaved: "",
    finished: false,
  });

  state.current.chapter = chapterIndex;
  state.current.ficId = ficId;

  const save = () => {
    if (!state.current.dirty || state.current.finished) return;

    const key = `${state.current.chapter}-${state.current.paragraph}`;
    if (key === state.current.lastSaved) return;
    state.current.lastSaved = key;

    saveReadingPosition(state.current.ficId, {
      chapter_index: state.current.chapter,
      paragraph_index: state.current.paragraph,
      char_offset: 0,
    }).catch(() => {});
  };

  useEffect(() => {
    if (!enabled || !contentLoaded || !contentRef.current) return;

    const container = contentRef.current;
    const paragraphs = container.querySelectorAll("p");
    if (paragraphs.length === 0) return;

    state.current.paragraph = 0;
    state.current.dirty = false;
    state.current.finished = false;

    const totalParagraphs = paragraphs.length;

    paragraphs.forEach((p, idx) => {
      p.setAttribute("data-paragraph-index", String(idx));
    });

    let timer: ReturnType<typeof setTimeout> | null = null;

    const scheduleSave = () => {
      if (timer) clearTimeout(timer);
      timer = setTimeout(save, 5_000);
    };

    const observer = new IntersectionObserver(
      (entries) => {
        for (const entry of entries) {
          if (entry.isIntersecting) {
            const idx = Number(
              (entry.target as HTMLElement).dataset.paragraphIndex
            );
            if (!isNaN(idx)) {
              state.current.paragraph = idx;
              state.current.dirty = true;
              scheduleSave();
            }
          }
        }
      },
      { rootMargin: "-20% 0px -70% 0px", threshold: 0 }
    );

    paragraphs.forEach((p) => observer.observe(p));

    let endObserver: IntersectionObserver | null = null;

    if (isLastChapter && totalParagraphs > 0) {
      endObserver = new IntersectionObserver(
        (entries) => {
          for (const entry of entries) {
            if (entry.isIntersecting && !state.current.finished) {
              state.current.finished = true;
              onFinished?.();
            }
          }
        },
        { threshold: 0.5 }
      );

      const lastParagraph = paragraphs[totalParagraphs - 1];
      if (lastParagraph) endObserver.observe(lastParagraph);
    }

    const onHide = () => {
      if (document.visibilityState === "hidden") save();
    };
    const onUnload = () => save();

    document.addEventListener("visibilitychange", onHide);
    window.addEventListener("beforeunload", onUnload);

    return () => {
      observer.disconnect();
      endObserver?.disconnect();
      document.removeEventListener("visibilitychange", onHide);
      window.removeEventListener("beforeunload", onUnload);
      if (timer) clearTimeout(timer);
      save();
    };
  }, [enabled, contentLoaded, chapterIndex, contentRef, isLastChapter, onFinished]);
}

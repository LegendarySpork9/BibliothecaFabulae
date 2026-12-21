import { useCallback, useState } from "react";

export interface ReaderSettings {
  fontSize: "small" | "medium" | "large" | "xlarge";
  fontFamily: "serif" | "sans" | "mono" | "dyslexic";
  lineSpacing: "compact" | "normal" | "relaxed";
  theme: "light" | "dark" | "sepia" | "dyslexia";
  width: "narrow" | "medium" | "wide";
  ttsVoiceURI: string | null;
  ttsRate: number;
  ttsMode: "browser" | "server" | null;
  ttsEdgeVoice: string;
  ttsAudioType: "basic" | "gendered" | "character";
  ttsGenderedNarrator: string;
  ttsGenderedMale: string;
  ttsGenderedFemale: string;
}

const STORAGE_KEY = "reader-settings";

const DEFAULTS: ReaderSettings = {
  fontSize: "medium",
  fontFamily: "serif",
  lineSpacing: "normal",
  theme: "dark",
  width: "medium",
  ttsVoiceURI: null,
  ttsRate: 1.0,
  ttsMode: null,
  ttsEdgeVoice: "en-US-AriaNeural",
  ttsAudioType: "basic",
  ttsGenderedNarrator: "en-US-AriaNeural",
  ttsGenderedMale: "en-US-GuyNeural",
  ttsGenderedFemale: "en-US-JennyNeural",
};

function loadSettings(): ReaderSettings {
  try {
    const stored = localStorage.getItem(STORAGE_KEY);

    if (stored) {
      return { ...DEFAULTS, ...JSON.parse(stored) };
    }
  } catch {
    // ignore
  }

  return { ...DEFAULTS };
}

export function useReaderSettings() {
  const [settings, setSettings] = useState<ReaderSettings>(loadSettings);

  const updateSetting = useCallback(
    <K extends keyof ReaderSettings>(key: K, value: ReaderSettings[K]) => {
      setSettings((prev) => {
        const next = { ...prev, [key]: value };
        localStorage.setItem(STORAGE_KEY, JSON.stringify(next));

        return next;
      });
    },
    []
  );

  return { settings, updateSetting };
}

export const FONT_SIZE_CLASSES: Record<ReaderSettings["fontSize"], string> = {
  small: "text-sm",
  medium: "text-base",
  large: "text-lg",
  xlarge: "text-xl",
};

export const FONT_FAMILY_CLASSES: Record<ReaderSettings["fontFamily"], string> = {
  serif: "font-serif",
  sans: "font-sans",
  mono: "font-mono",
  dyslexic: "font-dyslexic",
};

export const LINE_SPACING_CLASSES: Record<ReaderSettings["lineSpacing"], string> = {
  compact: "leading-snug",
  normal: "leading-relaxed",
  relaxed: "leading-loose",
};

export const WIDTH_CLASSES: Record<ReaderSettings["width"], string> = {
  narrow: "max-w-2xl",
  medium: "max-w-4xl",
  wide: "max-w-6xl",
};

export const THEME_CLASSES: Record<ReaderSettings["theme"], string> = {
  light: "bg-white text-gray-900",
  dark: "bg-gray-900 text-gray-100",
  sepia: "bg-amber-50 text-amber-900",
  dyslexia: "bg-[#FFFBEB] text-[#1a1a2e]",
};

import { Loader2, X } from "lucide-react";
import { useContext, useState } from "react";
import { useMutation } from "@tanstack/react-query";

import { downloadPdf, type PdfExportOptions } from "../../api/fics";
import { ToastContext } from "../../contexts/ToastContext";

interface PrintExportModalProps {
  ficId: number;
  ficTitle: string;
  onClose: () => void;
}

const PAGE_SIZES = [
  { value: "a5", label: "A5" },
  { value: "6x9", label: '6×9"' },
  { value: "a4", label: "A4" },
  { value: "letter", label: "US Letter" },
] as const;

const FORMAT_DESCRIPTIONS: Record<string, string> = {
  a5: "Novel — book formatting with running headers",
  "6x9": "Novel — print-on-demand book formatting",
  a4: "Manuscript — double-spaced, wide margins",
  letter: "Document — formal single-spaced layout",
};

const FONT_SIZES = [9, 10, 11, 12, 13, 14] as const;

interface Preset {
  label: string;
  description: string;
  options: PdfExportOptions;
}

const PRESETS: Record<string, Preset> = {
  "a5-booklet": {
    label: "A5 Book",
    description: "Novel formatting for home print booklets",
    options: {
      page_size: "a5",
      margin_top_mm: 15,
      margin_bottom_mm: 15,
      margin_inner_mm: 20,
      margin_outer_mm: 12,
      font_family: "serif",
      font_size_pt: 10,
    },
  },
  "6x9-pod": {
    label: '6×9" Book',
    description: "Novel formatting for print-on-demand",
    options: {
      page_size: "6x9",
      margin_top_mm: 20,
      margin_bottom_mm: 20,
      margin_inner_mm: 25,
      margin_outer_mm: 15,
      font_family: "serif",
      font_size_pt: 11,
    },
  },
  "a4-manuscript": {
    label: "A4 Manuscript",
    description: "Double-spaced manuscript for easy reading",
    options: {
      page_size: "a4",
      margin_top_mm: 30,
      margin_bottom_mm: 30,
      margin_inner_mm: 30,
      margin_outer_mm: 30,
      font_family: "serif",
      font_size_pt: 12,
    },
  },
  "letter-document": {
    label: "Letter Document",
    description: "Formal document layout",
    options: {
      page_size: "letter",
      margin_top_mm: 25,
      margin_bottom_mm: 25,
      margin_inner_mm: 25,
      margin_outer_mm: 25,
      font_family: "sans-serif",
      font_size_pt: 11,
    },
  },
};

export function PrintExportModal({ ficId, ficTitle, onClose }: PrintExportModalProps) {
  const { showToast } = useContext(ToastContext);
  const [activePreset, setActivePreset] = useState("a5-booklet");
  const [options, setOptions] = useState<PdfExportOptions>({
    ...PRESETS["a5-booklet"].options,
  });

  const mutation = useMutation({
    mutationFn: () => downloadPdf(ficId, options, ficTitle),
    onSuccess: () => {
      showToast("PDF downloaded", "success");
      onClose();
    },
    onError: () => {
      showToast("PDF generation failed", "error");
    },
  });

  const applyPreset = (key: string) => {
    setActivePreset(key);
    setOptions({ ...PRESETS[key].options });
  };

  const updateOption = <K extends keyof PdfExportOptions>(
    key: K,
    value: PdfExportOptions[K],
  ) => {
    setActivePreset("");
    setOptions((prev) => ({ ...prev, [key]: value }));
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50">
      <div className="bg-white dark:bg-gray-800 rounded-lg shadow-xl w-full max-w-lg mx-4">
        <div className="flex items-center justify-between px-6 py-4 border-b border-gray-200 dark:border-gray-700">
          <h3 className="text-lg font-semibold text-gray-900 dark:text-gray-100">
            Export as PDF
          </h3>
          <button
            onClick={onClose}
            disabled={mutation.isPending}
            className="p-1 rounded text-gray-400 hover:text-gray-600 dark:hover:text-gray-300 disabled:opacity-50"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <div className="px-6 py-4 space-y-5 max-h-[70vh] overflow-y-auto">
          <div>
            <p className="text-xs font-semibold uppercase tracking-wider text-gray-400 dark:text-gray-500 mb-2">
              Presets
            </p>
            <div className="flex flex-wrap gap-2">
              {Object.entries(PRESETS).map(([key, preset]) => (
                <button
                  key={key}
                  onClick={() => applyPreset(key)}
                  className={`px-3 py-1.5 text-sm rounded-lg border transition-colors ${
                    activePreset === key
                      ? "border-indigo-500 bg-indigo-50 dark:bg-indigo-900/30 text-indigo-700 dark:text-indigo-300"
                      : "border-gray-300 dark:border-gray-600 text-gray-700 dark:text-gray-300 hover:bg-gray-50 dark:hover:bg-gray-700"
                  }`}
                >
                  {preset.label}
                </button>
              ))}
            </div>
          </div>

          <div>
            <p className="text-xs font-semibold uppercase tracking-wider text-gray-400 dark:text-gray-500 mb-2">
              Page Size
            </p>
            <div className="flex gap-2">
              {PAGE_SIZES.map((size) => (
                <button
                  key={size.value}
                  onClick={() => updateOption("page_size", size.value)}
                  className={`flex-1 px-3 py-2 text-sm rounded-lg border transition-colors ${
                    options.page_size === size.value
                      ? "border-indigo-500 bg-indigo-50 dark:bg-indigo-900/30 text-indigo-700 dark:text-indigo-300"
                      : "border-gray-300 dark:border-gray-600 text-gray-700 dark:text-gray-300 hover:bg-gray-50 dark:hover:bg-gray-700"
                  }`}
                >
                  {size.label}
                </button>
              ))}
            </div>
            {FORMAT_DESCRIPTIONS[options.page_size] && (
              <p className="mt-1.5 text-xs text-gray-500 dark:text-gray-400 italic">
                {FORMAT_DESCRIPTIONS[options.page_size]}
              </p>
            )}
          </div>

          <div>
            <p className="text-xs font-semibold uppercase tracking-wider text-gray-400 dark:text-gray-500 mb-2">
              Margins (mm)
            </p>
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="block text-sm text-gray-600 dark:text-gray-400 mb-1">
                  Top
                </label>
                <input
                  type="number"
                  min={5}
                  max={50}
                  value={options.margin_top_mm}
                  onChange={(e) => updateOption("margin_top_mm", Number(e.target.value))}
                  className="w-full rounded-lg border border-gray-300 dark:border-gray-600 bg-white dark:bg-gray-700 px-3 py-2 text-sm text-gray-900 dark:text-gray-100 focus:outline-none focus:ring-2 focus:ring-indigo-500"
                />
              </div>
              <div>
                <label className="block text-sm text-gray-600 dark:text-gray-400 mb-1">
                  Bottom
                </label>
                <input
                  type="number"
                  min={5}
                  max={50}
                  value={options.margin_bottom_mm}
                  onChange={(e) => updateOption("margin_bottom_mm", Number(e.target.value))}
                  className="w-full rounded-lg border border-gray-300 dark:border-gray-600 bg-white dark:bg-gray-700 px-3 py-2 text-sm text-gray-900 dark:text-gray-100 focus:outline-none focus:ring-2 focus:ring-indigo-500"
                />
              </div>
              <div>
                <label className="block text-sm text-gray-600 dark:text-gray-400 mb-1">
                  Inner (Gutter)
                </label>
                <input
                  type="number"
                  min={5}
                  max={50}
                  value={options.margin_inner_mm}
                  onChange={(e) => updateOption("margin_inner_mm", Number(e.target.value))}
                  className="w-full rounded-lg border border-gray-300 dark:border-gray-600 bg-white dark:bg-gray-700 px-3 py-2 text-sm text-gray-900 dark:text-gray-100 focus:outline-none focus:ring-2 focus:ring-indigo-500"
                />
              </div>
              <div>
                <label className="block text-sm text-gray-600 dark:text-gray-400 mb-1">
                  Outer
                </label>
                <input
                  type="number"
                  min={5}
                  max={50}
                  value={options.margin_outer_mm}
                  onChange={(e) => updateOption("margin_outer_mm", Number(e.target.value))}
                  className="w-full rounded-lg border border-gray-300 dark:border-gray-600 bg-white dark:bg-gray-700 px-3 py-2 text-sm text-gray-900 dark:text-gray-100 focus:outline-none focus:ring-2 focus:ring-indigo-500"
                />
              </div>
            </div>
          </div>

          <div>
            <p className="text-xs font-semibold uppercase tracking-wider text-gray-400 dark:text-gray-500 mb-2">
              Typography
            </p>
            <div className="flex gap-4">
              <div className="flex-1">
                <label className="block text-sm text-gray-600 dark:text-gray-400 mb-1">
                  Font
                </label>
                <div className="flex gap-2">
                  <button
                    onClick={() => updateOption("font_family", "serif")}
                    className={`flex-1 px-3 py-2 text-sm rounded-lg border transition-colors ${
                      options.font_family === "serif"
                        ? "border-indigo-500 bg-indigo-50 dark:bg-indigo-900/30 text-indigo-700 dark:text-indigo-300"
                        : "border-gray-300 dark:border-gray-600 text-gray-700 dark:text-gray-300 hover:bg-gray-50 dark:hover:bg-gray-700"
                    }`}
                    style={{ fontFamily: "serif" }}
                  >
                    Serif
                  </button>
                  <button
                    onClick={() => updateOption("font_family", "sans-serif")}
                    className={`flex-1 px-3 py-2 text-sm rounded-lg border transition-colors ${
                      options.font_family === "sans-serif"
                        ? "border-indigo-500 bg-indigo-50 dark:bg-indigo-900/30 text-indigo-700 dark:text-indigo-300"
                        : "border-gray-300 dark:border-gray-600 text-gray-700 dark:text-gray-300 hover:bg-gray-50 dark:hover:bg-gray-700"
                    }`}
                    style={{ fontFamily: "sans-serif" }}
                  >
                    Sans-serif
                  </button>
                </div>
              </div>
              <div>
                <label className="block text-sm text-gray-600 dark:text-gray-400 mb-1">
                  Size
                </label>
                <select
                  value={options.font_size_pt}
                  onChange={(e) => updateOption("font_size_pt", Number(e.target.value))}
                  className="rounded-lg border border-gray-300 dark:border-gray-600 bg-white dark:bg-gray-700 px-3 py-2 text-sm text-gray-900 dark:text-gray-100 focus:outline-none focus:ring-2 focus:ring-indigo-500"
                >
                  {FONT_SIZES.map((size) => (
                    <option key={size} value={size}>
                      {size}pt
                    </option>
                  ))}
                </select>
              </div>
            </div>
          </div>
        </div>

        <div className="px-6 py-4 border-t border-gray-200 dark:border-gray-700 flex justify-end gap-3">
          <button
            onClick={onClose}
            disabled={mutation.isPending}
            className="px-4 py-2 text-sm font-medium text-gray-700 dark:text-gray-300 bg-gray-100 dark:bg-gray-700 rounded-lg hover:bg-gray-200 dark:hover:bg-gray-600 disabled:opacity-50 transition-colors"
          >
            Cancel
          </button>
          <button
            onClick={() => mutation.mutate()}
            disabled={mutation.isPending}
            className="flex items-center gap-2 px-4 py-2 text-sm font-medium text-white bg-indigo-600 rounded-lg hover:bg-indigo-700 disabled:opacity-50 transition-colors"
          >
            {mutation.isPending ? (
              <>
                <Loader2 className="h-4 w-4 animate-spin" />
                Generating...
              </>
            ) : (
              "Generate PDF"
            )}
          </button>
        </div>
      </div>
    </div>
  );
}

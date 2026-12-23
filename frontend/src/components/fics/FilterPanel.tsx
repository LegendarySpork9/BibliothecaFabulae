import { Bookmark, ChevronDown, ChevronUp, Save, Sparkles, Trash2, X } from "lucide-react";
import { useContext, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { createCollection } from "../../api/collections";
import { getFilterOptions, type FilterOptions } from "../../api/fics";
import {
  createSavedFilter,
  deleteSavedFilter,
  getSavedFilters,
  type SavedFilter,
} from "../../api/savedFilters";
import { ToastContext } from "../../contexts/ToastContext";
import { SearchableMultiSelect } from "./SearchableMultiSelect";

export interface FilterState {
  text_search: string;
  source_site: string;
  author_ids: number[];
  fandom_ids: number[];
  relationship_ids: number[];
  character_ids: number[];
  tag_ids: number[];
  rating: string;
  warnings: string;
  categories: string;
  is_complete: string;
  is_source_available: string;
  reading_status: string;
  import_method: string;
  bookmark_rec: string;
}

export const EMPTY_FILTERS: FilterState = {
  text_search: "",
  source_site: "",
  author_ids: [],
  fandom_ids: [],
  relationship_ids: [],
  character_ids: [],
  tag_ids: [],
  rating: "",
  warnings: "",
  categories: "",
  is_complete: "",
  is_source_available: "",
  reading_status: "",
  import_method: "",
  bookmark_rec: "",
};

export function countActiveFilters(filters: FilterState): number {
  let count = 0;

  if (filters.text_search) count++;
  if (filters.source_site) count++;
  if (filters.author_ids.length) count++;
  if (filters.fandom_ids.length) count++;
  if (filters.relationship_ids.length) count++;
  if (filters.character_ids.length) count++;
  if (filters.tag_ids.length) count++;
  if (filters.rating) count++;
  if (filters.warnings) count++;
  if (filters.categories) count++;
  if (filters.is_complete) count++;
  if (filters.is_source_available) count++;
  if (filters.reading_status) count++;
  if (filters.import_method) count++;
  if (filters.bookmark_rec) count++;

  return count;
}

interface FilterPanelProps {
  filters: FilterState;
  onChange: (filters: FilterState) => void;
  onClose: () => void;
  onNavigate?: (path: string) => void;
}

function Section({
  title,
  children,
  defaultOpen = false,
}: {
  title: string;
  children: React.ReactNode;
  defaultOpen?: boolean;
}) {
  const [open, setOpen] = useState(defaultOpen);

  return (
    <div className="border-b border-gray-200 dark:border-gray-700 last:border-b-0">
      <button
        type="button"
        onClick={() => setOpen(!open)}
        className="w-full flex items-center justify-between py-2 text-sm font-medium text-gray-700 dark:text-gray-300"
      >
        {title}
        {open ? (
          <ChevronUp className="h-4 w-4" />
        ) : (
          <ChevronDown className="h-4 w-4" />
        )}
      </button>
      {open && <div className="pb-3">{children}</div>}
    </div>
  );
}

export function FilterPanel({ filters, onChange, onClose, onNavigate }: FilterPanelProps) {
  const { showToast } = useContext(ToastContext);
  const queryClient = useQueryClient();
  const [saveModalOpen, setSaveModalOpen] = useState(false);
  const [smartSaveModalOpen, setSmartSaveModalOpen] = useState(false);
  const [smartSaveName, setSmartSaveName] = useState("");
  const [loadModalOpen, setLoadModalOpen] = useState(false);
  const [saveName, setSaveName] = useState("");
  const [draft, setDraft] = useState<FilterState>({ ...filters });
  const [resetKey, setResetKey] = useState(0);

  const buildOptionsParams = () => {
    const p: Record<string, string | undefined> = {};

    if (filters.text_search) p.text_search = filters.text_search;
    if (filters.source_site) p.source_site = filters.source_site;
    if (filters.author_ids.length) p.author_ids = filters.author_ids.join(",");
    if (filters.fandom_ids.length) p.fandom_ids = filters.fandom_ids.join(",");
    if (filters.relationship_ids.length) p.relationship_ids = filters.relationship_ids.join(",");
    if (filters.character_ids.length) p.character_ids = filters.character_ids.join(",");
    if (filters.tag_ids.length) p.tag_ids = filters.tag_ids.join(",");
    if (filters.rating) p.rating = filters.rating;
    if (filters.is_complete) p.is_complete = filters.is_complete;
    if (filters.is_source_available) p.is_source_available = filters.is_source_available;
    if (filters.reading_status) p.reading_status = filters.reading_status;
    if (filters.import_method) p.import_method = filters.import_method;
    if (filters.bookmark_rec) p.bookmark_rec = filters.bookmark_rec;

    return Object.keys(p).length > 0 ? p : undefined;
  };

  const { data: options } = useQuery<FilterOptions>({
    queryKey: ["filter-options", filters],
    queryFn: () => getFilterOptions(buildOptionsParams()),
    staleTime: 30_000,
  });

  const { data: savedFilters = [] } = useQuery<SavedFilter[]>({
    queryKey: ["saved-filters"],
    queryFn: getSavedFilters,
  });

  const saveMutation = useMutation({
    mutationFn: () =>
      createSavedFilter(saveName.trim(), JSON.stringify(draft)),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["saved-filters"] });
      showToast("Filter saved", "success");
      setSaveModalOpen(false);
      setSaveName("");
    },
    onError: () => showToast("Failed to save filter", "error"),
  });

  const deleteSavedMutation = useMutation({
    mutationFn: (id: number) => deleteSavedFilter(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["saved-filters"] });
      showToast("Filter deleted", "success");
    },
    onError: () => showToast("Failed to delete filter", "error"),
  });

  const smartSaveMutation = useMutation({
    mutationFn: () =>
      createCollection(
        smartSaveName.trim(),
        undefined,
        "smart",
        JSON.stringify(draft)
      ),
    onSuccess: (col) => {
      queryClient.invalidateQueries({ queryKey: ["collections"] });
      showToast("Smart collection created", "success");
      setSmartSaveModalOpen(false);
      setSmartSaveName("");
      onNavigate?.(`/collections/${col.id}?from=/library/collections`);
    },
    onError: () => showToast("Failed to create smart collection", "error"),
  });


  const update = (partial: Partial<FilterState>) => {
    setDraft((prev) => ({ ...prev, ...partial }));
  };

  const applyFilters = () => {
    onChange({ ...draft });
  };

  const clearFilters = () => {
    const empty = { ...EMPTY_FILTERS };
    setDraft(empty);
    onChange(empty);
    setResetKey((k) => k + 1);
  };

  const loadFilter = (sf: SavedFilter) => {
    try {
      const data = JSON.parse(sf.filter_data) as FilterState;
      const loaded = { ...EMPTY_FILTERS, ...data };
      setDraft(loaded);
      onChange(loaded);
    } catch {
      showToast("Invalid filter data", "error");
    }
  };

  return (
    <div className="bg-white dark:bg-gray-800 border border-gray-200 dark:border-gray-700 rounded-lg p-4 space-y-1">
      <div className="flex items-center justify-between mb-2">
        <h3 className="text-sm font-semibold text-gray-900 dark:text-gray-100">
          Filters
        </h3>
        <div className="flex items-center gap-2">
          <button
            onClick={applyFilters}
            className="flex items-center gap-1 px-3 py-1.5 text-xs font-medium rounded-lg bg-indigo-600 text-white hover:bg-indigo-700 transition-colors"
          >
            Apply Filters
          </button>
          {savedFilters.length > 0 && (
            <button
              onClick={() => setLoadModalOpen(true)}
              className="flex items-center gap-1 px-3 py-1.5 text-xs font-medium rounded-lg border border-gray-300 dark:border-gray-600 bg-white dark:bg-gray-700 text-gray-700 dark:text-gray-300 hover:bg-gray-50 dark:hover:bg-gray-600 transition-colors"
            >
              <Bookmark className="h-3.5 w-3.5" />
              Load
            </button>
          )}
          <button
            onClick={() => setSaveModalOpen(true)}
            className="flex items-center gap-1 px-3 py-1.5 text-xs font-medium rounded-lg border border-indigo-300 dark:border-indigo-600 bg-indigo-50 dark:bg-indigo-900/20 text-indigo-700 dark:text-indigo-300 hover:bg-indigo-100 dark:hover:bg-indigo-900/40 transition-colors"
          >
            <Save className="h-3.5 w-3.5" />
            Save
          </button>
          <button
            onClick={() => setSmartSaveModalOpen(true)}
            className="flex items-center gap-1 px-3 py-1.5 text-xs font-medium rounded-lg border border-purple-300 dark:border-purple-600 bg-purple-50 dark:bg-purple-900/20 text-purple-700 dark:text-purple-300 hover:bg-purple-100 dark:hover:bg-purple-900/40 transition-colors"
          >
            <Sparkles className="h-3.5 w-3.5" />
            Smart Collection
          </button>
          <button
            onClick={clearFilters}
            className="flex items-center gap-1 px-3 py-1.5 text-xs font-medium rounded-lg border border-red-300 dark:border-red-600 bg-red-50 dark:bg-red-950 text-red-700 dark:text-red-300 hover:bg-red-100 dark:hover:brightness-125 transition-colors"
          >
            Clear All
          </button>
          <button onClick={onClose} className="p-0.5 text-gray-400 hover:text-gray-600 dark:hover:text-gray-300">
            <X className="h-4 w-4" />
          </button>
        </div>
      </div>


      <div key={resetKey}>
      <Section title="Text Search" defaultOpen={!!draft.text_search}>
        <input
          type="text"
          value={draft.text_search}
          onChange={(e) => update({ text_search: e.target.value })}
          placeholder="Search title, author, summary..."
          className="w-full rounded-lg border border-gray-300 dark:border-gray-600 bg-white dark:bg-gray-700 px-3 py-2 text-sm text-gray-900 dark:text-gray-100 focus:outline-none focus:ring-2 focus:ring-indigo-500"
        />
      </Section>

      <Section title="Source Site" defaultOpen={!!draft.source_site}>
        <select
          value={draft.source_site}
          onChange={(e) => update({ source_site: e.target.value })}
          className="w-full rounded-lg border border-gray-300 dark:border-gray-600 bg-white dark:bg-gray-700 px-3 py-2 text-sm text-gray-900 dark:text-gray-100"
        >
          <option value="">All Sources</option>
          {(options?.sources || []).map((s) => (
            <option key={s.value} value={s.value}>
              {s.value.toUpperCase()} ({s.count})
            </option>
          ))}
        </select>
      </Section>

      <Section title="Author" defaultOpen={draft.author_ids.length > 0}>
        <SearchableMultiSelect
          label="Select authors..."
          options={options?.authors || []}
          selected={draft.author_ids}
          onChange={(ids) => update({ author_ids: ids })}
        />
      </Section>

      <Section title="Fandom" defaultOpen={draft.fandom_ids.length > 0}>
        <SearchableMultiSelect
          label="Select fandoms..."
          options={options?.fandoms || []}
          selected={draft.fandom_ids}
          onChange={(ids) => update({ fandom_ids: ids })}
        />
      </Section>

      <Section title="Relationship" defaultOpen={draft.relationship_ids.length > 0}>
        <SearchableMultiSelect
          label="Select relationships..."
          options={options?.relationships || []}
          selected={draft.relationship_ids}
          onChange={(ids) => update({ relationship_ids: ids })}
        />
      </Section>

      <Section title="Character" defaultOpen={draft.character_ids.length > 0}>
        <SearchableMultiSelect
          label="Select characters..."
          options={options?.characters || []}
          selected={draft.character_ids}
          onChange={(ids) => update({ character_ids: ids })}
        />
      </Section>

      <Section title="Tags" defaultOpen={draft.tag_ids.length > 0}>
        <SearchableMultiSelect
          label="Select tags..."
          options={options?.tags || []}
          selected={draft.tag_ids}
          onChange={(ids) => update({ tag_ids: ids })}
        />
      </Section>

      <Section title="Rating" defaultOpen={!!draft.rating}>
        <select
          value={draft.rating}
          onChange={(e) => update({ rating: e.target.value })}
          className="w-full rounded-lg border border-gray-300 dark:border-gray-600 bg-white dark:bg-gray-700 px-3 py-2 text-sm text-gray-900 dark:text-gray-100"
        >
          <option value="">Any Rating</option>
          {(options?.ratings || []).map((r) => (
            <option key={r.value} value={r.value}>
              {r.value} ({r.count})
            </option>
          ))}
        </select>
      </Section>

      <Section title="Status" defaultOpen={!!draft.is_complete}>
        <select
          value={draft.is_complete}
          onChange={(e) => update({ is_complete: e.target.value })}
          className="w-full rounded-lg border border-gray-300 dark:border-gray-600 bg-white dark:bg-gray-700 px-3 py-2 text-sm text-gray-900 dark:text-gray-100"
        >
          <option value="">Any Status</option>
          <option value="true">Complete</option>
          <option value="false">In Progress</option>
        </select>
      </Section>

      <Section title="Availability" defaultOpen={!!draft.is_source_available}>
        <select
          value={draft.is_source_available}
          onChange={(e) => update({ is_source_available: e.target.value })}
          className="w-full rounded-lg border border-gray-300 dark:border-gray-600 bg-white dark:bg-gray-700 px-3 py-2 text-sm text-gray-900 dark:text-gray-100"
        >
          <option value="">Any</option>
          <option value="true">Available</option>
          <option value="false">Unavailable</option>
        </select>
      </Section>

      <Section title="Reading Status" defaultOpen={!!draft.reading_status}>
        <select
          value={draft.reading_status}
          onChange={(e) => update({ reading_status: e.target.value })}
          className="w-full rounded-lg border border-gray-300 dark:border-gray-600 bg-white dark:bg-gray-700 px-3 py-2 text-sm text-gray-900 dark:text-gray-100"
        >
          <option value="">Any</option>
          <option value="none">Not Started</option>
          <option value="reading">Reading</option>
        </select>
      </Section>

      <Section title="Bookmark Rec" defaultOpen={!!draft.bookmark_rec}>
        <select
          value={draft.bookmark_rec}
          onChange={(e) => update({ bookmark_rec: e.target.value })}
          className="w-full rounded-lg border border-gray-300 dark:border-gray-600 bg-white dark:bg-gray-700 px-3 py-2 text-sm text-gray-900 dark:text-gray-100"
        >
          <option value="">Any</option>
          <option value="true">Recommended</option>
          <option value="false">Not Recommended</option>
        </select>
      </Section>
      </div>

      {loadModalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50">
          <div className="bg-white dark:bg-gray-800 rounded-lg shadow-xl w-full max-w-md mx-4">
            <div className="flex items-center justify-between px-6 py-4 border-b border-gray-200 dark:border-gray-700">
              <h3 className="text-lg font-semibold text-gray-900 dark:text-gray-100">
                Saved Filters
              </h3>
              <button
                onClick={() => setLoadModalOpen(false)}
                className="p-1 rounded text-gray-400 hover:text-gray-600 dark:hover:text-gray-300"
              >
                <X className="h-5 w-5" />
              </button>
            </div>
            <div className="max-h-64 overflow-y-auto">
              {savedFilters.length === 0 ? (
                <p className="px-6 py-8 text-center text-sm text-gray-500 dark:text-gray-400">
                  No saved filters yet.
                </p>
              ) : (
                <div className="divide-y divide-gray-100 dark:divide-gray-700">
                  {savedFilters.map((sf) => (
                    <div
                      key={sf.id}
                      className="flex items-center justify-between px-6 py-3 hover:bg-gray-50 dark:hover:bg-gray-700/50"
                    >
                      <button
                        onClick={() => { loadFilter(sf); setLoadModalOpen(false); }}
                        className="text-sm font-medium text-gray-900 dark:text-gray-100 hover:text-indigo-600 dark:hover:text-indigo-400 text-left truncate flex-1"
                      >
                        {sf.name}
                      </button>
                      <button
                        onClick={() => deleteSavedMutation.mutate(sf.id)}
                        disabled={deleteSavedMutation.isPending}
                        className="p-1.5 rounded text-gray-400 hover:text-red-500 transition-colors shrink-0 ml-3"
                        title="Delete saved filter"
                      >
                        <Trash2 className="h-4 w-4" />
                      </button>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        </div>
      )}

      {saveModalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50">
          <div className="bg-white dark:bg-gray-800 rounded-lg shadow-xl w-full max-w-sm mx-4 p-6">
            <h3 className="text-lg font-semibold text-gray-900 dark:text-gray-100 mb-4">
              Save Filter
            </h3>
            <input
              type="text"
              value={saveName}
              onChange={(e) => setSaveName(e.target.value)}
              placeholder="Filter name..."
              className="w-full rounded-lg border border-gray-300 dark:border-gray-600 bg-white dark:bg-gray-700 px-3 py-2 text-sm text-gray-900 dark:text-gray-100 focus:outline-none focus:ring-2 focus:ring-indigo-500 mb-4"
              autoFocus
            />
            <div className="flex justify-end gap-3">
              <button
                onClick={() => setSaveModalOpen(false)}
                className="px-4 py-2 text-sm font-medium text-gray-700 dark:text-gray-300 bg-gray-100 dark:bg-gray-700 rounded-lg hover:bg-gray-200 dark:hover:bg-gray-600 transition-colors"
              >
                Cancel
              </button>
              <button
                onClick={() => saveMutation.mutate()}
                disabled={!saveName.trim() || saveMutation.isPending}
                className="px-4 py-2 text-sm font-medium text-white bg-indigo-600 rounded-lg hover:bg-indigo-700 disabled:opacity-50 transition-colors"
              >
                Save
              </button>
            </div>
          </div>
        </div>
      )}

      {smartSaveModalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50">
          <div className="bg-white dark:bg-gray-800 rounded-lg shadow-xl w-full max-w-sm mx-4 p-6">
            <h3 className="text-lg font-semibold text-gray-900 dark:text-gray-100 mb-4 flex items-center gap-2">
              <Sparkles className="h-5 w-5 text-purple-500" />
              Save as Smart Collection
            </h3>
            <input
              type="text"
              value={smartSaveName}
              onChange={(e) => setSmartSaveName(e.target.value)}
              placeholder="Collection name..."
              className="w-full rounded-lg border border-gray-300 dark:border-gray-600 bg-white dark:bg-gray-700 px-3 py-2 text-sm text-gray-900 dark:text-gray-100 focus:outline-none focus:ring-2 focus:ring-purple-500 mb-4"
              autoFocus
            />
            <p className="text-xs text-gray-500 dark:text-gray-400 mb-4">
              The current filters will be saved as a smart collection that auto-populates with matching fics.
            </p>
            <div className="flex justify-end gap-3">
              <button
                onClick={() => setSmartSaveModalOpen(false)}
                className="px-4 py-2 text-sm font-medium text-gray-700 dark:text-gray-300 bg-gray-100 dark:bg-gray-700 rounded-lg hover:bg-gray-200 dark:hover:bg-gray-600 transition-colors"
              >
                Cancel
              </button>
              <button
                onClick={() => smartSaveMutation.mutate()}
                disabled={!smartSaveName.trim() || smartSaveMutation.isPending}
                className="px-4 py-2 text-sm font-medium text-white bg-purple-600 rounded-lg hover:bg-purple-700 disabled:opacity-50 transition-colors"
              >
                Create
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

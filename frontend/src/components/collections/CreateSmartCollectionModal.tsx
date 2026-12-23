import { Sparkles, X } from "lucide-react";
import { useContext, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useNavigate } from "react-router-dom";

import { createCollection } from "../../api/collections";
import { getFilterOptions, getFics, type FilterOptions } from "../../api/fics";
import { SearchableMultiSelect } from "../fics/SearchableMultiSelect";
import { ToastContext } from "../../contexts/ToastContext";
import { EMPTY_FILTERS, type FilterState } from "../fics/FilterPanel";

interface CreateSmartCollectionModalProps {
  onClose: () => void;
  initialFilters?: FilterState;
}

export function CreateSmartCollectionModal({
  onClose,
  initialFilters,
}: CreateSmartCollectionModalProps) {
  const { showToast } = useContext(ToastContext);
  const queryClient = useQueryClient();
  const navigate = useNavigate();
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [filters, setFilters] = useState<FilterState>(
    initialFilters ?? { ...EMPTY_FILTERS }
  );

  const buildOptionsParams = () => {
    const p: Record<string, string | undefined> = {};
    if (filters.source_site) p.source_site = filters.source_site;
    if (filters.author_ids.length) p.author_ids = filters.author_ids.join(",");
    if (filters.fandom_ids.length) p.fandom_ids = filters.fandom_ids.join(",");
    if (filters.relationship_ids.length) p.relationship_ids = filters.relationship_ids.join(",");
    if (filters.character_ids.length) p.character_ids = filters.character_ids.join(",");
    if (filters.tag_ids.length) p.tag_ids = filters.tag_ids.join(",");
    if (filters.rating) p.rating = filters.rating;
    if (filters.is_complete) p.is_complete = filters.is_complete;
    return Object.keys(p).length > 0 ? p : undefined;
  };

  const { data: options } = useQuery<FilterOptions>({
    queryKey: ["filter-options", filters],
    queryFn: () => getFilterOptions(buildOptionsParams()),
    staleTime: 30_000,
  });

  const buildFicsParams = () => {
    const p: Record<string, string | boolean | number> = { limit: 0, offset: 0 };
    if (filters.text_search) p.text_search = filters.text_search;
    if (filters.source_site) p.source_site = filters.source_site;
    if (filters.author_ids.length) p.author_ids = filters.author_ids.join(",");
    if (filters.fandom_ids.length) p.fandom_ids = filters.fandom_ids.join(",");
    if (filters.relationship_ids.length) p.relationship_ids = filters.relationship_ids.join(",");
    if (filters.character_ids.length) p.character_ids = filters.character_ids.join(",");
    if (filters.tag_ids.length) p.tag_ids = filters.tag_ids.join(",");
    if (filters.rating) p.rating = filters.rating;
    if (filters.is_complete) p.is_complete = filters.is_complete === "true";
    if (filters.is_source_available) p.is_source_available = filters.is_source_available === "true";
    if (filters.reading_status) p.reading_status = filters.reading_status;
    if (filters.import_method) p.import_method = filters.import_method;
    if (filters.bookmark_rec) p.bookmark_rec = filters.bookmark_rec === "true";
    return p;
  };

  const hasAnyFilter = Object.entries(filters).some(([, v]) =>
    Array.isArray(v) ? v.length > 0 : !!v
  );

  const { data: previewData } = useQuery({
    queryKey: ["smart-collection-preview", filters],
    queryFn: () => getFics(buildFicsParams() as any),
    enabled: hasAnyFilter,
    staleTime: 10_000,
  });

  const previewCount = hasAnyFilter ? (previewData?.total ?? null) : null;

  const mutation = useMutation({
    mutationFn: () =>
      createCollection(
        name.trim(),
        description.trim() || undefined,
        "smart",
        JSON.stringify(filters)
      ),
    onSuccess: (col) => {
      queryClient.invalidateQueries({ queryKey: ["collections"] });
      showToast("Smart collection created", "success");
      navigate(`/collections/${col.id}?from=/library/collections`);
      onClose();
    },
    onError: () => showToast("Failed to create smart collection", "error"),
  });

  const update = (partial: Partial<FilterState>) => {
    setFilters((prev) => ({ ...prev, ...partial }));
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50">
      <div className="bg-white dark:bg-gray-800 rounded-lg shadow-xl w-full max-w-lg mx-4 max-h-[90vh] flex flex-col">
        <div className="flex items-center justify-between px-6 py-4 border-b border-gray-200 dark:border-gray-700 shrink-0">
          <div className="flex items-center gap-2">
            <Sparkles className="h-5 w-5 text-purple-500" />
            <h3 className="text-lg font-semibold text-gray-900 dark:text-gray-100">
              Create Smart Collection
            </h3>
          </div>
          <button
            onClick={onClose}
            className="p-1 rounded text-gray-400 hover:text-gray-600 dark:hover:text-gray-300"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <div className="overflow-y-auto px-6 py-4 space-y-4 flex-1">
          <div>
            <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-1">
              Name
            </label>
            <input
              type="text"
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="e.g. Long Complete Fics"
              className="w-full rounded-lg border border-gray-300 dark:border-gray-600 bg-white dark:bg-gray-700 px-3 py-2 text-sm text-gray-900 dark:text-gray-100 focus:outline-none focus:ring-2 focus:ring-purple-500"
              autoFocus
            />
          </div>

          <div>
            <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-1">
              Description (optional)
            </label>
            <input
              type="text"
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              placeholder="What does this collection auto-collect?"
              className="w-full rounded-lg border border-gray-300 dark:border-gray-600 bg-white dark:bg-gray-700 px-3 py-2 text-sm text-gray-900 dark:text-gray-100 focus:outline-none focus:ring-2 focus:ring-purple-500"
            />
          </div>

          <div className="border-t border-gray-200 dark:border-gray-700 pt-4">
            <div className="flex items-center justify-between mb-3">
              <h4 className="text-sm font-semibold text-gray-900 dark:text-gray-100">
                Filter Rules
              </h4>
              {previewCount !== null && (
                <span className="text-xs font-medium px-2.5 py-1 rounded-full bg-purple-100 dark:bg-purple-900/30 text-purple-700 dark:text-purple-300">
                  {previewCount} fic{previewCount !== 1 ? "s" : ""} match
                </span>
              )}
            </div>

            <div className="space-y-3">
              <div>
                <label className="block text-xs font-medium text-gray-500 dark:text-gray-400 mb-1">
                  Text Search
                </label>
                <input
                  type="text"
                  value={filters.text_search}
                  onChange={(e) => update({ text_search: e.target.value })}
                  placeholder="Search title, author, summary..."
                  className="w-full rounded-lg border border-gray-300 dark:border-gray-600 bg-white dark:bg-gray-700 px-3 py-2 text-sm text-gray-900 dark:text-gray-100 focus:outline-none focus:ring-2 focus:ring-purple-500"
                />
              </div>

              <div>
                <label className="block text-xs font-medium text-gray-500 dark:text-gray-400 mb-1">
                  Source Site
                </label>
                <select
                  value={filters.source_site}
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
              </div>

              <div>
                <label className="block text-xs font-medium text-gray-500 dark:text-gray-400 mb-1">
                  Fandom
                </label>
                <SearchableMultiSelect
                  label="Select fandoms..."
                  options={options?.fandoms || []}
                  selected={filters.fandom_ids}
                  onChange={(ids) => update({ fandom_ids: ids })}
                />
              </div>

              <div>
                <label className="block text-xs font-medium text-gray-500 dark:text-gray-400 mb-1">
                  Relationship
                </label>
                <SearchableMultiSelect
                  label="Select relationships..."
                  options={options?.relationships || []}
                  selected={filters.relationship_ids}
                  onChange={(ids) => update({ relationship_ids: ids })}
                />
              </div>

              <div>
                <label className="block text-xs font-medium text-gray-500 dark:text-gray-400 mb-1">
                  Character
                </label>
                <SearchableMultiSelect
                  label="Select characters..."
                  options={options?.characters || []}
                  selected={filters.character_ids}
                  onChange={(ids) => update({ character_ids: ids })}
                />
              </div>

              <div>
                <label className="block text-xs font-medium text-gray-500 dark:text-gray-400 mb-1">
                  Tags
                </label>
                <SearchableMultiSelect
                  label="Select tags..."
                  options={options?.tags || []}
                  selected={filters.tag_ids}
                  onChange={(ids) => update({ tag_ids: ids })}
                />
              </div>

              <div>
                <label className="block text-xs font-medium text-gray-500 dark:text-gray-400 mb-1">
                  Author
                </label>
                <SearchableMultiSelect
                  label="Select authors..."
                  options={options?.authors || []}
                  selected={filters.author_ids}
                  onChange={(ids) => update({ author_ids: ids })}
                />
              </div>

              <div>
                <label className="block text-xs font-medium text-gray-500 dark:text-gray-400 mb-1">
                  Rating
                </label>
                <select
                  value={filters.rating}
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
              </div>

              <div>
                <label className="block text-xs font-medium text-gray-500 dark:text-gray-400 mb-1">
                  Completion Status
                </label>
                <select
                  value={filters.is_complete}
                  onChange={(e) => update({ is_complete: e.target.value })}
                  className="w-full rounded-lg border border-gray-300 dark:border-gray-600 bg-white dark:bg-gray-700 px-3 py-2 text-sm text-gray-900 dark:text-gray-100"
                >
                  <option value="">Any Status</option>
                  <option value="true">Complete</option>
                  <option value="false">In Progress</option>
                </select>
              </div>

              <div>
                <label className="block text-xs font-medium text-gray-500 dark:text-gray-400 mb-1">
                  Availability
                </label>
                <select
                  value={filters.is_source_available}
                  onChange={(e) => update({ is_source_available: e.target.value })}
                  className="w-full rounded-lg border border-gray-300 dark:border-gray-600 bg-white dark:bg-gray-700 px-3 py-2 text-sm text-gray-900 dark:text-gray-100"
                >
                  <option value="">Any</option>
                  <option value="true">Available</option>
                  <option value="false">Unavailable</option>
                </select>
              </div>

              <div>
                <label className="block text-xs font-medium text-gray-500 dark:text-gray-400 mb-1">
                  Reading Status
                </label>
                <select
                  value={filters.reading_status}
                  onChange={(e) => update({ reading_status: e.target.value })}
                  className="w-full rounded-lg border border-gray-300 dark:border-gray-600 bg-white dark:bg-gray-700 px-3 py-2 text-sm text-gray-900 dark:text-gray-100"
                >
                  <option value="">Any</option>
                  <option value="none">Not Started</option>
                  <option value="reading">Reading</option>
                </select>
              </div>

              <div>
                <label className="block text-xs font-medium text-gray-500 dark:text-gray-400 mb-1">
                  Bookmark Rec
                </label>
                <select
                  value={filters.bookmark_rec}
                  onChange={(e) => update({ bookmark_rec: e.target.value })}
                  className="w-full rounded-lg border border-gray-300 dark:border-gray-600 bg-white dark:bg-gray-700 px-3 py-2 text-sm text-gray-900 dark:text-gray-100"
                >
                  <option value="">Any</option>
                  <option value="true">Recommended</option>
                  <option value="false">Not Recommended</option>
                </select>
              </div>
            </div>
          </div>
        </div>

        <div className="flex items-center justify-between px-6 py-4 border-t border-gray-200 dark:border-gray-700 shrink-0">
          {previewCount !== null && (
            <span className="text-sm text-gray-500 dark:text-gray-400">
              {previewCount} fic{previewCount !== 1 ? "s" : ""} match this rule
            </span>
          )}
          {previewCount === null && <span />}
          <div className="flex gap-3">
            <button
              type="button"
              onClick={onClose}
              className="px-4 py-2 text-sm font-medium text-gray-700 dark:text-gray-300 bg-gray-100 dark:bg-gray-700 rounded-lg hover:bg-gray-200 dark:hover:bg-gray-600 transition-colors"
            >
              Cancel
            </button>
            <button
              onClick={() => mutation.mutate()}
              disabled={!name.trim() || !hasAnyFilter || mutation.isPending}
              className="px-4 py-2 text-sm font-medium text-white bg-purple-600 rounded-lg hover:bg-purple-700 disabled:opacity-50 transition-colors"
            >
              {mutation.isPending ? "Creating..." : "Create Smart Collection"}
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}

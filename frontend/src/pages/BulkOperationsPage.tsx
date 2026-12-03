import {
  CheckSquare,
  Download,
  FolderPlus,
  Heart,
  Square,
  Tag,
  Trash2,
  X,
} from "lucide-react";
import { useContext, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import {
  bulkAddTag,
  bulkAddToCollection,
  bulkDeleteFics,
  bulkDownloadEpub,
  bulkSetFavourite,
} from "../api/bulk";
import { getCollections, type Collection } from "../api/collections";
import { getFics } from "../api/fics";
import { getTags, type Tag as TagType } from "../api/tags";
import {
  EMPTY_FILTERS,
  FilterPanel,
  countActiveFilters,
  type FilterState,
} from "../components/fics/FilterPanel";
import { ListSkeleton } from "../components/ui/LoadingSkeleton";
import { ToastContext } from "../contexts/ToastContext";
import type { FicSummary } from "../types/fic";

export function BulkOperationsPage() {
  const { showToast } = useContext(ToastContext);
  const queryClient = useQueryClient();

  const [page, setPage] = useState(0);
  const [selected, setSelected] = useState<Set<number>>(new Set());
  const [showFilters, setShowFilters] = useState(false);
  const [filters, setFilters] = useState<FilterState>({ ...EMPTY_FILTERS });
  const [showDeleteConfirm, setShowDeleteConfirm] = useState(false);
  const [showTagModal, setShowTagModal] = useState(false);
  const [showCollectionModal, setShowCollectionModal] = useState(false);
  const pageSize = 50;

  const buildQueryParams = () => {
    const params: Record<string, unknown> = {
      sort: "-date_archived",
      limit: pageSize,
      offset: page * pageSize,
    };

    if (filters.text_search) params.text_search = filters.text_search;
    if (filters.source_site) params.source_site = filters.source_site;
    if (filters.author_ids.length) params.author_ids = filters.author_ids.join(",");
    if (filters.fandom_ids.length) params.fandom_ids = filters.fandom_ids.join(",");
    if (filters.relationship_ids.length) params.relationship_ids = filters.relationship_ids.join(",");
    if (filters.character_ids.length) params.character_ids = filters.character_ids.join(",");
    if (filters.tag_ids.length) params.tag_ids = filters.tag_ids.join(",");
    if (filters.rating) params.rating = filters.rating;
    if (filters.warnings) params.warnings = filters.warnings;
    if (filters.categories) params.categories = filters.categories;
    if (filters.is_complete) params.is_complete = filters.is_complete === "true";
    if (filters.is_source_available) params.is_source_available = filters.is_source_available === "true";
    if (filters.reading_status) params.reading_status = filters.reading_status;
    if (filters.import_method) params.import_method = filters.import_method;
    if (filters.bookmark_rec) params.bookmark_rec = filters.bookmark_rec === "true";

    return params;
  };

  const { data, isLoading } = useQuery({
    queryKey: ["fics", "bulk", page, filters],
    queryFn: () => getFics(buildQueryParams() as Parameters<typeof getFics>[0]),
  });

  const { data: tags = [] } = useQuery({
    queryKey: ["tags", "user_defined"],
    queryFn: () => getTags("user_defined"),
  });

  const { data: allCollections = [] } = useQuery({
    queryKey: ["collections"],
    queryFn: () => getCollections(),
  });

  const userCollections = allCollections.filter(
    (c: Collection) => c.collection_type === "user"
  );

  const fics = data?.items || [];
  const total = data?.total || 0;
  const totalPages = Math.ceil(total / pageSize);
  const activeFilterCount = countActiveFilters(filters);

  const toggleSelect = (id: number) => {
    setSelected((prev) => {
      const next = new Set(prev);

      if (next.has(id)) {
        next.delete(id);
      } else {
        next.add(id);
      }

      return next;
    });
  };

  const selectAllOnPage = () => {
    if (selected.size === fics.length && fics.length > 0) {
      setSelected(new Set());
    } else {
      setSelected(new Set(fics.map((f) => f.id)));
    }
  };

  const selectedIds = Array.from(selected);

  const invalidateAll = () => {
    queryClient.invalidateQueries({ queryKey: ["fics"] });
    queryClient.invalidateQueries({ queryKey: ["collections"] });
    setSelected(new Set());
  };

  const favouriteMutation = useMutation({
    mutationFn: (value: boolean) => bulkSetFavourite(selectedIds, value),
    onSuccess: (data) => {
      invalidateAll();
      showToast(`Updated ${data.updated} fic(s)`, "success");
    },
    onError: () => showToast("Failed to update favourites", "error"),
  });

  const tagMutation = useMutation({
    mutationFn: (tagId: number) => bulkAddTag(selectedIds, tagId),
    onSuccess: (data) => {
      invalidateAll();
      showToast(`Tagged ${data.updated} fic(s)`, "success");
    },
    onError: () => showToast("Failed to add tag", "error"),
  });

  const deleteMutation = useMutation({
    mutationFn: () => bulkDeleteFics(selectedIds),
    onSuccess: (data) => {
      invalidateAll();
      showToast(`Deleted ${data.deleted} fic(s)`, "success");
      setShowDeleteConfirm(false);
    },
    onError: () => showToast("Failed to delete fics", "error"),
  });

  const collectionMutation = useMutation({
    mutationFn: (collectionId: number) => bulkAddToCollection(selectedIds, collectionId),
    onSuccess: (data) => {
      invalidateAll();
      showToast(`Added ${data.updated} fic(s) to collection`, "success");
      setShowCollectionModal(false);
    },
    onError: () => showToast("Failed to add to collection", "error"),
  });

  const downloadMutation = useMutation({
    mutationFn: () => bulkDownloadEpub(selectedIds),
    onSuccess: (blob) => {
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = "fics.zip";
      a.click();
      URL.revokeObjectURL(url);
      showToast("Download started", "success");
    },
    onError: () => showToast("Failed to download EPUBs", "error"),
  });

  const handleFilterChange = (newFilters: FilterState) => {
    setFilters(newFilters);
    setPage(0);
    setSelected(new Set());
  };

  const isPending =
    favouriteMutation.isPending ||
    tagMutation.isPending ||
    collectionMutation.isPending ||
    deleteMutation.isPending ||
    downloadMutation.isPending;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-gray-900 dark:text-gray-100">
          Bulk Operations
        </h1>
        <p className="text-sm text-gray-500 dark:text-gray-400 mt-1">
          Filter, select, and apply actions in bulk
        </p>
      </div>

      <button
        onClick={() => setShowFilters(!showFilters)}
        className={`flex items-center gap-2 px-3 py-2 text-sm font-medium rounded-lg border transition-colors ${
          showFilters || activeFilterCount > 0
            ? "border-indigo-300 dark:border-indigo-600 bg-indigo-50 dark:bg-indigo-900/20 text-indigo-700 dark:text-indigo-300"
            : "border-gray-300 dark:border-gray-600 bg-white dark:bg-gray-700 text-gray-700 dark:text-gray-300 hover:bg-gray-50 dark:hover:bg-gray-600"
        }`}
      >
        Filters
        {activeFilterCount > 0 && (
          <span className="inline-flex items-center justify-center h-5 min-w-[1.25rem] px-1 rounded-full bg-indigo-600 text-white text-xs font-bold">
            {activeFilterCount}
          </span>
        )}
      </button>

      {showFilters && (
        <FilterPanel
          filters={filters}
          onChange={handleFilterChange}
          onClose={() => setShowFilters(false)}
        />
      )}

      <div className="flex flex-wrap items-center gap-2 bg-white dark:bg-gray-800 border border-gray-200 dark:border-gray-700 rounded-lg p-3">
        <span className="text-sm text-gray-700 dark:text-gray-300 mr-2">
          {selected.size} of {total} selected
        </span>
        <button
          onClick={() => favouriteMutation.mutate(true)}
          disabled={selected.size === 0 || isPending}
          className="flex items-center gap-1 px-3 py-1.5 text-xs font-medium rounded-lg border border-gray-300 dark:border-gray-600 bg-white dark:bg-gray-700 text-gray-700 dark:text-gray-300 hover:bg-gray-50 dark:hover:bg-gray-600 disabled:opacity-50 transition-colors"
        >
          <Heart className="h-3.5 w-3.5" />
          Favourite
        </button>
        <button
          onClick={() => favouriteMutation.mutate(false)}
          disabled={selected.size === 0 || isPending}
          className="flex items-center gap-1 px-3 py-1.5 text-xs font-medium rounded-lg border border-gray-300 dark:border-gray-600 bg-white dark:bg-gray-700 text-gray-700 dark:text-gray-300 hover:bg-gray-50 dark:hover:bg-gray-600 disabled:opacity-50 transition-colors"
        >
          <Heart className="h-3.5 w-3.5" />
          Unfavourite
        </button>
        <button
          onClick={() => setShowTagModal(true)}
          disabled={selected.size === 0 || isPending}
          className="flex items-center gap-1 px-3 py-1.5 text-xs font-medium rounded-lg border border-gray-300 dark:border-gray-600 bg-white dark:bg-gray-700 text-gray-700 dark:text-gray-300 hover:bg-gray-50 dark:hover:bg-gray-600 disabled:opacity-50 transition-colors"
        >
          <Tag className="h-3.5 w-3.5" />
          Add Tag
        </button>
        <button
          onClick={() => setShowCollectionModal(true)}
          disabled={selected.size === 0 || isPending}
          className="flex items-center gap-1 px-3 py-1.5 text-xs font-medium rounded-lg border border-gray-300 dark:border-gray-600 bg-white dark:bg-gray-700 text-gray-700 dark:text-gray-300 hover:bg-gray-50 dark:hover:bg-gray-600 disabled:opacity-50 transition-colors"
        >
          <FolderPlus className="h-3.5 w-3.5" />
          Add to Collection
        </button>
        <button
          onClick={() => downloadMutation.mutate()}
          disabled={selected.size === 0 || isPending}
          className="flex items-center gap-1 px-3 py-1.5 text-xs font-medium rounded-lg border border-gray-300 dark:border-gray-600 bg-white dark:bg-gray-700 text-gray-700 dark:text-gray-300 hover:bg-gray-50 dark:hover:bg-gray-600 disabled:opacity-50 transition-colors"
        >
          <Download className="h-3.5 w-3.5" />
          Download EPUBs
        </button>
        <button
          onClick={() => setShowDeleteConfirm(true)}
          disabled={selected.size === 0 || isPending}
          className="flex items-center gap-1 px-3 py-1.5 text-xs font-medium rounded-lg border border-red-300 dark:border-red-600 bg-red-50 dark:bg-red-950 text-red-700 dark:text-red-300 hover:bg-red-100 dark:hover:brightness-125 disabled:opacity-50 transition-colors"
        >
          <Trash2 className="h-3.5 w-3.5" />
          Delete
        </button>
      </div>

      {isLoading ? (
        <div className="bg-white dark:bg-gray-800 border border-gray-200 dark:border-gray-700 rounded-lg p-4">
          <ListSkeleton rows={8} />
        </div>
      ) : fics.length === 0 ? (
        <div className="text-center py-16 bg-white dark:bg-gray-800 border border-gray-200 dark:border-gray-700 rounded-lg">
          <p className="text-gray-500 dark:text-gray-400">
            {activeFilterCount > 0
              ? "No fics match your filters."
              : "No fics in your library."}
          </p>
        </div>
      ) : (
        <div className="bg-white dark:bg-gray-800 border border-gray-200 dark:border-gray-700 rounded-lg">
          <div className="px-4 py-3 border-b border-gray-200 dark:border-gray-700">
            <button
              onClick={selectAllOnPage}
              className="flex items-center gap-2 text-sm text-gray-700 dark:text-gray-300 hover:text-indigo-600 dark:hover:text-indigo-400"
            >
              {selected.size === fics.length && fics.length > 0 ? (
                <CheckSquare className="h-4 w-4 text-indigo-600" />
              ) : (
                <Square className="h-4 w-4" />
              )}
              Select all on page ({fics.length})
            </button>
          </div>
          <div className="divide-y divide-gray-100 dark:divide-gray-700">
            {fics.map((fic: FicSummary) => (
              <label
                key={fic.id}
                className="flex items-center gap-3 px-4 py-3 hover:bg-gray-50 dark:hover:bg-gray-700/50 cursor-pointer transition-colors"
              >
                <input
                  type="checkbox"
                  checked={selected.has(fic.id)}
                  onChange={() => toggleSelect(fic.id)}
                  className="h-4 w-4 rounded border-gray-300 text-indigo-600 focus:ring-indigo-500"
                />
                <div className="flex-1 min-w-0">
                  <p className="text-sm font-medium text-gray-900 dark:text-gray-100 truncate">
                    {fic.title}
                  </p>
                  <p className="text-xs text-gray-500 dark:text-gray-400">
                    {fic.authors.map((a) => a.name).join(", ")} · {fic.source_site.toUpperCase()}
                  </p>
                </div>
                {fic.is_favourite && (
                  <Heart className="h-4 w-4 fill-red-500 text-red-500 shrink-0" />
                )}
              </label>
            ))}
          </div>
        </div>
      )}

      {totalPages > 1 && (
        <div className="flex items-center justify-center gap-2">
          <button
            onClick={() => { setPage((p) => Math.max(0, p - 1)); setSelected(new Set()); }}
            disabled={page === 0}
            className="px-3 py-1 text-sm rounded border border-gray-300 dark:border-gray-600 bg-white dark:bg-gray-800 text-gray-700 dark:text-gray-300 hover:bg-gray-50 dark:hover:bg-gray-700 disabled:opacity-50 disabled:cursor-not-allowed"
          >
            Previous
          </button>
          <span className="text-sm text-gray-500 dark:text-gray-400">
            Page {page + 1} of {totalPages}
          </span>
          <button
            onClick={() => { setPage((p) => Math.min(totalPages - 1, p + 1)); setSelected(new Set()); }}
            disabled={page >= totalPages - 1}
            className="px-3 py-1 text-sm rounded border border-gray-300 dark:border-gray-600 bg-white dark:bg-gray-800 text-gray-700 dark:text-gray-300 hover:bg-gray-50 dark:hover:bg-gray-700 disabled:opacity-50 disabled:cursor-not-allowed"
          >
            Next
          </button>
        </div>
      )}

      {showTagModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50">
          <div className="bg-white dark:bg-gray-800 rounded-lg shadow-xl w-full max-w-sm mx-4">
            <div className="flex items-center justify-between px-6 py-4 border-b border-gray-200 dark:border-gray-700">
              <h3 className="text-lg font-semibold text-gray-900 dark:text-gray-100">
                Add Tag to {selected.size} Fic{selected.size !== 1 ? "s" : ""}
              </h3>
              <button onClick={() => setShowTagModal(false)} className="p-1 rounded text-gray-400 hover:text-gray-600 dark:hover:text-gray-300">
                <X className="h-5 w-5" />
              </button>
            </div>
            <div className="max-h-64 overflow-y-auto">
              {tags.length === 0 ? (
                <p className="px-6 py-8 text-center text-sm text-gray-500 dark:text-gray-400">
                  No user tags created yet. Create tags in Settings &gt; Tags.
                </p>
              ) : (
                <div className="divide-y divide-gray-100 dark:divide-gray-700">
                  {tags.map((t: TagType) => (
                    <button
                      key={t.id}
                      onClick={() => {
                        tagMutation.mutate(t.id);
                        setShowTagModal(false);
                      }}
                      className="w-full text-left px-6 py-3 text-sm hover:bg-gray-50 dark:hover:bg-gray-700/50 text-gray-900 dark:text-gray-100"
                    >
                      {t.name}
                    </button>
                  ))}
                </div>
              )}
            </div>
          </div>
        </div>
      )}

      {showCollectionModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50">
          <div className="bg-white dark:bg-gray-800 rounded-lg shadow-xl w-full max-w-sm mx-4">
            <div className="flex items-center justify-between px-6 py-4 border-b border-gray-200 dark:border-gray-700">
              <h3 className="text-lg font-semibold text-gray-900 dark:text-gray-100">
                Add {selected.size} Fic{selected.size !== 1 ? "s" : ""} to Collection
              </h3>
              <button onClick={() => setShowCollectionModal(false)} className="p-1 rounded text-gray-400 hover:text-gray-600 dark:hover:text-gray-300">
                <X className="h-5 w-5" />
              </button>
            </div>
            <div className="max-h-64 overflow-y-auto">
              {userCollections.length === 0 ? (
                <p className="px-6 py-8 text-center text-sm text-gray-500 dark:text-gray-400">
                  No user collections yet. Create one from the Collections page.
                </p>
              ) : (
                <div className="divide-y divide-gray-100 dark:divide-gray-700">
                  {userCollections.map((c: Collection) => (
                    <button
                      key={c.id}
                      onClick={() => collectionMutation.mutate(c.id)}
                      className="w-full text-left px-6 py-3 text-sm hover:bg-gray-50 dark:hover:bg-gray-700/50 text-gray-900 dark:text-gray-100 flex items-center justify-between"
                    >
                      <span>{c.name}</span>
                      <span className="text-xs text-gray-400">{c.fic_count} fics</span>
                    </button>
                  ))}
                </div>
              )}
            </div>
          </div>
        </div>
      )}

      {showDeleteConfirm && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50">
          <div className="bg-white dark:bg-gray-800 rounded-lg shadow-xl w-full max-w-sm mx-4 p-6">
            <h3 className="text-lg font-semibold text-gray-900 dark:text-gray-100 mb-2">
              Delete {selected.size} Fic{selected.size !== 1 ? "s" : ""}
            </h3>
            <p className="text-sm text-gray-600 dark:text-gray-400 mb-6">
              This will permanently delete the selected fics and their stored files. This cannot be undone.
            </p>
            <div className="flex justify-end gap-3">
              <button
                onClick={() => setShowDeleteConfirm(false)}
                className="px-4 py-2 text-sm font-medium text-gray-700 dark:text-gray-300 bg-gray-100 dark:bg-gray-700 rounded-md hover:bg-gray-200 dark:hover:bg-gray-600 transition-colors"
              >
                Cancel
              </button>
              <button
                onClick={() => deleteMutation.mutate()}
                disabled={deleteMutation.isPending}
                className="px-4 py-2 text-sm font-medium text-white bg-red-600 rounded-md hover:bg-red-700 disabled:opacity-50 transition-colors"
              >
                {deleteMutation.isPending ? "Deleting..." : "Delete"}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

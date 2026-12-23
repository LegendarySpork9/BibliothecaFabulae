import {
  Download,
  Heart,
  Plus,
  RefreshCw,
  SlidersHorizontal,
} from "lucide-react";
import { useContext, useEffect, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { FicCard } from "../components/fics/FicCard";
import { GridSkeleton } from "../components/ui/LoadingSkeleton";
import {
  EMPTY_FILTERS,
  FilterPanel,
  countActiveFilters,
  type FilterState,
} from "../components/fics/FilterPanel";
import { ImportModal } from "../components/fics/ImportModal";
import { ToastContext } from "../contexts/ToastContext";
import { checkAllFicUpdates, getFics, getUpdateStatus, importFic } from "../api/fics";

export function LibraryPage() {
  const { showToast } = useContext(ToastContext);
  const queryClient = useQueryClient();
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();

  const [showImport, setShowImport] = useState(false);
  const [showFilters, setShowFilters] = useState(false);
  const [sort, setSort] = useState("-date_archived");
  const [page, setPage] = useState(0);
  const pageSize = 24;

  const favouritesMode = searchParams.get("favourites") === "true";

  const [filters, setFilters] = useState<FilterState>({ ...EMPTY_FILTERS });

  useEffect(() => {
    setFilters({ ...EMPTY_FILTERS });
    setShowFilters(false);
    setPage(0);
  }, [favouritesMode]);

  const buildQueryParams = () => {
    const params: Record<string, unknown> = {
      sort,
      limit: pageSize,
      offset: page * pageSize,
    };

    if (favouritesMode) {
      params.is_favourite = true;
    }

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
    queryKey: ["fics", sort, page, filters, favouritesMode],
    queryFn: () => getFics(buildQueryParams() as Parameters<typeof getFics>[0]),
  });

  const importMutation = useMutation({
    mutationFn: (url: string) => importFic(url),
    onSuccess: () => {
      showToast("Import started. You'll be notified when it completes.", "success");
      setShowImport(false);
      queryClient.invalidateQueries({ queryKey: ["fics"] });
    },
    onError: () => {
      showToast("Failed to start import", "error");
    },
  });

  const [bulkCheckStarted, setBulkCheckStarted] = useState(false);
  const [serverConfirmedRunning, setServerConfirmedRunning] = useState(false);

  const updateCheckMutation = useMutation({
    mutationFn: checkAllFicUpdates,
    onMutate: () => {
      setBulkCheckStarted(true);
      setServerConfirmedRunning(false);
    },
    onSuccess: () => {
      showToast("Update check started for all fics", "success");
    },
    onError: () => {
      showToast("Failed to start update check", "error");
      setBulkCheckStarted(false);
    },
  });

  const { data: updateStatus } = useQuery({
    queryKey: ["update-status"],
    queryFn: getUpdateStatus,
    refetchInterval: 3000,
  });

  const isCheckRunningOnServer = updateStatus?.bulk_running ||
    (updateStatus?.checking_fic_ids?.length || 0) > 0;

  if (isCheckRunningOnServer && !serverConfirmedRunning) {
    setServerConfirmedRunning(true);
  }

  if (bulkCheckStarted && serverConfirmedRunning && !isCheckRunningOnServer) {
    setBulkCheckStarted(false);
    setServerConfirmedRunning(false);
  }

  const isCheckRunning = bulkCheckStarted || isCheckRunningOnServer;

  const fics = data?.items || [];
  const total = data?.total || 0;
  const totalPages = Math.ceil(total / pageSize);
  const activeFilterCount = countActiveFilters(filters);

  const handleFilterChange = (newFilters: FilterState) => {
    setFilters(newFilters);
    setPage(0);
  };

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-gray-900 dark:text-gray-100">
            {favouritesMode ? "Favourites" : "Library"}
          </h1>
          <p className="text-sm text-gray-500 dark:text-gray-400 mt-1">
            {total} fic{total !== 1 ? "s" : ""}{favouritesMode ? " favourited" : " archived"}
          </p>
        </div>
        <div className="flex gap-2">
          <button
            onClick={() => updateCheckMutation.mutate()}
            disabled={updateCheckMutation.isPending || total === 0 || isCheckRunning}
            className="flex items-center gap-2 px-4 py-2 text-sm font-medium text-gray-700 dark:text-gray-300 bg-gray-100 dark:bg-gray-700 rounded-lg hover:bg-gray-200 dark:hover:bg-gray-600 disabled:opacity-50 transition-colors"
          >
            <RefreshCw className={`h-4 w-4 ${updateCheckMutation.isPending || isCheckRunning ? "animate-spin" : ""}`} />
            {isCheckRunning ? "Checking..." : "Check Updates"}
          </button>
          <button
            onClick={() => setShowImport(true)}
            className="flex items-center gap-2 px-4 py-2 text-sm font-medium text-white bg-indigo-600 rounded-lg hover:bg-indigo-700 transition-colors"
          >
            <Plus className="h-4 w-4" />
            Import
          </button>
        </div>
      </div>

      <div className="flex items-center gap-4">
        <select
          value={sort}
          onChange={(e) => { setSort(e.target.value); setPage(0); }}
          className="rounded-md border border-gray-300 dark:border-gray-600 bg-white dark:bg-gray-700 text-gray-900 dark:text-gray-100 px-3 py-2 text-sm"
        >
          <option value="-date_archived">Newest First</option>
          <option value="date_archived">Oldest First</option>
          <option value="title">Title A-Z</option>
          <option value="-title">Title Z-A</option>
          <option value="-word_count">Most Words</option>
          <option value="word_count">Fewest Words</option>
          <option value="author">Author A-Z</option>
          <option value="-author">Author Z-A</option>
        </select>

        <button
          onClick={() => setShowFilters(!showFilters)}
          className={`flex items-center gap-2 px-3 py-2 text-sm font-medium rounded-lg border transition-colors ${
            showFilters || activeFilterCount > 0
              ? "border-indigo-300 dark:border-indigo-600 bg-indigo-50 dark:bg-indigo-900/20 text-indigo-700 dark:text-indigo-300"
              : "border-gray-300 dark:border-gray-600 bg-white dark:bg-gray-700 text-gray-700 dark:text-gray-300 hover:bg-gray-50 dark:hover:bg-gray-600"
          }`}
        >
          <SlidersHorizontal className="h-4 w-4" />
          Filters
          {activeFilterCount > 0 && (
            <span className="inline-flex items-center justify-center h-5 min-w-[1.25rem] px-1 rounded-full bg-indigo-600 text-white text-xs font-bold">
              {activeFilterCount}
            </span>
          )}
        </button>
      </div>

      {showFilters && (
        <FilterPanel
          filters={filters}
          onChange={handleFilterChange}
          onClose={() => setShowFilters(false)}
          onNavigate={(path) => navigate(path)}
        />
      )}

      {isLoading ? (
        <GridSkeleton cards={6} />
      ) : fics.length === 0 ? (
        <div className="text-center py-16 bg-white dark:bg-gray-800 border border-gray-200 dark:border-gray-700 rounded-lg">
          {favouritesMode ? (
            <Heart className="h-12 w-12 text-gray-300 dark:text-gray-600 mx-auto mb-4" />
          ) : (
            <Download className="h-12 w-12 text-gray-300 dark:text-gray-600 mx-auto mb-4" />
          )}
          <p className="text-gray-500 dark:text-gray-400 mb-4">
            {activeFilterCount > 0
              ? "No fics match your filters."
              : favouritesMode
              ? "No favourites yet. Heart a fic to add it here."
              : "Your library is empty. Import your first fic to get started."}
          </p>
          {activeFilterCount === 0 && !favouritesMode && (
            <button
              onClick={() => setShowImport(true)}
              className="inline-flex items-center gap-2 px-4 py-2 text-sm font-medium text-white bg-indigo-600 rounded-lg hover:bg-indigo-700 transition-colors"
            >
              <Plus className="h-4 w-4" />
              Import Fic
            </button>
          )}
        </div>
      ) : (
        <>
          <div className="grid gap-4 grid-cols-1 sm:grid-cols-2 lg:grid-cols-3">
            {fics.map((fic) => (
              <FicCard key={fic.id} fic={fic} fromPath={favouritesMode ? "/library?favourites=true" : undefined} />
            ))}
          </div>

          {totalPages > 1 && (
            <div className="flex items-center justify-center gap-2">
              <button
                onClick={() => setPage((p) => Math.max(0, p - 1))}
                disabled={page === 0}
                className="px-3 py-1 text-sm rounded border border-gray-300 dark:border-gray-600 bg-white dark:bg-gray-800 text-gray-700 dark:text-gray-300 hover:bg-gray-50 dark:hover:bg-gray-700 disabled:opacity-50 disabled:cursor-not-allowed"
              >
                Previous
              </button>
              <span className="text-sm text-gray-500 dark:text-gray-400">
                Page {page + 1} of {totalPages}
              </span>
              <button
                onClick={() => setPage((p) => Math.min(totalPages - 1, p + 1))}
                disabled={page >= totalPages - 1}
                className="px-3 py-1 text-sm rounded border border-gray-300 dark:border-gray-600 bg-white dark:bg-gray-800 text-gray-700 dark:text-gray-300 hover:bg-gray-50 dark:hover:bg-gray-700 disabled:opacity-50 disabled:cursor-not-allowed"
              >
                Next
              </button>
            </div>
          )}
        </>
      )}

      {showImport && (
        <ImportModal
          onImport={(url) => importMutation.mutate(url)}
          onClose={() => setShowImport(false)}
          isLoading={importMutation.isPending}
        />
      )}
    </div>
  );
}

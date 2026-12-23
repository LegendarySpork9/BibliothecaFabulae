import { ChevronDown, FolderOpen, Heart, Plus, Settings, Sparkles } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { getCollections, toggleCollectionFavourite, type Collection } from "../api/collections";
import { CreateCollectionModal } from "../components/collections/CreateCollectionModal";
import { CreateSmartCollectionModal } from "../components/collections/CreateSmartCollectionModal";
import { GridSkeleton } from "../components/ui/LoadingSkeleton";

const SOURCE_COLORS: Record<string, string> = {
  ao3: "from-red-700 to-red-900",
  ffnet: "from-blue-700 to-blue-900",
  wattpad: "from-orange-600 to-orange-800",
  fimfiction: "from-green-700 to-green-900",
  scribblehub: "from-purple-700 to-purple-900",
};

function CollectionCard({ collection, onToggleFavourite }: { collection: Collection; onToggleFavourite: (id: number) => void }) {
  const gradient = collection.collection_type === "smart"
    ? "from-purple-600 to-purple-900"
    : collection.collection_type === "source" && collection.source_site
      ? SOURCE_COLORS[collection.source_site] || "from-gray-700 to-gray-900"
      : "from-indigo-700 to-indigo-900";

  const meta = collection.metadata;

  return (
    <Link
      to={`/collections/${collection.id}?from=/library/collections`}
      className="block rounded-xl overflow-hidden border border-gray-200 dark:border-gray-700 hover:border-indigo-300 dark:hover:border-indigo-600 transition-colors bg-white dark:bg-gray-800"
    >
      <div className={`h-24 bg-gradient-to-br ${gradient} flex items-end px-4 pb-3 relative overflow-hidden`}>
        {collection.cover_image_url && (
          <>
            <img
              src={collection.cover_image_url}
              alt=""
              className="absolute inset-0 w-full h-full object-cover"
              style={{ imageRendering: "auto" }}
              loading="lazy"
            />
            <div className="absolute inset-0 bg-gradient-to-t from-black/60 to-transparent" />
          </>
        )}
        <div className="relative z-10 w-full">
          <div className="flex items-start justify-between">
            <div className="min-w-0 flex-1">
              {collection.collection_type === "smart" ? (
                <span className="inline-flex items-center gap-1 px-1.5 py-0.5 text-[10px] rounded bg-black/40 text-white mb-1">
                  <Sparkles className="h-2.5 w-2.5" />
                  Smart
                </span>
              ) : collection.collection_type === "source" ? (
                <span className="inline-block px-1.5 py-0.5 text-[10px] rounded bg-black/40 text-white mb-1">
                  {collection.source_site?.toUpperCase()}
                </span>
              ) : (
                <span className="inline-block px-1.5 py-0.5 text-[10px] rounded bg-black/40 text-white mb-1">
                  User
                </span>
              )}
              <h3 className="text-white font-bold text-base leading-tight drop-shadow-sm truncate">
                {collection.name}
              </h3>
            </div>
            <button
              onClick={(e) => {
                e.preventDefault();
                e.stopPropagation();
                onToggleFavourite(collection.id);
              }}
              className="shrink-0 ml-2 p-1 rounded-full hover:bg-black/20 transition-colors"
              title={collection.is_favourite ? "Remove from favourites" : "Add to favourites"}
            >
              <Heart
                className={`h-4 w-4 ${collection.is_favourite ? "fill-red-500 text-red-500" : "text-white/70 hover:text-white"}`}
              />
            </button>
          </div>
        </div>
      </div>

      <div className="p-3 space-y-1.5">
        {collection.description && (
          <p className="text-xs text-gray-500 dark:text-gray-400 line-clamp-2">
            {collection.description}
          </p>
        )}

        <div className="flex flex-wrap gap-x-3 gap-y-0.5 text-xs text-gray-500 dark:text-gray-400">
          {meta?.work_count != null && (
            <span>{meta.work_count} works</span>
          )}
          {meta?.word_count != null && (
            <span>{meta.word_count.toLocaleString()} words</span>
          )}
          {meta?.is_complete != null && (
            <span>{meta.is_complete ? "Complete" : "In Progress"}</span>
          )}
          {!meta && (
            <span>{collection.fic_count} fic{collection.fic_count !== 1 ? "s" : ""}</span>
          )}
        </div>
      </div>
    </Link>
  );
}

export function CollectionsPage() {
  const [showCreate, setShowCreate] = useState(false);
  const [showCreateSmart, setShowCreateSmart] = useState(false);
  const [showDropdown, setShowDropdown] = useState(false);
  const dropdownRef = useRef<HTMLDivElement>(null);
  const queryClient = useQueryClient();

  useEffect(() => {
    const handler = (e: MouseEvent) => {
      if (dropdownRef.current && !dropdownRef.current.contains(e.target as Node)) {
        setShowDropdown(false);
      }
    };
    document.addEventListener("mousedown", handler);
    return () => document.removeEventListener("mousedown", handler);
  }, []);

  const { data: collections = [], isLoading } = useQuery({
    queryKey: ["collections"],
    queryFn: () => getCollections(),
  });

  const favouriteMutation = useMutation({
    mutationFn: (id: number) => toggleCollectionFavourite(id),
    onMutate: async (id) => {
      await queryClient.cancelQueries({ queryKey: ["collections"] });
      const prev = queryClient.getQueryData<Collection[]>(["collections"]);

      queryClient.setQueryData<Collection[]>(["collections"], (old) =>
        old?.map((c) => c.id === id ? { ...c, is_favourite: !c.is_favourite } : c)
      );

      return { prev };
    },
    onError: (_err, _id, context) => {
      if (context?.prev) queryClient.setQueryData(["collections"], context.prev);
    },
    onSettled: () => {
      queryClient.invalidateQueries({ queryKey: ["collections"] });
    },
  });

  const favouriteCollections = collections.filter(
    (c: Collection) => c.is_favourite
  );
  const sourceCollections = collections.filter(
    (c: Collection) => c.collection_type === "source" && !c.is_favourite
  );
  const userCollections = collections.filter(
    (c: Collection) => c.collection_type === "user" && !c.is_favourite
  );
  const smartCollections = collections.filter(
    (c: Collection) => c.collection_type === "smart" && !c.is_favourite
  );

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-gray-900 dark:text-gray-100">
            Collections
          </h1>
          <p className="text-sm text-gray-500 dark:text-gray-400 mt-1">
            {collections.length} collection{collections.length !== 1 ? "s" : ""}
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Link
            to="/settings/collections"
            className="p-2 rounded-lg text-gray-400 hover:text-gray-600 dark:hover:text-gray-300 hover:bg-gray-100 dark:hover:bg-gray-700 transition-colors"
            title="Manage collections"
          >
            <Settings className="h-5 w-5" />
          </Link>
          <div className="relative" ref={dropdownRef}>
            <button
              onClick={() => setShowDropdown(!showDropdown)}
              className="flex items-center gap-2 px-4 py-2 text-sm font-medium text-white bg-indigo-600 rounded-lg hover:bg-indigo-700 transition-colors"
            >
              <Plus className="h-4 w-4" />
              New Collection
              <ChevronDown className="h-3.5 w-3.5" />
            </button>
            {showDropdown && (
              <div className="absolute right-0 mt-1 w-52 bg-white dark:bg-gray-800 rounded-lg shadow-lg border border-gray-200 dark:border-gray-700 z-20 py-1">
                <button
                  onClick={() => { setShowDropdown(false); setShowCreate(true); }}
                  className="w-full flex items-center gap-2 px-4 py-2.5 text-sm text-gray-700 dark:text-gray-300 hover:bg-gray-50 dark:hover:bg-gray-700"
                >
                  <FolderOpen className="h-4 w-4" />
                  Manual Collection
                </button>
                <button
                  onClick={() => { setShowDropdown(false); setShowCreateSmart(true); }}
                  className="w-full flex items-center gap-2 px-4 py-2.5 text-sm text-purple-700 dark:text-purple-300 hover:bg-gray-50 dark:hover:bg-gray-700"
                >
                  <Sparkles className="h-4 w-4" />
                  Smart Collection
                </button>
              </div>
            )}
          </div>
        </div>
      </div>

      {isLoading ? (
        <GridSkeleton cards={6} />
      ) : collections.length === 0 ? (
        <div className="text-center py-16 bg-white dark:bg-gray-800 border border-gray-200 dark:border-gray-700 rounded-lg">
          <FolderOpen className="h-12 w-12 text-gray-300 dark:text-gray-600 mx-auto mb-4" />
          <p className="text-gray-500 dark:text-gray-400 mb-4">
            No collections yet. Create one or import a fic from a series.
          </p>
          <button
            onClick={() => setShowCreate(true)}
            className="inline-flex items-center gap-2 px-4 py-2 text-sm font-medium text-white bg-indigo-600 rounded-lg hover:bg-indigo-700 transition-colors"
          >
            <Plus className="h-4 w-4" />
            New Collection
          </button>
        </div>
      ) : (
        <>
          {favouriteCollections.length > 0 && (
            <div>
              <h2 className="text-sm font-semibold uppercase tracking-wider text-gray-400 dark:text-gray-500 mb-3">
                Favourites
              </h2>
              <div className="grid gap-3 grid-cols-2 sm:grid-cols-3 lg:grid-cols-4 xl:grid-cols-5">
                {favouriteCollections.map((col: Collection) => (
                  <CollectionCard key={col.id} collection={col} onToggleFavourite={(id) => favouriteMutation.mutate(id)} />
                ))}
              </div>
            </div>
          )}

          {sourceCollections.length > 0 && (
            <div>
              <h2 className="text-sm font-semibold uppercase tracking-wider text-gray-400 dark:text-gray-500 mb-3">
                Source Collections
              </h2>
              <div className="grid gap-3 grid-cols-2 sm:grid-cols-3 lg:grid-cols-4 xl:grid-cols-5">
                {sourceCollections.map((col: Collection) => (
                  <CollectionCard key={col.id} collection={col} onToggleFavourite={(id) => favouriteMutation.mutate(id)} />
                ))}
              </div>
            </div>
          )}

          {smartCollections.length > 0 && (
            <div>
              <h2 className="text-sm font-semibold uppercase tracking-wider text-purple-500 dark:text-purple-400 mb-3 flex items-center gap-1.5">
                <Sparkles className="h-3.5 w-3.5" />
                Smart Collections
              </h2>
              <div className="grid gap-3 grid-cols-2 sm:grid-cols-3 lg:grid-cols-4 xl:grid-cols-5">
                {smartCollections.map((col: Collection) => (
                  <CollectionCard key={col.id} collection={col} onToggleFavourite={(id) => favouriteMutation.mutate(id)} />
                ))}
              </div>
            </div>
          )}

          {userCollections.length > 0 && (
            <div>
              <h2 className="text-sm font-semibold uppercase tracking-wider text-gray-400 dark:text-gray-500 mb-3">
                Your Collections
              </h2>
              <div className="grid gap-3 grid-cols-2 sm:grid-cols-3 lg:grid-cols-4 xl:grid-cols-5">
                {userCollections.map((col: Collection) => (
                  <CollectionCard key={col.id} collection={col} onToggleFavourite={(id) => favouriteMutation.mutate(id)} />
                ))}
              </div>
            </div>
          )}
        </>
      )}

      {showCreate && (
        <CreateCollectionModal
          onClose={() => setShowCreate(false)}
        />
      )}

      {showCreateSmart && (
        <CreateSmartCollectionModal
          onClose={() => setShowCreateSmart(false)}
        />
      )}
    </div>
  );
}

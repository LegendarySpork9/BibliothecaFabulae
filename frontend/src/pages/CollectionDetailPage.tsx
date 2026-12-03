import {
  ArrowLeft,
  ExternalLink,
  Heart,
  ImagePlus,
  Pencil,
  Trash2,
  X,
} from "lucide-react";
import { useContext, useState } from "react";
import { Link, useNavigate, useParams, useSearchParams } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { FicCard } from "../components/fics/FicCard";
import { GridSkeleton } from "../components/ui/LoadingSkeleton";
import { ToastContext } from "../contexts/ToastContext";
import {
  deleteCollection,
  getCollection,
  getCollectionFics,
  removeFicFromCollection,
  toggleCollectionFavourite,
  updateCollection,
  uploadCollectionCover,
} from "../api/collections";

export function CollectionDetailPage() {
  const { collectionId } = useParams<{ collectionId: string }>();
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const { showToast } = useContext(ToastContext);
  const backTo = searchParams.get("from") || "/library";
  const queryClient = useQueryClient();
  const [page, setPage] = useState(0);
  const [showDeleteConfirm, setShowDeleteConfirm] = useState(false);
  const [editing, setEditing] = useState(false);
  const [editName, setEditName] = useState("");
  const [editDescription, setEditDescription] = useState("");
  const pageSize = 24;

  const { data: collection, isLoading: loadingCollection } = useQuery({
    queryKey: ["collection", collectionId],
    queryFn: () => getCollection(Number(collectionId)),
    enabled: !!collectionId,
    staleTime: 0,
  });

  const { data: ficsData, isLoading: loadingFics } = useQuery({
    queryKey: ["collection-fics", collectionId, page],
    queryFn: () =>
      getCollectionFics(Number(collectionId), {
        limit: pageSize,
        offset: page * pageSize,
      }),
    enabled: !!collectionId,
  });

  const deleteMutation = useMutation({
    mutationFn: () => deleteCollection(Number(collectionId)),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["collections"] });
      showToast("Collection deleted", "success");
      navigate("/library");
    },
    onError: () => showToast("Failed to delete collection", "error"),
  });

  const updateMutation = useMutation({
    mutationFn: () =>
      updateCollection(Number(collectionId), {
        name: editName,
        description: editDescription || undefined,
      }),
    onSuccess: () => {
      setEditing(false);
      queryClient.invalidateQueries({ queryKey: ["collection", collectionId] });
      queryClient.invalidateQueries({ queryKey: ["collections"] });
      showToast("Collection updated", "success");
    },
    onError: () => showToast("Failed to update collection", "error"),
  });

  const coverUploadMutation = useMutation({
    mutationFn: (file: File) => uploadCollectionCover(Number(collectionId), file),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["collection", collectionId] });
      queryClient.invalidateQueries({ queryKey: ["collections"] });
      showToast("Cover image uploaded", "success");
    },
    onError: () => showToast("Failed to upload cover image", "error"),
  });

  const favouriteMutation = useMutation({
    mutationFn: () => toggleCollectionFavourite(Number(collectionId)),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["collection", collectionId] });
      queryClient.invalidateQueries({ queryKey: ["collections"] });
    },
  });

  const removeFicMutation = useMutation({
    mutationFn: (ficId: number) =>
      removeFicFromCollection(Number(collectionId), ficId),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["collection-fics"] });
      queryClient.invalidateQueries({ queryKey: ["collection", collectionId] });
      queryClient.invalidateQueries({ queryKey: ["collections"] });
    },
    onError: () => showToast("Failed to remove fic", "error"),
  });

  const isLoading = loadingCollection || loadingFics;

  if (loadingCollection) {
    return <GridSkeleton cards={6} />;
  }

  if (!collection) {
    return (
      <div className="text-center py-12 text-red-500">
        Collection not found.
      </div>
    );
  }

  const fics = ficsData?.items || [];
  const total = ficsData?.total || 0;
  const totalPages = Math.ceil(total / pageSize);

  return (
    <div className="space-y-6">
      <div className="flex items-center gap-4">
        <Link
          to={backTo}
          className="p-1 rounded text-gray-400 hover:text-gray-600 dark:hover:text-gray-300"
        >
          <ArrowLeft className="h-5 w-5" />
        </Link>
        <div className="flex-1">
          {editing ? (
            <div className="space-y-2">
              <input
                type="text"
                value={editName}
                onChange={(e) => setEditName(e.target.value)}
                className="w-full rounded-lg border border-gray-300 dark:border-gray-600 bg-white dark:bg-gray-700 px-3 py-2 text-lg font-bold text-gray-900 dark:text-gray-100 focus:outline-none focus:ring-2 focus:ring-indigo-500"
              />
              <input
                type="text"
                value={editDescription}
                onChange={(e) => setEditDescription(e.target.value)}
                placeholder="Description (optional)"
                className="w-full rounded-lg border border-gray-300 dark:border-gray-600 bg-white dark:bg-gray-700 px-3 py-2 text-sm text-gray-900 dark:text-gray-100 focus:outline-none focus:ring-2 focus:ring-indigo-500"
              />
              <div className="flex gap-2">
                <button
                  onClick={() => updateMutation.mutate()}
                  disabled={!editName.trim() || updateMutation.isPending}
                  className="px-3 py-1 text-sm font-medium text-white bg-indigo-600 rounded-lg hover:bg-indigo-700 disabled:opacity-50 transition-colors"
                >
                  Save
                </button>
                <button
                  onClick={() => setEditing(false)}
                  className="px-3 py-1 text-sm font-medium text-gray-700 dark:text-gray-300 bg-gray-100 dark:bg-gray-700 rounded-lg hover:bg-gray-200 dark:hover:bg-gray-600 transition-colors"
                >
                  Cancel
                </button>
              </div>
            </div>
          ) : (
            <div>
              {collection.cover_image_url && (
                <img
                  src={collection.cover_image_url}
                  alt=""
                  className="w-full h-32 object-cover rounded-lg mb-3"
                />
              )}
              <h1 className="text-2xl font-bold text-gray-900 dark:text-gray-100">
                {collection.name}
              </h1>
              {collection.description && (
                <p className="text-sm text-gray-500 dark:text-gray-400 mt-1">
                  {collection.description}
                </p>
              )}
              <div className="flex items-center gap-2 mt-1">
                {collection.collection_type === "source" && (
                  <span className="inline-block px-2 py-0.5 text-xs rounded-full bg-gray-100 dark:bg-gray-700 text-gray-600 dark:text-gray-300">
                    {collection.source_site?.toUpperCase()}
                  </span>
                )}
                {collection.source_url && (
                  <a
                    href={collection.source_url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="text-indigo-600 dark:text-indigo-400 hover:underline text-xs flex items-center gap-1"
                  >
                    <ExternalLink className="h-3 w-3" />
                    Source
                  </a>
                )}
              </div>
              {collection.metadata && (
                <div className="flex flex-wrap items-center gap-x-4 gap-y-1 mt-2 text-xs text-gray-500 dark:text-gray-400">
                  {collection.metadata.creator && (
                    <span>by <span className="text-gray-700 dark:text-gray-300">{collection.metadata.creator}</span></span>
                  )}
                  {collection.metadata.work_count != null && (
                    <span>{collection.metadata.work_count} works</span>
                  )}
                  {collection.metadata.word_count != null && (
                    <span>{collection.metadata.word_count.toLocaleString()} words</span>
                  )}
                  {collection.metadata.is_complete != null && (
                    <span>{collection.metadata.is_complete ? "Complete" : "In Progress"}</span>
                  )}
                  {collection.metadata.bookmarks != null && (
                    <span>{collection.metadata.bookmarks.toLocaleString()} bookmarks</span>
                  )}
                  {collection.metadata.date_begun && (
                    <span>Begun: {collection.metadata.date_begun}</span>
                  )}
                  {collection.metadata.date_updated && (
                    <span>Updated: {collection.metadata.date_updated}</span>
                  )}
                </div>
              )}
            </div>
          )}
        </div>
        {!editing && (
          <div className="flex items-center gap-2">
            <button
              onClick={() => favouriteMutation.mutate()}
              className="p-2 rounded text-gray-400 hover:text-red-500 transition-colors"
              title={collection.is_favourite ? "Remove from favourites" : "Add to favourites"}
            >
              <Heart
                className={`h-5 w-5 ${collection.is_favourite ? "fill-red-500 text-red-500" : ""}`}
              />
            </button>
            {collection.collection_type === "user" && (
              <>
                <label
                  className="p-2 rounded text-gray-400 hover:text-indigo-600 dark:hover:text-indigo-400 cursor-pointer"
                  title="Upload cover image"
                >
                  <ImagePlus className="h-5 w-5" />
                  <input
                    type="file"
                    accept="image/*"
                    className="hidden"
                    onChange={(e) => {
                      const file = e.target.files?.[0];
                      if (file) coverUploadMutation.mutate(file);
                      e.target.value = "";
                    }}
                  />
                </label>
                <button
                  onClick={() => {
                    setEditName(collection.name);
                    setEditDescription(collection.description || "");
                    setEditing(true);
                  }}
                  className="p-2 rounded text-gray-400 hover:text-indigo-600 dark:hover:text-indigo-400"
                  title="Edit collection"
                >
                  <Pencil className="h-5 w-5" />
                </button>
                <button
                  onClick={() => setShowDeleteConfirm(true)}
                  className="p-2 rounded text-red-400 hover:text-red-600"
                  title="Delete collection"
                >
                  <Trash2 className="h-5 w-5" />
                </button>
              </>
            )}
          </div>
        )}
      </div>

      {isLoading ? (
        <GridSkeleton cards={6} />
      ) : fics.length === 0 ? (
        <div className="text-center py-16 bg-white dark:bg-gray-800 border border-gray-200 dark:border-gray-700 rounded-lg">
          <p className="text-gray-500 dark:text-gray-400">
            This collection is empty.
          </p>
        </div>
      ) : (
        <>
          <div className="grid gap-4 grid-cols-1 sm:grid-cols-2 lg:grid-cols-3">
            {fics.map((fic: any) => (
              <div key={fic.id} className="relative group">
                {fic.position != null && (
                  <span className="absolute -top-2 -left-2 z-10 flex h-6 min-w-[1.5rem] items-center justify-center rounded-full bg-indigo-600 text-white text-xs font-bold px-1.5">
                    {fic.position}
                  </span>
                )}
                <FicCard fic={fic} fromPath={`/collections/${collectionId}`} />
                {collection.collection_type === "user" && (
                  <button
                    onClick={(e) => {
                      e.preventDefault();
                      e.stopPropagation();
                      removeFicMutation.mutate(fic.id);
                    }}
                    className="absolute top-2 right-2 p-1 rounded bg-red-500/80 text-white opacity-0 group-hover:opacity-100 transition-opacity hover:bg-red-600"
                    title="Remove from collection"
                  >
                    <X className="h-3.5 w-3.5" />
                  </button>
                )}
              </div>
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

      {showDeleteConfirm && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50">
          <div className="bg-white dark:bg-gray-800 rounded-lg shadow-xl w-full max-w-sm mx-4 p-6">
            <h3 className="text-lg font-semibold text-gray-900 dark:text-gray-100 mb-2">
              Delete Collection
            </h3>
            <p className="text-sm text-gray-600 dark:text-gray-400 mb-6">
              Are you sure you want to delete &ldquo;{collection.name}&rdquo;?
              The fics in this collection will not be deleted.
            </p>
            <div className="flex justify-end gap-3">
              <button
                onClick={() => setShowDeleteConfirm(false)}
                className="px-4 py-2 text-sm font-medium text-gray-700 dark:text-gray-300 bg-gray-100 dark:bg-gray-700 rounded-md hover:bg-gray-200 dark:hover:bg-gray-600 transition-colors"
              >
                Cancel
              </button>
              <button
                onClick={() => {
                  setShowDeleteConfirm(false);
                  deleteMutation.mutate();
                }}
                disabled={deleteMutation.isPending}
                className="px-4 py-2 text-sm font-medium text-white bg-red-600 rounded-md hover:bg-red-700 disabled:opacity-50 transition-colors"
              >
                Delete
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

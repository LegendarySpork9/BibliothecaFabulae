import {
  AlertTriangle,
  ArrowLeft,
  BookOpen,
  BookOpenCheck,
  Clock,
  Download,
  ExternalLink,
  FolderPlus,
  Heart,
  Printer,
  RefreshCw,
  Tags,
  Trash2,
} from "lucide-react";
import { useContext, useEffect, useState } from "react";
import { Link, useNavigate, useParams, useSearchParams } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { AddToCollectionModal } from "../components/collections/AddToCollectionModal";
import { DetailSkeleton } from "../components/ui/LoadingSkeleton";
import { PrintExportModal } from "../components/fics/PrintExportModal";
import { TagManageModal } from "../components/fics/TagManageModal";
import { ToastContext } from "../contexts/ToastContext";
import {
  checkFicUpdate,
  deleteFic,
  downloadEpub,
  getFic,
  getUpdateStatus,
  toggleFavourite,
} from "../api/fics";

const LANGUAGE_NAMES: Record<string, string> = {
  en: "English",
  es: "Spanish",
  fr: "French",
  de: "German",
  it: "Italian",
  pt: "Portuguese",
  ru: "Russian",
  zh: "Chinese",
  ja: "Japanese",
  ko: "Korean",
  pl: "Polish",
  nl: "Dutch",
  sv: "Swedish",
  fi: "Finnish",
  da: "Danish",
  no: "Norwegian",
  hu: "Hungarian",
  cs: "Czech",
  tr: "Turkish",
  ar: "Arabic",
  he: "Hebrew",
  hi: "Hindi",
  th: "Thai",
  vi: "Vietnamese",
  id: "Indonesian",
  uk: "Ukrainian",
  ro: "Romanian",
  el: "Greek",
  bg: "Bulgarian",
  hr: "Croatian",
  sk: "Slovak",
  sl: "Slovenian",
  lt: "Lithuanian",
  lv: "Latvian",
  et: "Estonian",
  tl: "Filipino",
  ms: "Malay",
};

function getLanguageName(code: string | null | undefined): string | null {
  if (!code) {
    return null;
  }

  return LANGUAGE_NAMES[code.toLowerCase()] || code;
}

function formatDateTime(value: string | null | undefined): string {
  if (!value) {
    return "—";
  }

  const hasTime = /T\d{2}:|\s\d{2}:/.test(value);

  const d = new Date(value);

  if (isNaN(d.getTime())) {
    return value;
  }

  return hasTime
    ? d.toLocaleDateString() + " " + d.toLocaleTimeString()
    : d.toLocaleDateString();
}

type BadgeColor = "gray" | "red" | "yellow" | "orange" | "purple" | "blue" | "pink" | "green" | "indigo" | "cyan";

const badgeStyles: Record<BadgeColor, string> = {
  gray: "bg-gray-100 dark:bg-gray-700 text-gray-600 dark:text-gray-300",
  red: "bg-red-100 dark:bg-red-900/40 text-red-700 dark:text-red-300",
  yellow: "bg-yellow-100 dark:bg-yellow-900/40 text-yellow-700 dark:text-yellow-300",
  orange: "bg-orange-100 dark:bg-orange-900/40 text-orange-700 dark:text-orange-300",
  purple: "bg-purple-100 dark:bg-purple-900/40 text-purple-700 dark:text-purple-300",
  blue: "bg-blue-100 dark:bg-blue-900/40 text-blue-700 dark:text-blue-300",
  pink: "bg-pink-100 dark:bg-pink-900/40 text-pink-700 dark:text-pink-300",
  green: "bg-green-100 dark:bg-green-900/40 text-green-700 dark:text-green-300",
  indigo: "bg-indigo-100 dark:bg-indigo-900/40 text-indigo-700 dark:text-indigo-300",
  cyan: "bg-cyan-100 dark:bg-cyan-900/40 text-cyan-700 dark:text-cyan-300",
};

function Badge({ text, color }: { text: string; color: BadgeColor }) {
  return (
    <span className={`inline-block px-2 py-0.5 text-xs rounded-full ${badgeStyles[color]}`}>
      {text}
    </span>
  );
}

function TagRow({ label, items, color }: { label: string; items: string[]; color: BadgeColor }) {
  if (items.length === 0) {
    return null;
  }

  return (
    <div className="flex gap-3 items-baseline">
      <span className="text-gray-500 dark:text-gray-400 w-32 shrink-0 text-right text-sm leading-5">
        {label}:
      </span>
      <div className="flex flex-wrap gap-1.5">
        {items.map((item) => (
          <Badge key={item} text={item} color={color} />
        ))}
      </div>
    </div>
  );
}

const GENDER_OPTIONS = ["Male", "Female", "Non-binary"] as const;

function CharacterEditModal({
  character,
  onSave,
  onClose,
}: {
  character: { id: number; name: string; gender: string | null };
  onSave: (charId: number, gender: string | null, voiceProfileId: number | null) => void;
  onClose: () => void;
}) {
  const [selected, setSelected] = useState<string>(character.gender ?? "");
  const [voiceProfileId, setVoiceProfileId] = useState<number | null>(null);
  const [profiles, setProfiles] = useState<{ id: number; name: string }[]>([]);
  const [loadedAssignment, setLoadedAssignment] = useState(false);

  useEffect(() => {
    import("../api/voiceProfiles").then(async (mod) => {
      mod.listVoiceProfiles().then((p) => setProfiles(p));
      try {
        const all = await mod.getAllCharacterVoices();
        const match = all.find((a) => a.character_id === character.id);
        if (match?.voice_profile_id) setVoiceProfileId(match.voice_profile_id);
      } catch { /* no assignment */ }
      setLoadedAssignment(true);
    });
  }, [character.id]);

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 backdrop-blur-sm" onClick={onClose}>
      <div
        className="bg-gray-800 rounded-xl shadow-xl w-full max-w-sm mx-4 border border-gray-700"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="px-5 py-4 border-b border-gray-700">
          <h3 className="text-sm font-semibold text-gray-100">Edit Character</h3>
          <p className="text-xs text-gray-400 mt-0.5">{character.name}</p>
        </div>
        <div className="p-4 space-y-4">
          <div>
            <p className="text-xs font-medium text-gray-400 mb-2">Gender</p>
            <div className="space-y-1.5">
              {[{ value: "", label: "Unknown" }, ...GENDER_OPTIONS.map((g) => ({ value: g, label: g }))].map((opt) => (
                <button
                  key={opt.value}
                  onClick={() => setSelected(opt.value)}
                  className={`w-full text-left px-3 py-2 text-sm rounded-lg transition-colors ${
                    selected === opt.value
                      ? "bg-indigo-600 text-white"
                      : "bg-gray-700 text-gray-300 hover:bg-gray-600"
                  }`}
                >
                  {opt.label}
                </button>
              ))}
            </div>
          </div>

          <div>
            <p className="text-xs font-medium text-gray-400 mb-2">Voice Profile</p>
            {loadedAssignment ? (
              <>
                <select
                  value={voiceProfileId ?? ""}
                  onChange={(e) => setVoiceProfileId(e.target.value ? Number(e.target.value) : null)}
                  className="w-full px-3 py-2 bg-gray-700 border border-gray-600 rounded-lg text-sm text-gray-100 focus:ring-2 focus:ring-indigo-500 focus:border-transparent"
                >
                  <option value="">No voice profile</option>
                  {profiles.map((p) => (
                    <option key={p.id} value={p.id}>{p.name}</option>
                  ))}
                </select>
                {profiles.length === 0 && (
                  <p className="text-xs text-gray-500 mt-1">
                    No profiles yet.{" "}
                    <Link to="/settings/voices" className="text-indigo-400 hover:text-indigo-300">
                      Create one
                    </Link>
                  </p>
                )}
              </>
            ) : (
              <div className="w-full h-10 rounded-lg bg-gray-700 animate-pulse" />
            )}
          </div>
        </div>
        <div className="px-4 pb-4 flex gap-2">
          <button
            onClick={onClose}
            className="flex-1 px-3 py-2 text-sm rounded-lg bg-gray-700 text-gray-300 hover:bg-gray-600 transition-colors"
          >
            Cancel
          </button>
          <button
            onClick={() => onSave(character.id, selected || null, voiceProfileId)}
            className="flex-1 px-3 py-2 text-sm rounded-lg bg-indigo-600 text-white hover:bg-indigo-500 transition-colors"
          >
            Save
          </button>
        </div>
      </div>
    </div>
  );
}

function CharacterRow({ characters }: { characters: { id: number; name: string; gender: string | null }[] }) {
  const [editingChar, setEditingChar] = useState<{ id: number; name: string; gender: string | null } | null>(null);
  const queryClient = useQueryClient();

  if (characters.length === 0) return null;

  const handleSave = async (charId: number, gender: string | null, voiceProfileId: number | null) => {
    const { updateCharacterGender } = await import("../api/dialogue");
    await updateCharacterGender(charId, gender);

    const { assignVoiceToCharacter, removeCharacterVoice } = await import("../api/voiceProfiles");
    if (voiceProfileId) {
      await assignVoiceToCharacter(charId, voiceProfileId);
    } else {
      await removeCharacterVoice(charId).catch(() => {});
    }

    setEditingChar(null);
    queryClient.invalidateQueries({ queryKey: ["fic"] });
  };

  return (
    <>
      <div className="flex gap-3 items-baseline">
        <span className="text-gray-500 dark:text-gray-400 w-32 shrink-0 text-right text-sm leading-5">
          Characters:
        </span>
        <div className="flex flex-wrap gap-1.5">
          {characters.map((char) => (
            <button
              key={char.id}
              onClick={() => setEditingChar(char)}
              className="inline-block px-2 py-0.5 text-xs rounded-full cursor-pointer transition-colors bg-blue-100 dark:bg-blue-900/40 text-blue-700 dark:text-blue-300 hover:bg-blue-200 dark:hover:bg-blue-800/40"
              title={`${char.name} — ${char.gender ?? "Unknown gender"} (click to edit)`}
            >
              {char.name}
            </button>
          ))}
        </div>
      </div>

      {editingChar && (
        <CharacterEditModal
          character={editingChar}
          onSave={handleSave}
          onClose={() => setEditingChar(null)}
        />
      )}
    </>
  );
}

export function FicDetailPage() {
  const { ficId } = useParams<{ ficId: string }>();
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const { showToast } = useContext(ToastContext);
  const queryClient = useQueryClient();
  const backTo = searchParams.get("from") || "/library";

  useEffect(() => {
    window.scrollTo(0, 0);
  }, [ficId]);
  const [showDeleteConfirm, setShowDeleteConfirm] = useState(false);
  const [showTagModal, setShowTagModal] = useState(false);
  const [showCollectionModal, setShowCollectionModal] = useState(false);
  const [showPrintModal, setShowPrintModal] = useState(false);
  const [checkStarted, setCheckStarted] = useState(false);
  const [serverConfirmedRunning, setServerConfirmedRunning] = useState(false);

  const { data: updateStatus } = useQuery({
    queryKey: ["update-status"],
    queryFn: getUpdateStatus,
    refetchInterval: 3000,
  });

  const isCheckRunningOnServer = updateStatus?.bulk_running ||
    updateStatus?.checking_fic_ids?.includes(Number(ficId));

  if (isCheckRunningOnServer && !serverConfirmedRunning) {
    setServerConfirmedRunning(true);
  }

  if (checkStarted && serverConfirmedRunning && !isCheckRunningOnServer) {
    setCheckStarted(false);
    setServerConfirmedRunning(false);
    queryClient.invalidateQueries({ queryKey: ["fic", ficId] });
    showToast("Update check complete", "success");
  }

  const isCheckBlocked = checkStarted || isCheckRunningOnServer;

  const { data: fic, isLoading, error } = useQuery({
    queryKey: ["fic", ficId],
    queryFn: () => getFic(Number(ficId)),
    enabled: !!ficId,
    staleTime: 0,
  });

  const updateCheckMutation = useMutation({
    mutationFn: () => checkFicUpdate(Number(ficId)),
    onMutate: () => {
      setCheckStarted(true);
      setServerConfirmedRunning(false);
    },
    onSuccess: () => {
      showToast("Update check started — you'll be notified of any changes", "success");
    },
    onError: () => {
      showToast("Failed to start update check", "error");
    },
  });

  const favouriteMutation = useMutation({
    mutationFn: () => toggleFavourite(Number(ficId)),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["fic", ficId] });
      queryClient.invalidateQueries({ queryKey: ["fics"] });
    },
    onError: () => {
      showToast("Failed to update favourite", "error");
    },
  });

  const deleteMutation = useMutation({
    mutationFn: () => deleteFic(Number(ficId)),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["fics"] });
      showToast("Fic removed from archive", "success");
      navigate("/library");
    },
    onError: () => {
      showToast("Failed to delete fic", "error");
    },
  });

  if (isLoading) {
    return <DetailSkeleton />;
  }

  if (error || !fic) {
    return (
      <div className="text-center py-12 text-red-500">
        Failed to load fic.
      </div>
    );
  }

  const categories = fic.categories ? fic.categories.split(",").map((s) => s.trim()).filter(Boolean) : [];

  return (
    <div className="space-y-6">
      <div className="flex items-center gap-4">
        <Link
          to={backTo}
          className="p-1 rounded text-gray-400 hover:text-gray-600 dark:hover:text-gray-300"
        >
          <ArrowLeft className="h-5 w-5" />
        </Link>
        <h1 className="text-2xl font-bold text-gray-900 dark:text-gray-100 flex-1">
          {fic.title}
        </h1>
      </div>

      <div className="bg-white dark:bg-gray-800 border border-gray-200 dark:border-gray-700 rounded-lg p-6 space-y-4">
        <div className="flex items-start justify-between">
          <div>
            <p className="text-gray-600 dark:text-gray-400">
              by {fic.authors.map((a) => a.name).join(", ") || "Unknown Author"}
            </p>
            <div className="flex flex-wrap items-center gap-1.5 mt-2">
              <Badge text={fic.source_site.toUpperCase()} color="gray" />
              {fic.rating && <Badge text={fic.rating} color="red" />}
              {fic.warnings && <Badge text={fic.warnings} color="orange" />}
              {fic.is_complete ? (
                <Badge text="Complete" color="green" />
              ) : (
                <span className="inline-flex items-center gap-1 px-2 py-0.5 text-xs rounded-full bg-yellow-100 dark:bg-yellow-900/40 text-yellow-700 dark:text-yellow-300">
                  <Clock className="h-3 w-3" /> In Progress
                </span>
              )}
              {!fic.is_source_available && (
                <span className="inline-flex items-center gap-1 px-2 py-0.5 text-xs rounded-full bg-amber-100 dark:bg-amber-900/40 text-amber-700 dark:text-amber-300">
                  <AlertTriangle className="h-3 w-3" /> Unavailable
                </span>
              )}
            </div>
          </div>

          <div className="flex items-center gap-2">
            <button
              onClick={() => favouriteMutation.mutate()}
              disabled={favouriteMutation.isPending}
              className="p-2 rounded hover:bg-gray-100 dark:hover:bg-gray-700 transition-colors disabled:opacity-50"
              title={fic.is_favourite ? "Remove from favourites" : "Add to favourites"}
            >
              <Heart
                className={`h-5 w-5 ${
                  fic.is_favourite
                    ? "fill-red-500 text-red-500"
                    : "text-gray-400 hover:text-red-400"
                }`}
              />
            </button>
            {fic.epub_path && (
              <button
                onClick={() => downloadEpub(fic.id, fic.title)}
                className="p-2 rounded text-gray-400 hover:text-indigo-600 dark:hover:text-indigo-400"
                title="Download EPUB"
              >
                <Download className="h-5 w-5" />
              </button>
            )}
            <button
              onClick={() => setShowPrintModal(true)}
              className="p-2 rounded text-gray-400 hover:text-indigo-600 dark:hover:text-indigo-400"
              title="Export as PDF"
            >
              <Printer className="h-5 w-5" />
            </button>
            <button
              onClick={() => setShowTagModal(true)}
              className="p-2 rounded text-gray-400 hover:text-indigo-600 dark:hover:text-indigo-400"
              title="Manage tags"
            >
              <Tags className="h-5 w-5" />
            </button>
            <button
              onClick={() => setShowCollectionModal(true)}
              className="p-2 rounded text-gray-400 hover:text-indigo-600 dark:hover:text-indigo-400"
              title="Add to collection"
            >
              <FolderPlus className="h-5 w-5" />
            </button>
            <button
              onClick={() => updateCheckMutation.mutate()}
              disabled={updateCheckMutation.isPending || isCheckBlocked}
              className="p-2 rounded text-gray-400 hover:text-indigo-600 dark:hover:text-indigo-400 disabled:opacity-50 disabled:cursor-not-allowed"
              title={isCheckBlocked ? "Update check already running" : "Check for updates"}
            >
              <RefreshCw className={`h-5 w-5 ${updateCheckMutation.isPending || isCheckBlocked ? "animate-spin" : ""}`} />
            </button>
            <a
              href={fic.source_url}
              target="_blank"
              rel="noopener noreferrer"
              className="p-2 rounded text-gray-400 hover:text-gray-600 dark:hover:text-gray-300"
              title="Open on source site"
            >
              <ExternalLink className="h-5 w-5" />
            </a>
            <button
              onClick={() => setShowDeleteConfirm(true)}
              className="p-2 rounded text-red-400 hover:text-red-600"
              title="Delete fic"
            >
              <Trash2 className="h-5 w-5" />
            </button>
          </div>
        </div>

        {fic.summary && (
          <div className="text-sm text-gray-700 dark:text-gray-300 leading-relaxed space-y-2">
            {fic.summary.split("\n").map((para, i) => (
              <p key={i}>{para}</p>
            ))}
          </div>
        )}

        <div className="space-y-2">
          <TagRow label="Categories" items={categories} color="purple" />
          <TagRow label="Fandoms" items={fic.fandoms.map((f) => f.name)} color="cyan" />
          <TagRow label="Relationships" items={fic.relationships.map((r) => r.name)} color="pink" />
          <CharacterRow characters={fic.characters} />
          <TagRow label="Additional Tags" items={fic.tags.filter((t) => t.tag_type === "source").map((t) => t.name)} color="green" />
          <TagRow label="User Tags" items={fic.tags.filter((t) => t.tag_type === "user_defined").map((t) => t.name)} color="indigo" />

          {fic.collections && fic.collections.length > 0 && (
            <div className="flex gap-3 items-baseline">
              <span className="text-gray-500 dark:text-gray-400 w-32 shrink-0 text-right text-sm leading-5">
                Collections:
              </span>
              <div className="flex flex-wrap gap-1.5">
                {fic.collections.map((col: { id: number; name: string; collection_type: string; source_url: string | null; position: number | null }) => (
                  <Link
                    key={col.id}
                    to={`/collections/${col.id}?from=/library/${fic.id}`}
                    className="inline-block px-2 py-0.5 text-xs rounded-full bg-indigo-100 dark:bg-indigo-900/40 text-indigo-700 dark:text-indigo-300 hover:bg-indigo-200 dark:hover:bg-indigo-800/40 transition-colors"
                  >
                    {col.name}{col.position != null ? ` (#${col.position})` : ""}
                  </Link>
                ))}
              </div>
            </div>
          )}
        </div>

        <div className="space-y-2 text-sm">
          <MetadataRow label="Language" value={getLanguageName(fic.language)} />
          <MetadataRow
            label="Stats"
            value={[
              fic.word_count ? `Words: ${fic.word_count.toLocaleString()}` : null,
              fic.chapter_count != null ? `Chapters: ${fic.chapter_count}` : null,
            ].filter(Boolean).join("  ·  ")}
          />

          <div className="border-t border-gray-100 dark:border-gray-700 pt-2 mt-2" />

          <MetadataRow label="Published" value={formatDateTime(fic.date_published)} />
          <MetadataRow label="Updated" value={formatDateTime(fic.date_updated)} />
          <MetadataRow label="Archived" value={formatDateTime(fic.date_archived)} />
          {fic.date_last_synced && (
            <MetadataRow label="Last Synced" value={formatDateTime(fic.date_last_synced)} />
          )}
        </div>
      </div>

      <div className="flex gap-3">
        <Link
          to={`/library/${fic.id}/read`}
          className="flex items-center gap-2 px-5 py-2.5 text-sm font-medium text-white bg-indigo-600 rounded-lg hover:bg-indigo-700 transition-colors"
        >
          <BookOpenCheck className="h-4 w-4" />
          {fic.reading_status === "reading" ? "Continue Reading" : "Read"}
        </Link>
        {fic.reading_status === "reading" && fic.reading_chapter_index != null && (
          <span className="flex items-center text-sm text-gray-500 dark:text-gray-400">
            Ch. {(fic.reading_chapter_index ?? 0) + 1} of {fic.chapters.length}
          </span>
        )}
      </div>

      <div className="bg-white dark:bg-gray-800 border border-gray-200 dark:border-gray-700 rounded-lg">
        <div className="px-6 py-4 border-b border-gray-200 dark:border-gray-700">
          <h2 className="text-lg font-semibold text-gray-900 dark:text-gray-100 flex items-center gap-2">
            <BookOpen className="h-5 w-5" />
            Chapters
          </h2>
        </div>
        <div className="divide-y divide-gray-100 dark:divide-gray-700">
          {fic.chapters.map((chapter) => (
            <Link
              key={chapter.id}
              to={`/library/${fic.id}/read?chapter=${chapter.chapter_number}`}
              className="px-6 py-3 flex items-center justify-between hover:bg-gray-50 dark:hover:bg-gray-700/50 transition-colors"
            >
              <div>
                <span className="text-sm font-medium text-gray-900 dark:text-gray-100">
                  {chapter.title || `Chapter ${chapter.chapter_number}`}
                </span>
              </div>
              <span className="text-xs text-gray-500 dark:text-gray-400">
                {chapter.word_count?.toLocaleString() || "—"} words
              </span>
            </Link>
          ))}
        </div>
      </div>

      {showCollectionModal && (
        <AddToCollectionModal
          ficId={fic.id}
          ficCollectionIds={(fic.collections || []).map((c: { id: number }) => c.id)}
          onClose={() => setShowCollectionModal(false)}
        />
      )}

      {showTagModal && (
        <TagManageModal
          ficId={fic.id}
          ficTags={fic.tags}
          onClose={() => setShowTagModal(false)}
        />
      )}

      {showPrintModal && (
        <PrintExportModal
          ficId={fic.id}
          ficTitle={fic.title}
          onClose={() => setShowPrintModal(false)}
        />
      )}

      {showDeleteConfirm && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50">
          <div className="bg-white dark:bg-gray-800 rounded-lg shadow-xl w-full max-w-sm mx-4 p-6">
            <h3 className="text-lg font-semibold text-gray-900 dark:text-gray-100 mb-2">
              Delete Fic
            </h3>
            <p className="text-sm text-gray-600 dark:text-gray-400 mb-6">
              Are you sure you want to delete &ldquo;{fic.title}&rdquo; from your archive? This will delete the stored copy from the storage location.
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
                {deleteMutation.isPending ? "Deleting..." : "Delete"}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

function MetadataRow({ label, value }: { label: string; value: string | null | undefined }) {
  if (!value) {
    return null;
  }

  return (
    <div className="flex gap-3">
      <span className="text-gray-500 dark:text-gray-400 w-32 shrink-0 text-right">{label}:</span>
      <span className="text-gray-900 dark:text-gray-100">{value}</span>
    </div>
  );
}

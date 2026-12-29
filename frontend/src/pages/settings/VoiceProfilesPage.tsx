import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  ChevronDown,
  ChevronRight,
  FolderSearch,
  Gamepad2,
  Loader2,
  Mic,
  Play,
  Scissors,
  Search,
  Settings2,
  Square,
  Trash2,
  Upload,
} from "lucide-react";
import { useEffect, useRef, useState } from "react";

import {
  addClipToProfile,
  deleteVoiceProfile,
  getClipAudioBlob,
  listVoiceProfiles,
  removeClipFromProfile,
  updateVoiceProfile,
  uploadVoiceProfile,
  validateClip,
} from "../../api/voiceProfiles";
import {
  approveIsolatedClip,
  extractClipSegment,
  getIsolationResult,
  isolateVocals,
  previewClip,
  searchClips,
} from "../../api/demucs";
import {
  approveGameVoiceBatch,
  cleanupGameExtracts,
  previewGameVoice,
  scanGameDirectory,
  searchGameClips,
  getGameVoiceSources,
  getScanProgress,
} from "../../api/gameVoices";
import { CardSkeleton } from "../../components/ui/LoadingSkeleton";
import { useToast } from "../../hooks/useToast";

import type { ClipSearchResult } from "../../api/demucs";
import type { GameVoiceClip, GameVoiceSource } from "../../api/gameVoices";
import type { VoiceProfile, VoiceProfileClip } from "../../types";

type Tab = "upload" | "clip-search" | "game-extract";

export function VoiceProfilesPage() {
  const { showToast } = useToast();
  const queryClient = useQueryClient();
  const [activeTab, setActiveTab] = useState<Tab>("upload");

  useEffect(() => {
    return () => {
      cleanupGameExtracts().catch(() => {});
    };
  }, []);

  const profilesQuery = useQuery({
    queryKey: ["voice-profiles"],
    queryFn: listVoiceProfiles,
  });

  const deleteMutation = useMutation({
    mutationFn: deleteVoiceProfile,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["voice-profiles"] });
      showToast("Voice profile deleted", "success");
    },
    onError: () => showToast("Failed to delete profile", "error"),
  });

  const profiles = profilesQuery.data ?? [];

  if (profilesQuery.isLoading) return <CardSkeleton />;

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-lg font-semibold text-gray-100">Voice Profiles</h2>
        <p className="text-sm text-gray-400 mt-1">
          Create reference audio clips (6-15 seconds) for character voice
          cloning.
        </p>
      </div>

      <div className="flex gap-1 border-b border-gray-700">
        {([
          { key: "upload" as Tab, label: "Upload", icon: Upload },
          { key: "clip-search" as Tab, label: "Clip Search", icon: Search },
          { key: "game-extract" as Tab, label: "Game Extract", icon: Gamepad2 },
        ]).map(({ key, label, icon: Icon }) => (
          <button
            key={key}
            onClick={() => setActiveTab(key)}
            className={`flex items-center gap-2 px-4 py-2.5 text-sm font-medium border-b-2 transition-colors ${
              activeTab === key
                ? "border-indigo-500 text-indigo-400"
                : "border-transparent text-gray-400 hover:text-gray-300"
            }`}
          >
            <Icon className="h-4 w-4" />
            {label}
          </button>
        ))}
      </div>

      {activeTab === "upload" && (
        <UploadTab
          profiles={profiles}
          onSuccess={() =>
            queryClient.invalidateQueries({ queryKey: ["voice-profiles"] })
          }
        />
      )}
      {activeTab === "clip-search" && (
        <ClipSearchTab
          profiles={profiles}
          onSuccess={() =>
            queryClient.invalidateQueries({ queryKey: ["voice-profiles"] })
          }
        />
      )}
      {activeTab === "game-extract" && (
        <GameExtractTab
          profiles={profiles}
          onSuccess={() =>
            queryClient.invalidateQueries({ queryKey: ["voice-profiles"] })
          }
        />
      )}

      <ProfileList
        profiles={profiles}
        onDelete={(id) => deleteMutation.mutate(id)}
        isDeleting={deleteMutation.isPending}
      />
    </div>
  );
}

function UploadTab({ profiles, onSuccess }: { profiles: VoiceProfile[]; onSuccess: () => void }) {
  const { showToast } = useToast();
  const fileInputRef = useRef<HTMLInputElement>(null);
  const [name, setName] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [uploadTarget, setUploadTarget] = useState<"new" | "existing">("new");
  const [selectedProfileId, setSelectedProfileId] = useState<number | null>(null);
  const [validation, setValidation] = useState<{
    valid: boolean;
    duration_seconds?: number;
    error?: string;
  } | null>(null);

  const uploadNewMutation = useMutation({
    mutationFn: ({ name, file }: { name: string; file: File }) =>
      uploadVoiceProfile(name, file),
    onSuccess: () => {
      onSuccess();
      showToast("Voice profile created", "success");
      resetForm();
    },
    onError: () => showToast("Failed to upload voice profile", "error"),
  });

  const addToExistingMutation = useMutation({
    mutationFn: ({ profileId, file }: { profileId: number; file: File }) =>
      addClipToProfile(profileId, file),
    onSuccess: () => {
      onSuccess();
      showToast("Clip added to profile", "success");
      resetForm();
    },
    onError: (e: Error) => showToast(e.message || "Failed to add clip", "error"),
  });

  function resetForm() {
    setName("");
    setFile(null);
    setValidation(null);
    if (fileInputRef.current) fileInputRef.current.value = "";
  }

  async function handleFileSelect(f: File) {
    setFile(f);
    setValidation(null);
    try {
      const result = await validateClip(f);
      setValidation(result);
      if (!name) setName(f.name.replace(/\.[^.]+$/, ""));
    } catch {
      setValidation({ valid: false, error: "Failed to validate file" });
    }
  }

  function handleUpload() {
    if (!file || !validation?.valid) return;
    if (uploadTarget === "new") {
      if (!name.trim()) return;
      uploadNewMutation.mutate({ name: name.trim(), file });
    } else {
      if (!selectedProfileId) return;
      addToExistingMutation.mutate({ profileId: selectedProfileId, file });
    }
  }

  const isPending = uploadNewMutation.isPending || addToExistingMutation.isPending;

  return (
    <div className="bg-gray-800 rounded-lg border border-gray-700 p-6 space-y-4">
      <div className="bg-gray-750 rounded-lg p-4 space-y-2 border border-gray-700">
        <p className="text-sm font-medium text-gray-300">Reference Clip Guidelines</p>
        <ul className="text-xs text-gray-400 space-y-1 list-disc list-inside">
          <li><span className="text-gray-300">6-12 seconds</span> of clear speech per clip — longer doesn't improve quality</li>
          <li><span className="text-gray-300">3 clips of different sentences</span> gives a more stable voice than one long clip</li>
          <li><span className="text-gray-300">Trim breaths</span> at the start and end — these get reproduced in every generated line</li>
          <li><span className="text-gray-300">Remove silent gaps</span> within the clip — pauses dilute voice conditioning</li>
          <li><span className="text-gray-300">No background music, SFX, or reverb</span> — the model reproduces room acoustics</li>
          <li><span className="text-gray-300">One speaker only</span> — consistent tone and accent throughout</li>
          <li><span className="text-gray-300">Normal conversational pace</span> — avoid whispering, shouting, or emotional extremes</li>
        </ul>
        <p className="text-xs text-gray-500">Leading/trailing silence is trimmed and audio is normalised automatically on upload.</p>
      </div>

      <div>
        <label className="block text-sm font-medium text-gray-300 mb-1">
          Audio File (WAV, MP3, OGG)
        </label>
        <input
          ref={fileInputRef}
          type="file"
          accept="audio/*"
          onChange={(e) => {
            const f = e.target.files?.[0];
            if (f) handleFileSelect(f);
          }}
          className="w-full text-sm text-gray-400 file:mr-4 file:py-2 file:px-4 file:rounded-lg file:border-0 file:text-sm file:font-medium file:bg-gray-700 file:text-gray-200 hover:file:bg-gray-600"
        />
      </div>

      {validation && (
        <div
          className={`text-sm px-3 py-2 rounded-lg ${
            validation.valid
              ? "bg-green-500/10 text-green-400"
              : "bg-red-500/10 text-red-400"
          }`}
        >
          {validation.valid
            ? `Valid — ${validation.duration_seconds?.toFixed(1)}s duration`
            : validation.error}
        </div>
      )}

      {validation?.valid && (
        <>
          <div className="flex gap-2">
            <button
              onClick={() => setUploadTarget("new")}
              className={`px-3 py-1 text-xs rounded transition-colors ${
                uploadTarget === "new"
                  ? "bg-indigo-600 text-white"
                  : "bg-gray-700 text-gray-400 hover:text-gray-200"
              }`}
            >
              New Profile
            </button>
            <button
              onClick={() => setUploadTarget("existing")}
              disabled={profiles.length === 0}
              className={`px-3 py-1 text-xs rounded transition-colors disabled:opacity-30 ${
                uploadTarget === "existing"
                  ? "bg-indigo-600 text-white"
                  : "bg-gray-700 text-gray-400 hover:text-gray-200"
              }`}
            >
              Add to Existing
            </button>
          </div>

          {uploadTarget === "new" ? (
            <div>
              <label className="block text-sm font-medium text-gray-300 mb-1">
                Profile Name
              </label>
              <input
                type="text"
                value={name}
                onChange={(e) => setName(e.target.value)}
                placeholder='e.g. "Harry Potter"'
                className="w-full px-3 py-2 bg-gray-700 border border-gray-600 rounded-lg text-gray-100 placeholder-gray-500 focus:ring-2 focus:ring-indigo-500 focus:border-transparent"
              />
            </div>
          ) : (
            <div>
              <label className="block text-sm font-medium text-gray-300 mb-1">
                Select Profile
              </label>
              <select
                value={selectedProfileId ?? ""}
                onChange={(e) => setSelectedProfileId(e.target.value ? Number(e.target.value) : null)}
                className="w-full px-3 py-2 bg-gray-700 border border-gray-600 rounded-lg text-gray-100 focus:ring-2 focus:ring-indigo-500 focus:border-transparent"
              >
                <option value="">Select a profile...</option>
                {profiles.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.name} ({p.clip_count} clip{p.clip_count !== 1 ? "s" : ""})
                  </option>
                ))}
              </select>
            </div>
          )}

          <button
            onClick={handleUpload}
            disabled={
              isPending ||
              (uploadTarget === "new" ? !name.trim() : !selectedProfileId)
            }
            className="px-4 py-2 bg-indigo-600 text-white text-sm font-medium rounded-lg hover:bg-indigo-500 disabled:opacity-50 transition-colors"
          >
            {isPending
              ? "Uploading..."
              : uploadTarget === "existing"
                ? "Add Clip to Profile"
                : "Create New Profile"}
          </button>
        </>
      )}
    </div>
  );
}

function ClipSearchTab({ profiles, onSuccess }: { profiles: VoiceProfile[]; onSuccess: () => void }) {
  const { showToast } = useToast();
  const [query, setQuery] = useState("");
  const [searchPaths, setSearchPaths] = useState("");
  const [results, setResults] = useState<ClipSearchResult[]>([]);
  const [searching, setSearching] = useState(false);
  const [isolatingPath, setIsolatingPath] = useState<string | null>(null);
  const [isolationJobId, setIsolationJobId] = useState<string | null>(null);
  const [isolationStatus, setIsolationStatus] = useState<string | null>(null);
  const [approveName, setApproveName] = useState("");
  const [approveTarget, setApproveTarget] = useState<"new" | "existing">("new");
  const [selectedProfileId, setSelectedProfileId] = useState<number | null>(null);
  const [playingPath, setPlayingPath] = useState<string | null>(null);
  const [trimmingPath, setTrimmingPath] = useState<string | null>(null);
  const [trimStart, setTrimStart] = useState("0");
  const [trimEnd, setTrimEnd] = useState("30");
  const [trimName, setTrimName] = useState("");
  const [trimTarget, setTrimTarget] = useState<"new" | "existing">("new");
  const [trimProfileId, setTrimProfileId] = useState<number | null>(null);
  const [trimIsolate, setTrimIsolate] = useState(false);
  const [trimSaving, setTrimSaving] = useState(false);
  const audioRef = useRef<HTMLAudioElement | null>(null);

  function openTrim(clip: ClipSearchResult) {
    setTrimmingPath(trimmingPath === clip.path ? null : clip.path);
    setTrimStart("0");
    setTrimEnd(String(clip.duration_seconds ?? 30));
    setTrimName(clip.filename.replace(/\.[^.]+$/, ""));
    setTrimTarget("new");
    setTrimProfileId(null);
    setTrimIsolate(false);
  }

  async function handleTrimSave() {
    if (!trimmingPath) return;
    if (trimTarget === "new" && !trimName.trim()) return;
    if (trimTarget === "existing" && !trimProfileId) return;
    setTrimSaving(true);
    try {
      await extractClipSegment(
        trimmingPath,
        Number(trimStart) || 0,
        Number(trimEnd) || 0,
        trimName.trim() || "clip",
        trimTarget === "existing" ? trimProfileId ?? undefined : undefined,
        trimIsolate,
      );
      onSuccess();
      showToast(
        trimTarget === "existing" ? "Segment added to profile" : "Profile created from segment",
        "success",
      );
      setTrimmingPath(null);
    } catch {
      showToast("Failed to extract segment", "error");
    }
    setTrimSaving(false);
  }

  async function handleSearch() {
    if (!query.trim()) return;
    setSearching(true);
    setResults([]);
    try {
      const paths = searchPaths
        .split("\n")
        .map((p) => p.trim())
        .filter(Boolean);
      const data = await searchClips(query.trim(), paths);
      setResults(data);
      if (data.length === 0) showToast("No clips found", "info");
    } catch {
      showToast("Search failed", "error");
    }
    setSearching(false);
  }

  async function handlePlayOriginal(path: string) {
    if (playingPath === path) {
      stopAudio();
      return;
    }
    stopAudio();
    try {
      const blob = await previewClip(path);
      const url = URL.createObjectURL(blob);
      const audio = new Audio(url);
      audioRef.current = audio;
      setPlayingPath(path);
      audio.onended = () => {
        setPlayingPath(null);
        URL.revokeObjectURL(url);
      };
      await audio.play();
    } catch {
      showToast("Failed to play clip", "error");
    }
  }

  async function handleIsolate(path: string, filename: string) {
    setIsolatingPath(path);
    setIsolationStatus("processing");
    setApproveName(filename.replace(/\.[^.]+$/, ""));
    try {
      const { job_id } = await isolateVocals(path);
      setIsolationJobId(job_id);
      pollIsolation(job_id);
    } catch {
      showToast("Failed to start isolation", "error");
      setIsolatingPath(null);
      setIsolationStatus(null);
    }
  }

  function pollIsolation(jobId: string) {
    const interval = setInterval(async () => {
      try {
        const result = await getIsolationResult(jobId);
        if (result instanceof Blob) {
          setIsolationStatus("complete");
          clearInterval(interval);
        } else if (result.status === "failed") {
          setIsolationStatus("failed");
          showToast(result.error || "Isolation failed", "error");
          clearInterval(interval);
        }
      } catch {
        
      }
    }, 3000);
  }

  async function handlePreviewIsolated() {
    if (!isolationJobId) return;
    stopAudio();
    try {
      const result = await getIsolationResult(isolationJobId);
      if (result instanceof Blob) {
        const url = URL.createObjectURL(result);
        const audio = new Audio(url);
        audioRef.current = audio;
        setPlayingPath("isolated");
        audio.onended = () => {
          setPlayingPath(null);
          URL.revokeObjectURL(url);
        };
        await audio.play();
      }
    } catch {
      showToast("Failed to play isolated clip", "error");
    }
  }

  async function handleApprove() {
    if (!isolationJobId) return;
    if (approveTarget === "new" && !approveName.trim()) return;
    if (approveTarget === "existing" && !selectedProfileId) return;
    try {
      await approveIsolatedClip(
        isolationJobId,
        approveName.trim() || "clip",
        approveTarget === "existing" ? selectedProfileId ?? undefined : undefined,
      );
      onSuccess();
      showToast(
        approveTarget === "existing"
          ? "Clip added to existing profile"
          : "Voice profile created from isolated vocals",
        "success",
      );
      setIsolatingPath(null);
      setIsolationJobId(null);
      setIsolationStatus(null);
    } catch {
      showToast("Failed to save clip", "error");
    }
  }

  function stopAudio() {
    if (audioRef.current) {
      audioRef.current.pause();
      audioRef.current = null;
    }
    setPlayingPath(null);
  }

  return (
    <div className="bg-gray-800 rounded-lg border border-gray-700 p-6 space-y-4">
      <p className="text-sm text-gray-400">
        Search for audio clips on the server, then use Demucs AI to isolate
        vocals from background music and effects. Takes 1-2 minutes per clip.
      </p>

      <div>
        <label className="block text-sm font-medium text-gray-300 mb-1">
          Search Query
        </label>
        <div className="flex gap-2">
          <input
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && handleSearch()}
            placeholder='e.g. "tony stark" or "hermione"'
            className="flex-1 px-3 py-2 bg-gray-700 border border-gray-600 rounded-lg text-gray-100 placeholder-gray-500 focus:ring-2 focus:ring-indigo-500 focus:border-transparent"
          />
          <button
            onClick={handleSearch}
            disabled={searching || !query.trim()}
            className="flex items-center gap-2 px-4 py-2 bg-indigo-600 text-white text-sm font-medium rounded-lg hover:bg-indigo-500 disabled:opacity-50 transition-colors"
          >
            {searching ? (
              <Loader2 className="h-4 w-4 animate-spin" />
            ) : (
              <FolderSearch className="h-4 w-4" />
            )}
            Search
          </button>
        </div>
      </div>

      <div>
        <label className="block text-sm font-medium text-gray-300 mb-1">
          Search Paths (one per line, leave blank to search storage directory)
        </label>
        <textarea
          value={searchPaths}
          onChange={(e) => setSearchPaths(e.target.value)}
          placeholder={"D:\\Music\\Soundtracks\nC:\\Users\\Me\\Downloads"}
          rows={2}
          className="w-full px-3 py-2 bg-gray-700 border border-gray-600 rounded-lg text-gray-100 placeholder-gray-500 focus:ring-2 focus:ring-indigo-500 focus:border-transparent text-sm"
        />
      </div>

      {results.length > 0 && (
        <div className="space-y-1.5 max-h-60 overflow-y-auto">
          <p className="text-xs text-gray-500">{results.length} clips found</p>
          {results.map((clip, i) => (
            <div key={i}>
            <div
              className="flex items-center justify-between py-2 px-3 bg-gray-750 rounded-lg text-sm"
            >
              <div className="min-w-0 flex-1">
                <div className="text-gray-200 truncate">{clip.filename}</div>
                <div className="text-xs text-gray-500 truncate">
                  {clip.duration_seconds
                    ? `${clip.duration_seconds}s`
                    : "Unknown duration"}{" "}
                  — {clip.path}
                </div>
              </div>
              <div className="flex items-center gap-1.5 ml-2 flex-shrink-0">
                <button
                  onClick={() => handlePlayOriginal(clip.path)}
                  className="p-1.5 text-xs bg-gray-700 text-gray-200 rounded hover:bg-gray-600 transition-colors"
                  title={playingPath === clip.path ? "Stop" : "Play"}
                >
                  {playingPath === clip.path ? (
                    <Square className="h-3.5 w-3.5" />
                  ) : (
                    <Play className="h-3.5 w-3.5" />
                  )}
                </button>
                <button
                  onClick={() => openTrim(clip)}
                  className={`p-1.5 text-xs rounded transition-colors ${
                    trimmingPath === clip.path
                      ? "bg-amber-600 text-white"
                      : "bg-gray-700 text-gray-200 hover:bg-gray-600"
                  }`}
                  title="Trim & save segment"
                >
                  <Scissors className="h-3.5 w-3.5" />
                </button>
                <button
                  onClick={() => handleIsolate(clip.path, clip.filename)}
                  disabled={isolatingPath !== null}
                  className="px-3 py-1 text-xs bg-purple-600 text-white rounded hover:bg-purple-500 disabled:opacity-50"
                >
                  Isolate
                </button>
              </div>
            </div>

            {trimmingPath === clip.path && (
              <div className="ml-2 mr-2 mb-1 p-3 bg-gray-700 rounded-lg border border-gray-600 space-y-2">
                <div className="flex items-end gap-2 flex-wrap">
                  <div>
                    <label className="block text-xs text-gray-400 mb-0.5">Start (s)</label>
                    <input type="number" step={0.1} min={0} value={trimStart} onChange={(e) => setTrimStart(e.target.value)}
                      disabled={trimSaving}
                      className="w-20 px-2 py-1 bg-gray-800 border border-gray-600 rounded text-xs text-gray-100 focus:ring-1 focus:ring-indigo-500 disabled:opacity-50" />
                  </div>
                  <div>
                    <label className="block text-xs text-gray-400 mb-0.5">End (s)</label>
                    <input type="number" step={0.1} min={0} value={trimEnd} onChange={(e) => setTrimEnd(e.target.value)}
                      disabled={trimSaving}
                      className="w-20 px-2 py-1 bg-gray-800 border border-gray-600 rounded text-xs text-gray-100 focus:ring-1 focus:ring-indigo-500 disabled:opacity-50" />
                  </div>
                  <div className="flex gap-1">
                    <button onClick={() => setTrimTarget("new")} disabled={trimSaving}
                      className={`px-2 py-1 text-xs rounded border border-transparent disabled:opacity-50 ${trimTarget === "new" ? "bg-indigo-600 text-white" : "bg-gray-800 text-gray-400 hover:text-gray-200"}`}>
                      New
                    </button>
                    <button onClick={() => setTrimTarget("existing")} disabled={profiles.length === 0 || trimSaving}
                      className={`px-2 py-1 text-xs rounded border border-transparent disabled:opacity-30 ${trimTarget === "existing" ? "bg-indigo-600 text-white" : "bg-gray-800 text-gray-400 hover:text-gray-200"}`}>
                      Existing
                    </button>
                  </div>
                  {trimTarget === "new" ? (
                    <input type="text" value={trimName} onChange={(e) => setTrimName(e.target.value)} placeholder="Profile name"
                      disabled={trimSaving}
                      className="flex-1 min-w-[120px] px-2 py-1 bg-gray-800 border border-gray-600 rounded text-xs text-gray-100 placeholder-gray-500 focus:ring-1 focus:ring-indigo-500 disabled:opacity-50" />
                  ) : (
                    <select value={trimProfileId ?? ""} onChange={(e) => setTrimProfileId(e.target.value ? Number(e.target.value) : null)}
                      disabled={trimSaving}
                      className="flex-1 min-w-[120px] px-2 py-1 bg-gray-800 border border-gray-600 rounded text-xs text-gray-100 focus:ring-1 focus:ring-indigo-500 disabled:opacity-50">
                      <option value="">Select profile...</option>
                      {profiles.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
                    </select>
                  )}
                  <label className={`flex items-center gap-1 py-1 text-xs text-gray-300 border border-transparent ${trimSaving ? "opacity-50 pointer-events-none" : "cursor-pointer"}`}>
                    <input type="checkbox" checked={trimIsolate} onChange={(e) => setTrimIsolate(e.target.checked)}
                      disabled={trimSaving}
                      className="h-3.5 w-3.5 rounded border-gray-600 text-indigo-600 focus:ring-indigo-500" />
                    Isolate vocals
                  </label>
                  <button onClick={handleTrimSave}
                    disabled={trimSaving || Number(trimEnd) <= Number(trimStart) || (trimTarget === "new" ? !trimName.trim() : !trimProfileId)}
                    className="px-3 py-1 text-xs bg-green-600 text-white rounded border border-transparent hover:bg-green-500 disabled:opacity-50">
                    {trimSaving ? (trimIsolate ? "Isolating..." : "Saving...") : "Save Segment"}
                  </button>
                </div>
              </div>
            )}
            </div>
          ))}
        </div>
      )}

      {isolatingPath && (
        <div className="bg-gray-750 rounded-lg p-4 space-y-3 border border-gray-600">
          <div className="flex items-center gap-2 text-sm">
            {isolationStatus === "processing" && (
              <>
                <Loader2 className="h-4 w-4 animate-spin text-purple-400" />
                <span className="text-purple-300">
                  Isolating vocals... this takes 1-2 minutes
                </span>
              </>
            )}
            {isolationStatus === "complete" && (
              <span className="text-green-400">Isolation complete</span>
            )}
            {isolationStatus === "failed" && (
              <span className="text-red-400">Isolation failed</span>
            )}
          </div>

          {isolationStatus === "complete" && (
            <>
              <div className="flex gap-2">
                <button
                  onClick={handlePreviewIsolated}
                  className="flex items-center gap-1 px-3 py-1.5 text-xs bg-gray-700 text-gray-200 rounded hover:bg-gray-600"
                >
                  {playingPath === "isolated" ? (
                    <Square className="h-3 w-3" />
                  ) : (
                    <Play className="h-3 w-3" />
                  )}
                  {playingPath === "isolated" ? "Stop" : "Preview Isolated"}
                </button>
              </div>

              <div className="flex gap-2">
                <button
                  onClick={() => setApproveTarget("new")}
                  className={`px-3 py-1 text-xs rounded transition-colors ${
                    approveTarget === "new"
                      ? "bg-indigo-600 text-white"
                      : "bg-gray-700 text-gray-400 hover:text-gray-200"
                  }`}
                >
                  New Profile
                </button>
                <button
                  onClick={() => setApproveTarget("existing")}
                  disabled={profiles.length === 0}
                  className={`px-3 py-1 text-xs rounded transition-colors disabled:opacity-30 ${
                    approveTarget === "existing"
                      ? "bg-indigo-600 text-white"
                      : "bg-gray-700 text-gray-400 hover:text-gray-200"
                  }`}
                >
                  Add to Existing
                </button>
              </div>

              {approveTarget === "new" ? (
                <div>
                  <label className="block text-xs font-medium text-gray-400 mb-1">
                    Profile Name
                  </label>
                  <input
                    type="text"
                    value={approveName}
                    onChange={(e) => setApproveName(e.target.value)}
                    className="w-full px-3 py-1.5 bg-gray-700 border border-gray-600 rounded text-sm text-gray-100 focus:ring-2 focus:ring-indigo-500 focus:border-transparent"
                  />
                </div>
              ) : (
                <div>
                  <label className="block text-xs font-medium text-gray-400 mb-1">
                    Select Profile
                  </label>
                  <select
                    value={selectedProfileId ?? ""}
                    onChange={(e) => setSelectedProfileId(e.target.value ? Number(e.target.value) : null)}
                    className="w-full px-3 py-1.5 bg-gray-700 border border-gray-600 rounded text-sm text-gray-100 focus:ring-2 focus:ring-indigo-500 focus:border-transparent"
                  >
                    <option value="">Select a profile...</option>
                    {profiles.map((p) => (
                      <option key={p.id} value={p.id}>
                        {p.name} ({p.clip_count} clip{p.clip_count !== 1 ? "s" : ""})
                      </option>
                    ))}
                  </select>
                </div>
              )}

              <div className="flex gap-2">
                <button
                  onClick={handleApprove}
                  disabled={
                    approveTarget === "new"
                      ? !approveName.trim()
                      : !selectedProfileId
                  }
                  className="px-3 py-1.5 text-xs bg-green-600 text-white rounded hover:bg-green-500 disabled:opacity-50"
                >
                  {approveTarget === "existing" ? "Add Clip to Profile" : "Create as New Profile"}
                </button>
                <button
                  onClick={() => {
                    stopAudio();
                    setIsolatingPath(null);
                    setIsolationJobId(null);
                    setIsolationStatus(null);
                  }}
                  className="px-3 py-1.5 text-xs bg-gray-700 text-gray-300 rounded hover:bg-gray-600"
                >
                  Cancel
                </button>
              </div>
            </>
          )}
        </div>
      )}
    </div>
  );
}

function GameExtractTab({ profiles, onSuccess }: { profiles: VoiceProfile[]; onSuccess: () => void }) {
  const { showToast } = useToast();
  const [directory, setDirectory] = useState("");
  const [scanning, setScanning] = useState(false);
  const [scanDone, setScanDone] = useState(false);
  const [sources, setSources] = useState<GameVoiceSource[]>([]);
  const [totalClips, setTotalClips] = useState(0);
  const [progressText, setProgressText] = useState("");

  const [searchQuery, setSearchQuery] = useState("");
  const [selectedSource, setSelectedSource] = useState("");
  const [minDuration, setMinDuration] = useState(0);
  const [page, setPage] = useState(1);
  const [searchResults, setSearchResults] = useState<GameVoiceClip[]>([]);
  const [searchTotal, setSearchTotal] = useState(0);
  const [totalPages, setTotalPages] = useState(0);
  const [searching, setSearching] = useState(false);

  const [selectedIndices, setSelectedIndices] = useState<Set<number>>(new Set());
  const [approveName, setApproveName] = useState("");
  const [approveTarget, setApproveTarget] = useState<"new" | "existing">("new");
  const [selectedProfileId, setSelectedProfileId] = useState<number | null>(null);
  const [approving, setApproving] = useState(false);
  const [playingIndex, setPlayingIndex] = useState<number | null>(null);
  const [trimmingIndex, setTrimmingIndex] = useState<number | null>(null);
  const [trimStart, setTrimStart] = useState("0");
  const [trimEnd, setTrimEnd] = useState("30");
  const [trimName, setTrimName] = useState("");
  const [trimTarget, setTrimTarget] = useState<"new" | "existing">("new");
  const [trimProfileId, setTrimProfileId] = useState<number | null>(null);
  const [trimIsolate, setTrimIsolate] = useState(false);
  const [trimSaving, setTrimSaving] = useState(false);
  const audioRef = useRef<HTMLAudioElement | null>(null);

  function openTrimGame(clip: GameVoiceClip) {
    setTrimmingIndex(trimmingIndex === clip.index ? null : clip.index);
    setTrimStart("0");
    setTrimEnd(String(clip.duration_seconds ?? 30));
    setTrimName(clip.filename.replace(/\.[^.]+$/, ""));
    setTrimTarget("new");
    setTrimProfileId(null);
    setTrimIsolate(false);
  }

  async function handleTrimSaveGame(clip: GameVoiceClip) {
    if (trimTarget === "new" && !trimName.trim()) return;
    if (trimTarget === "existing" && !trimProfileId) return;
    setTrimSaving(true);
    try {
      await extractClipSegment(
        clip.path,
        Number(trimStart) || 0,
        Number(trimEnd) || 0,
        trimName.trim() || "clip",
        trimTarget === "existing" ? trimProfileId ?? undefined : undefined,
        trimIsolate,
      );
      onSuccess();
      showToast(
        trimTarget === "existing" ? "Segment added to profile" : "Profile created from segment",
        "success",
      );
      setTrimmingIndex(null);
    } catch {
      showToast("Failed to extract segment", "error");
    }
    setTrimSaving(false);
  }

  function toggleClip(index: number) {
    setSelectedIndices((prev) => {
      const next = new Set(prev);
      if (next.has(index)) next.delete(index);
      else next.add(index);
      return next;
    });
  }

  function selectAllOnPage() {
    setSelectedIndices((prev) => {
      const next = new Set(prev);
      for (const clip of searchResults) next.add(clip.index);
      return next;
    });
  }


  async function handleScan() {
    if (!directory.trim()) return;
    setScanning(true);
    setScanDone(false);
    setSources([]);
    setSearchResults([]);
    setProgressText("Scanning directory...");

    const pollInterval = setInterval(async () => {
      try {
        const prog = await getScanProgress();
        if (prog.in_progress) {
          setProgressText(
            prog.containers_total > 0
              ? `${prog.current} (${prog.containers_done}/${prog.containers_total} containers, ${prog.clips_found} clips)`
              : prog.current,
          );
        }
      } catch { }
    }, 2000);

    try {
      const data = await scanGameDirectory(directory.trim());
      setSources(data.sources);
      setTotalClips(data.total_clips);
      setScanDone(true);
      if (data.total_clips === 0) showToast("No audio files found", "info");
      else {
        showToast(`Extracted ${data.total_clips} clips from ${data.sources.length} sources`, "success");
        handleSearch("", "", 0, 1);
      }
    } catch {
      showToast("Failed to scan directory", "error");
    }
    clearInterval(pollInterval);
    setScanning(false);
    setProgressText("");
  }

  async function handleSearch(q?: string, source?: string, minDur?: number, p?: number) {
    const qVal = q ?? searchQuery;
    const srcVal = source ?? selectedSource;
    const durVal = minDur ?? minDuration;
    const pageVal = p ?? page;
    setSearching(true);
    try {
      const data = await searchGameClips({
        q: qVal || undefined,
        source: srcVal || undefined,
        min_duration: durVal > 0 ? durVal : undefined,
        page: pageVal,
        page_size: 50,
      });
      setSearchResults(data.clips);
      setSearchTotal(data.total);
      setTotalPages(data.total_pages);
      setPage(data.page);
    } catch {
      showToast("Search failed", "error");
    }
    setSearching(false);
  }

  async function handlePreview(index: number) {
    if (audioRef.current) {
      audioRef.current.pause();
      audioRef.current = null;
    }

    if (playingIndex === index) {
      setPlayingIndex(null);
      return;
    }

    try {
      const blob = await previewGameVoice(index);
      const url = URL.createObjectURL(blob);
      const audio = new Audio(url);
      audioRef.current = audio;
      setPlayingIndex(index);
      audio.onended = () => {
        setPlayingIndex(null);
        URL.revokeObjectURL(url);
      };
      await audio.play();
    } catch {
      showToast("Failed to play file", "error");
      setPlayingIndex(null);
    }
  }

  async function handleApprove() {
    if (selectedIndices.size === 0) return;
    if (approveTarget === "new" && !approveName.trim()) return;
    if (approveTarget === "existing" && !selectedProfileId) return;
    setApproving(true);
    try {
      const result = await approveGameVoiceBatch(
        Array.from(selectedIndices),
        approveName.trim() || "clip",
        approveTarget === "existing" ? selectedProfileId ?? undefined : undefined,
      );
      onSuccess();
      showToast(
        `${result.clips_added} clip${result.clips_added !== 1 ? "s" : ""} ${approveTarget === "existing" ? "added to profile" : "saved as new profile"}`,
        "success",
      );
      setSelectedIndices(new Set());
      setApproveName("");
    } catch {
      showToast("Failed to save clips", "error");
    }
    setApproving(false);
  }

  useEffect(() => {
    getGameVoiceSources().then((data) => {
      if (data.total_clips > 0) {
        setSources(data.sources);
        setTotalClips(data.total_clips);
        setScanDone(true);
        handleSearch("", "", 0, 1);
      }
    }).catch(() => {});
  }, []);

  return (
    <div className="bg-gray-800 rounded-lg border border-gray-700 p-6 space-y-4">
      <p className="text-sm text-gray-400">
        Point to a game directory to extract and browse character voice files.
        Supports loose audio files and packed formats (FSB, PCK, BNK, WEM).
      </p>

      <div>
        <label className="block text-sm font-medium text-gray-300 mb-1">
          Game Directory
        </label>
        <div className="flex gap-2">
          <input
            type="text"
            value={directory}
            onChange={(e) => setDirectory(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && handleScan()}
            placeholder="/mnt/game-library/Halo The Master Chief Collection"
            className="flex-1 px-3 py-2 bg-gray-700 border border-gray-600 rounded-lg text-gray-100 placeholder-gray-500 focus:ring-2 focus:ring-indigo-500 focus:border-transparent"
          />
          <button
            onClick={handleScan}
            disabled={scanning || !directory.trim()}
            className="flex items-center gap-2 px-4 py-2 bg-indigo-600 text-white text-sm font-medium rounded-lg hover:bg-indigo-500 disabled:opacity-50 transition-colors"
          >
            {scanning ? (
              <Loader2 className="h-4 w-4 animate-spin" />
            ) : (
              <Gamepad2 className="h-4 w-4" />
            )}
            {scanning ? "Extracting..." : "Scan & Extract"}
          </button>
        </div>
        {scanning && progressText && (
          <p className="text-xs text-indigo-400 mt-1 animate-pulse">{progressText}</p>
        )}
      </div>

      {scanDone && (
        <>
          <div className="text-sm text-gray-400">
            {totalClips} clips from {sources.length} source{sources.length !== 1 ? "s" : ""}
          </div>

          <div className="flex gap-2 flex-wrap">
            <select
              value={selectedSource}
              onChange={(e) => {
                setSelectedSource(e.target.value);
                setPage(1);
                handleSearch(searchQuery, e.target.value, minDuration, 1);
              }}
              className="px-3 py-2 bg-gray-700 border border-gray-600 rounded-lg text-sm text-gray-100 focus:ring-2 focus:ring-indigo-500 focus:border-transparent"
            >
              <option value="">All sources</option>
              {sources.map((s) => (
                <option key={s.name} value={s.name}>
                  {s.name} ({s.clip_count})
                </option>
              ))}
            </select>

            <input
              type="text"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter") {
                  setPage(1);
                  handleSearch(searchQuery, selectedSource, minDuration, 1);
                }
              }}
              placeholder="Search filenames..."
              className="flex-1 min-w-[200px] px-3 py-2 bg-gray-700 border border-gray-600 rounded-lg text-sm text-gray-100 placeholder-gray-500 focus:ring-2 focus:ring-indigo-500 focus:border-transparent"
            />

            <select
              value={minDuration}
              onChange={(e) => {
                const v = Number(e.target.value);
                setMinDuration(v);
                setPage(1);
                handleSearch(searchQuery, selectedSource, v, 1);
              }}
              className="px-3 py-2 bg-gray-700 border border-gray-600 rounded-lg text-sm text-gray-100 focus:ring-2 focus:ring-indigo-500 focus:border-transparent"
            >
              <option value={0}>Any duration</option>
              <option value={3}>3s+</option>
              <option value={5}>5s+</option>
              <option value={8}>8s+</option>
              <option value={10}>10s+</option>
            </select>
          </div>

          {searching ? (
            <div className="flex items-center gap-2 text-sm text-gray-400 py-4">
              <Loader2 className="h-4 w-4 animate-spin" />
              Searching...
            </div>
          ) : (
            <>
              <div className="flex items-center justify-between">
                <div className="text-xs text-gray-500">
                  {searchTotal} results{totalPages > 1 ? ` — page ${page} of ${totalPages}` : ""}
                  {selectedIndices.size > 0 && (
                    <span className="ml-2 text-indigo-400">{selectedIndices.size} selected</span>
                  )}
                </div>
                <div className="flex gap-1">
                  <button
                    onClick={selectAllOnPage}
                    className="px-2 py-0.5 text-xs bg-gray-700 text-gray-400 rounded hover:text-gray-200"
                  >
                    Select page
                  </button>
                  {selectedIndices.size > 0 && (
                    <button
                      onClick={() => setSelectedIndices(new Set())}
                      className="px-2 py-0.5 text-xs bg-gray-700 text-gray-400 rounded hover:text-gray-200"
                    >
                      Clear all
                    </button>
                  )}
                </div>
              </div>

              <div className="space-y-1.5 max-h-96 overflow-y-auto">
                {searchResults.map((clip) => (
                  <div key={clip.index}>
                  <div
                    className={`flex items-center justify-between py-2 px-3 rounded-lg text-sm cursor-pointer transition-colors ${
                      selectedIndices.has(clip.index)
                        ? "bg-indigo-900/30 border border-indigo-600"
                        : "bg-gray-750 hover:bg-gray-700"
                    }`}
                    onClick={() => toggleClip(clip.index)}
                  >
                    <div className="flex items-center gap-2 min-w-0 flex-1">
                      <input
                        type="checkbox"
                        checked={selectedIndices.has(clip.index)}
                        onChange={() => toggleClip(clip.index)}
                        onClick={(e) => e.stopPropagation()}
                        className="h-4 w-4 rounded border-gray-600 text-indigo-600 focus:ring-indigo-500 flex-shrink-0"
                      />
                      <button
                        onClick={(e) => { e.stopPropagation(); handlePreview(clip.index); }}
                        className="p-1 rounded bg-gray-700 hover:bg-gray-600 text-gray-300 flex-shrink-0"
                      >
                        {playingIndex === clip.index ? (
                          <Square className="h-3.5 w-3.5 text-indigo-400" />
                        ) : (
                          <Play className="h-3.5 w-3.5" />
                        )}
                      </button>
                      <button
                        onClick={(e) => { e.stopPropagation(); openTrimGame(clip); }}
                        className={`p-1 rounded flex-shrink-0 transition-colors ${
                          trimmingIndex === clip.index
                            ? "bg-amber-600 text-white"
                            : "bg-gray-700 hover:bg-gray-600 text-gray-300"
                        }`}
                        title="Trim & save segment"
                      >
                        <Scissors className="h-3.5 w-3.5" />
                      </button>
                      <div className="min-w-0">
                        <div className="text-gray-200 truncate">{clip.filename}</div>
                        <div className="text-xs text-gray-500 truncate">
                          {clip.source} — {clip.duration_seconds ? `${clip.duration_seconds}s` : "?"}
                        </div>
                      </div>
                    </div>
                  </div>

                  {trimmingIndex === clip.index && (
                    <div className="mx-2 mb-1 p-3 bg-gray-700 rounded-lg border border-gray-600 space-y-2" onClick={(e) => e.stopPropagation()}>
                      <div className="flex items-end gap-2 flex-wrap">
                        <div>
                          <label className="block text-xs text-gray-400 mb-0.5">Start (s)</label>
                          <input type="number" step={0.1} min={0} value={trimStart} onChange={(e) => setTrimStart(e.target.value)}
                            disabled={trimSaving}
                            className="w-20 px-2 py-1 bg-gray-800 border border-gray-600 rounded text-xs text-gray-100 focus:ring-1 focus:ring-indigo-500 disabled:opacity-50" />
                        </div>
                        <div>
                          <label className="block text-xs text-gray-400 mb-0.5">End (s)</label>
                          <input type="number" step={0.1} min={0} value={trimEnd} onChange={(e) => setTrimEnd(e.target.value)}
                            disabled={trimSaving}
                            className="w-20 px-2 py-1 bg-gray-800 border border-gray-600 rounded text-xs text-gray-100 focus:ring-1 focus:ring-indigo-500 disabled:opacity-50" />
                        </div>
                        <div className="flex gap-1">
                          <button onClick={() => setTrimTarget("new")} disabled={trimSaving}
                            className={`px-2 py-1 text-xs rounded border border-transparent disabled:opacity-50 ${trimTarget === "new" ? "bg-indigo-600 text-white" : "bg-gray-800 text-gray-400 hover:text-gray-200"}`}>
                            New
                          </button>
                          <button onClick={() => setTrimTarget("existing")} disabled={profiles.length === 0 || trimSaving}
                            className={`px-2 py-1 text-xs rounded border border-transparent disabled:opacity-30 ${trimTarget === "existing" ? "bg-indigo-600 text-white" : "bg-gray-800 text-gray-400 hover:text-gray-200"}`}>
                            Existing
                          </button>
                        </div>
                        {trimTarget === "new" ? (
                          <input type="text" value={trimName} onChange={(e) => setTrimName(e.target.value)} placeholder="Profile name"
                            disabled={trimSaving}
                            className="flex-1 min-w-[120px] px-2 py-1 bg-gray-800 border border-gray-600 rounded text-xs text-gray-100 placeholder-gray-500 focus:ring-1 focus:ring-indigo-500 disabled:opacity-50" />
                        ) : (
                          <select value={trimProfileId ?? ""} onChange={(e) => setTrimProfileId(e.target.value ? Number(e.target.value) : null)}
                            disabled={trimSaving}
                            className="flex-1 min-w-[120px] px-2 py-1 bg-gray-800 border border-gray-600 rounded text-xs text-gray-100 focus:ring-1 focus:ring-indigo-500 disabled:opacity-50">
                            <option value="">Select profile...</option>
                            {profiles.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
                          </select>
                        )}
                        <label className={`flex items-center gap-1 py-1 text-xs text-gray-300 border border-transparent ${trimSaving ? "opacity-50 pointer-events-none" : "cursor-pointer"}`}>
                          <input type="checkbox" checked={trimIsolate} onChange={(e) => setTrimIsolate(e.target.checked)}
                            disabled={trimSaving}
                            className="h-3.5 w-3.5 rounded border-gray-600 text-indigo-600 focus:ring-indigo-500" />
                          Isolate vocals
                        </label>
                        <button onClick={() => handleTrimSaveGame(clip)}
                          disabled={trimSaving || Number(trimEnd) <= Number(trimStart) || (trimTarget === "new" ? !trimName.trim() : !trimProfileId)}
                          className="px-3 py-1 text-xs bg-green-600 text-white rounded border border-transparent hover:bg-green-500 disabled:opacity-50">
                          {trimSaving ? (trimIsolate ? "Isolating..." : "Saving...") : "Save Segment"}
                        </button>
                      </div>
                    </div>
                  )}
                  </div>
                ))}
              </div>

              {totalPages > 1 && (
                <div className="flex items-center justify-center gap-2">
                  <button
                    onClick={() => { setPage(page - 1); handleSearch(searchQuery, selectedSource, minDuration, page - 1); }}
                    disabled={page <= 1}
                    className="px-3 py-1 text-xs bg-gray-700 text-gray-300 rounded hover:bg-gray-600 disabled:opacity-30"
                  >
                    Previous
                  </button>
                  <span className="text-xs text-gray-400">
                    {page} / {totalPages}
                  </span>
                  <button
                    onClick={() => { setPage(page + 1); handleSearch(searchQuery, selectedSource, minDuration, page + 1); }}
                    disabled={page >= totalPages}
                    className="px-3 py-1 text-xs bg-gray-700 text-gray-300 rounded hover:bg-gray-600 disabled:opacity-30"
                  >
                    Next
                  </button>
                </div>
              )}
            </>
          )}
        </>
      )}

      {selectedIndices.size > 0 && (
        <div className="bg-gray-750 rounded-lg p-4 space-y-3 border border-gray-600">
          <div className="text-sm text-gray-300">
            {selectedIndices.size} clip{selectedIndices.size !== 1 ? "s" : ""} selected
          </div>

          <div className="flex gap-2">
            <button
              onClick={() => setApproveTarget("new")}
              className={`px-3 py-1 text-xs rounded transition-colors ${
                approveTarget === "new"
                  ? "bg-indigo-600 text-white"
                  : "bg-gray-700 text-gray-400 hover:text-gray-200"
              }`}
            >
              New Profile
            </button>
            <button
              onClick={() => setApproveTarget("existing")}
              disabled={profiles.length === 0}
              className={`px-3 py-1 text-xs rounded transition-colors disabled:opacity-30 ${
                approveTarget === "existing"
                  ? "bg-indigo-600 text-white"
                  : "bg-gray-700 text-gray-400 hover:text-gray-200"
              }`}
            >
              Add to Existing
            </button>
          </div>

          {approveTarget === "new" ? (
            <div>
              <label className="block text-xs font-medium text-gray-400 mb-1">
                Profile Name
              </label>
              <input
                type="text"
                value={approveName}
                onChange={(e) => setApproveName(e.target.value)}
                className="w-full px-3 py-1.5 bg-gray-700 border border-gray-600 rounded text-sm text-gray-100 focus:ring-2 focus:ring-indigo-500 focus:border-transparent"
              />
            </div>
          ) : (
            <div>
              <label className="block text-xs font-medium text-gray-400 mb-1">
                Select Profile
              </label>
              <select
                value={selectedProfileId ?? ""}
                onChange={(e) => setSelectedProfileId(e.target.value ? Number(e.target.value) : null)}
                className="w-full px-3 py-1.5 bg-gray-700 border border-gray-600 rounded text-sm text-gray-100 focus:ring-2 focus:ring-indigo-500 focus:border-transparent"
              >
                <option value="">Select a profile...</option>
                {profiles.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.name} ({p.clip_count} clip{p.clip_count !== 1 ? "s" : ""})
                  </option>
                ))}
              </select>
            </div>
          )}

          <div className="flex gap-2">
            <button
              onClick={handleApprove}
              disabled={
                approving ||
                (approveTarget === "new" ? !approveName.trim() : !selectedProfileId)
              }
              className="px-3 py-1.5 text-xs bg-green-600 text-white rounded hover:bg-green-500 disabled:opacity-50"
            >
              {approving ? "Saving..." : approveTarget === "existing"
                ? `Add ${selectedIndices.size} Clip${selectedIndices.size !== 1 ? "s" : ""} to Profile`
                : `Create Profile with ${selectedIndices.size} Clip${selectedIndices.size !== 1 ? "s" : ""}`}
            </button>
            <button
              onClick={() => setSelectedIndices(new Set())}
              disabled={approving}
              className="px-3 py-1.5 text-xs bg-gray-700 text-gray-300 rounded hover:bg-gray-600 disabled:opacity-50"
            >
              Cancel
            </button>
          </div>
        </div>
      )}
    </div>
  );
}

function ProfileList({
  profiles,
  onDelete,
  isDeleting,
}: {
  profiles: VoiceProfile[];
  onDelete: (id: number) => void;
  isDeleting: boolean;
}) {
  const [expandedId, setExpandedId] = useState<number | null>(null);

  return (
    <div className="bg-gray-800 rounded-lg border border-gray-700 p-6 space-y-3">
      <h3 className="font-medium text-gray-200 flex items-center gap-2">
        <Mic className="h-4 w-4" />
        Saved Profiles ({profiles.length})
      </h3>

      {profiles.length === 0 ? (
        <p className="text-sm text-gray-500">
          No voice profiles yet. Use one of the tabs above to create one.
        </p>
      ) : (
        <div className="space-y-2">
          {profiles.map((profile) => (
            <ProfileCard
              key={profile.id}
              profile={profile}
              isExpanded={expandedId === profile.id}
              onToggle={() => setExpandedId(expandedId === profile.id ? null : profile.id)}
              onDelete={() => onDelete(profile.id)}
              isDeleting={isDeleting}
            />
          ))}
        </div>
      )}
    </div>
  );
}

function ProfileCard({
  profile,
  isExpanded,
  onToggle,
  onDelete,
  isDeleting,
}: {
  profile: VoiceProfile;
  isExpanded: boolean;
  onToggle: () => void;
  onDelete: () => void;
  isDeleting: boolean;
}) {
  const { showToast } = useToast();
  const queryClient = useQueryClient();
  const [showDeleteProfileConfirm, setShowDeleteProfileConfirm] = useState(false);
  const [deletingClipId, setDeletingClipId] = useState<number | null>(null);
  const [playingClipId, setPlayingClipId] = useState<number | null>(null);
  const audioRef = useRef<HTMLAudioElement | null>(null);
  const [showParams, setShowParams] = useState(false);
  const [params, setParams] = useState({
    temperature: profile.temperature,
    repetition_penalty: profile.repetition_penalty,
    top_k: profile.top_k,
    top_p: profile.top_p,
    speed: profile.speed,
    gpt_cond_len: profile.gpt_cond_len,
    cleanup_voice: profile.cleanup_voice,
    seed: profile.seed,
  });

  const removeClipMutation = useMutation({
    mutationFn: (clipId: number) => removeClipFromProfile(profile.id, clipId),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["voice-profiles"] });
      showToast("Clip removed", "success");
    },
    onError: (e: Error) => showToast(e.message || "Failed to remove clip", "error"),
  });

  const updateParamsMutation = useMutation({
    mutationFn: (data: Record<string, number | boolean | null>) => updateVoiceProfile(profile.id, data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["voice-profiles"] });
      showToast("Parameters saved", "success");
    },
    onError: () => showToast("Failed to save parameters", "error"),
  });

  function stopAudio() {
    if (audioRef.current) {
      audioRef.current.pause();
      audioRef.current = null;
    }
    setPlayingClipId(null);
  }

  async function handlePlayClip(clip: VoiceProfileClip) {
    stopAudio();
    if (playingClipId === clip.id) return;
    try {
      const blob = await getClipAudioBlob(profile.id, clip.id);
      const url = URL.createObjectURL(blob);
      const audio = new Audio(url);
      audioRef.current = audio;
      setPlayingClipId(clip.id);
      audio.onended = () => {
        setPlayingClipId(null);
        URL.revokeObjectURL(url);
      };
      await audio.play();
    } catch {
      showToast("Failed to play clip", "error");
      setPlayingClipId(null);
    }
  }

  return (
    <div className="bg-gray-750 rounded-lg overflow-hidden">
      <div
        className="flex items-center justify-between py-3 px-4 cursor-pointer hover:bg-gray-700/50 transition-colors"
        onClick={onToggle}
      >
        <div className="flex items-center gap-3">
          {isExpanded ? (
            <ChevronDown className="h-4 w-4 text-gray-400 flex-shrink-0" />
          ) : (
            <ChevronRight className="h-4 w-4 text-gray-400 flex-shrink-0" />
          )}
          <div>
            <div className="text-sm font-medium text-gray-200">{profile.name}</div>
            <div className="text-xs text-gray-500">
              {profile.clip_count} clip{profile.clip_count !== 1 ? "s" : ""} — {profile.total_clip_duration.toFixed(1)}s total — {profile.source_type}
            </div>
          </div>
        </div>

        <div className="flex items-center gap-2" onClick={(e) => e.stopPropagation()}>
          <button
            onClick={() => setShowDeleteProfileConfirm(true)}
            className="p-1.5 rounded text-gray-500 hover:text-red-400 hover:bg-gray-700 transition-colors"
          >
            <Trash2 className="h-4 w-4" />
          </button>
        </div>
      </div>

      {isExpanded && (
        <div className="px-4 pb-4 space-y-4 border-t border-gray-700">
          <div className="pt-3 space-y-2">
            <span className="text-xs font-medium text-gray-400 uppercase tracking-wider">
              Reference Clips ({profile.clip_count})
            </span>

            {profile.clips.map((clip) => (
              <div
                key={clip.id}
                className="flex items-center justify-between py-2 px-3 bg-gray-800 rounded text-sm"
              >
                <div className="flex items-center gap-2 min-w-0 flex-1">
                  <button
                    onClick={() => handlePlayClip(clip)}
                    className="p-1 rounded bg-gray-700 hover:bg-gray-600 text-gray-300 flex-shrink-0"
                  >
                    {playingClipId === clip.id ? (
                      <Square className="h-3.5 w-3.5 text-indigo-400" />
                    ) : (
                      <Play className="h-3.5 w-3.5" />
                    )}
                  </button>
                  <div className="min-w-0">
                    <div className="text-gray-300 truncate text-xs">
                      {clip.clip_path.split("/").pop() || `clip_${clip.clip_order}.wav`}
                    </div>
                    <div className="text-xs text-gray-500">
                      {clip.clip_duration_seconds.toFixed(1)}s
                    </div>
                  </div>
                </div>
                <button
                  onClick={() => setDeletingClipId(clip.id)}
                  disabled={profile.clip_count <= 1}
                  className="p-1 rounded text-gray-500 hover:text-red-400 hover:bg-gray-700 disabled:opacity-30 transition-colors flex-shrink-0"
                  title={profile.clip_count <= 1 ? "Cannot remove the last clip" : "Remove clip"}
                >
                  <Trash2 className="h-3.5 w-3.5" />
                </button>
              </div>
            ))}
          </div>

          <div className="space-y-3">
            <button
              onClick={() => setShowParams(!showParams)}
              className="flex items-center gap-2 text-xs font-medium text-gray-400 hover:text-gray-300 uppercase tracking-wider transition-colors"
            >
              <Settings2 className="h-3.5 w-3.5" />
              Inference Parameters
              {showParams ? <ChevronDown className="h-3 w-3" /> : <ChevronRight className="h-3 w-3" />}
            </button>

            {showParams && (
              <div className="bg-gray-800 rounded-lg p-4 space-y-3">
                <div className="grid grid-cols-2 gap-3">
                  <ParamSlider
                    label="Temperature"
                    value={params.temperature}
                    min={0.01} max={1.0} step={0.01}
                    description="Lower = consistent, Higher = natural"
                    onChange={(v) => setParams({ ...params, temperature: v })}
                  />
                  <ParamSlider
                    label="Speed"
                    value={params.speed}
                    min={0.5} max={2.0} step={0.01}
                    description="Playback speed multiplier"
                    onChange={(v) => setParams({ ...params, speed: v })}
                  />
                  <ParamSlider
                    label="Repetition Penalty"
                    value={params.repetition_penalty}
                    min={1.0} max={20.0} step={0.1}
                    description="Higher = less repetition"
                    onChange={(v) => setParams({ ...params, repetition_penalty: v })}
                  />
                  <ParamSlider
                    label="Conditioning Length"
                    value={params.gpt_cond_len}
                    min={3} max={60} step={1}
                    description="Seconds of reference used (higher = better voice match)"
                    onChange={(v) => setParams({ ...params, gpt_cond_len: v })}
                  />
                  <ParamSlider
                    label="Top K"
                    value={params.top_k}
                    min={1} max={100} step={1}
                    description="Token sampling diversity"
                    onChange={(v) => setParams({ ...params, top_k: v })}
                  />
                  <ParamSlider
                    label="Top P"
                    value={params.top_p}
                    min={0.1} max={1.0} step={0.01}
                    description="Nucleus sampling threshold"
                    onChange={(v) => setParams({ ...params, top_p: v })}
                  />
                </div>

                <div className="flex items-center justify-between py-2 border-t border-gray-700">
                  <div>
                    <div className="text-xs font-medium text-gray-300">Cleanup Voice</div>
                    <div className="text-xs text-gray-500">Denoise reference clips (for mic recordings with background noise)</div>
                  </div>
                  <button
                    onClick={() => setParams({ ...params, cleanup_voice: !params.cleanup_voice })}
                    className={`relative inline-flex h-5 w-9 items-center rounded-full transition-colors ${params.cleanup_voice ? "bg-indigo-600" : "bg-gray-600"}`}
                  >
                    <span className={`inline-block h-3.5 w-3.5 transform rounded-full bg-white transition-transform ${params.cleanup_voice ? "translate-x-4" : "translate-x-0.5"}`} />
                  </button>
                </div>

                <div className="flex items-center justify-between py-2 border-t border-gray-700">
                  <div>
                    <div className="text-xs font-medium text-gray-300">Fixed Seed</div>
                    <div className="text-xs text-gray-500">Lock generation for consistent output (blank = random)</div>
                  </div>
                  <input
                    type="number"
                    value={params.seed ?? ""}
                    onChange={(e) => setParams({ ...params, seed: e.target.value ? parseInt(e.target.value, 10) : null })}
                    placeholder="Random"
                    className="w-24 px-2 py-1 text-xs bg-gray-700 border border-gray-600 rounded text-gray-200 placeholder-gray-500"
                  />
                </div>

                <div className="flex gap-2">
                  <button
                    onClick={() => updateParamsMutation.mutate(params)}
                    disabled={updateParamsMutation.isPending}
                    className="px-3 py-1.5 text-xs bg-indigo-600 text-white rounded hover:bg-indigo-500 disabled:opacity-50 transition-colors"
                  >
                    {updateParamsMutation.isPending ? "Saving..." : "Save Parameters"}
                  </button>
                  <button
                    onClick={() =>
                      setParams({
                        temperature: 0.55,
                        repetition_penalty: 5.0,
                        top_k: 50,
                        top_p: 0.85,
                        speed: 1.0,
                        gpt_cond_len: 12,
                        cleanup_voice: false,
                        seed: null,
                      })
                    }
                    className="px-3 py-1.5 text-xs bg-gray-700 text-gray-300 rounded hover:bg-gray-600 transition-colors"
                  >
                    Reset Defaults
                  </button>
                </div>
              </div>
            )}
          </div>
        </div>
      )}

      {showDeleteProfileConfirm && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50">
          <div className="bg-white dark:bg-gray-800 rounded-lg shadow-xl w-full max-w-sm mx-4 p-6">
            <h3 className="text-lg font-semibold text-gray-900 dark:text-gray-100 mb-2">
              Delete Voice Profile
            </h3>
            <p className="text-sm text-gray-600 dark:text-gray-400 mb-6">
              Are you sure you want to delete &ldquo;{profile.name}&rdquo; and all its reference clips? This cannot be undone.
            </p>
            <div className="flex justify-end gap-3">
              <button
                onClick={() => setShowDeleteProfileConfirm(false)}
                className="px-4 py-2 text-sm font-medium text-gray-700 dark:text-gray-300 bg-gray-100 dark:bg-gray-700 rounded-md hover:bg-gray-200 dark:hover:bg-gray-600 transition-colors"
              >
                Cancel
              </button>
              <button
                onClick={() => {
                  setShowDeleteProfileConfirm(false);
                  onDelete();
                }}
                disabled={isDeleting}
                className="px-4 py-2 text-sm font-medium text-white bg-red-600 rounded-md hover:bg-red-700 disabled:opacity-50 transition-colors"
              >
                Delete
              </button>
            </div>
          </div>
        </div>
      )}

      {deletingClipId !== null && (() => {
        const clip = profile.clips.find((c) => c.id === deletingClipId);
        return (
          <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50">
            <div className="bg-white dark:bg-gray-800 rounded-lg shadow-xl w-full max-w-sm mx-4 p-6">
              <h3 className="text-lg font-semibold text-gray-900 dark:text-gray-100 mb-2">
                Remove Clip
              </h3>
              <p className="text-sm text-gray-600 dark:text-gray-400 mb-6">
                Remove &ldquo;{clip?.original_filename || `Clip ${(clip?.clip_order ?? 0) + 1}`}&rdquo; from this voice profile? This cannot be undone.
              </p>
              <div className="flex justify-end gap-3">
                <button
                  onClick={() => setDeletingClipId(null)}
                  className="px-4 py-2 text-sm font-medium text-gray-700 dark:text-gray-300 bg-gray-100 dark:bg-gray-700 rounded-md hover:bg-gray-200 dark:hover:bg-gray-600 transition-colors"
                >
                  Cancel
                </button>
                <button
                  onClick={() => {
                    removeClipMutation.mutate(deletingClipId);
                    setDeletingClipId(null);
                  }}
                  disabled={removeClipMutation.isPending}
                  className="px-4 py-2 text-sm font-medium text-white bg-red-600 rounded-md hover:bg-red-700 disabled:opacity-50 transition-colors"
                >
                  Remove
                </button>
              </div>
            </div>
          </div>
        );
      })()}
    </div>
  );
}

function ParamSlider({
  label,
  value,
  min,
  max,
  step,
  description,
  onChange,
}: {
  label: string;
  value: number;
  min: number;
  max: number;
  step: number;
  description: string;
  onChange: (value: number) => void;
}) {
  return (
    <div className="space-y-1">
      <div className="flex items-center justify-between">
        <label className="text-xs font-medium text-gray-300">{label}</label>
        <span className="text-xs text-indigo-400 font-mono tabular-nums">
          {Number.isInteger(step) ? value : value.toFixed(2)}
        </span>
      </div>
      <input
        type="range"
        min={min}
        max={max}
        step={step}
        value={value}
        onChange={(e) => onChange(parseFloat(e.target.value))}
        className="w-full h-1.5 bg-gray-700 rounded-lg appearance-none cursor-pointer accent-indigo-500"
      />
      <div className="text-[10px] text-gray-500">{description}</div>
    </div>
  );
}

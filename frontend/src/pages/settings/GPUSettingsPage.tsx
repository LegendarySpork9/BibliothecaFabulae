import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Activity, Cpu, Globe, Server } from "lucide-react";
import { useState } from "react";

import { checkGPUHealth, getGPUConfig, getGPUQueue, updateGPUConfig } from "../../api/gpu";
import { CardSkeleton } from "../../components/ui/LoadingSkeleton";
import { useToast } from "../../hooks/useToast";

export function GPUSettingsPage() {
  const { showToast } = useToast();
  const queryClient = useQueryClient();

  const configQuery = useQuery({
    queryKey: ["gpu-config"],
    queryFn: getGPUConfig,
  });

  const queueQuery = useQuery({
    queryKey: ["gpu-queue"],
    queryFn: getGPUQueue,
  });

  const updateMutation = useMutation({
    mutationFn: updateGPUConfig,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["gpu-config"] });
      showToast("GPU configuration updated", "success");
    },
    onError: () => showToast("Failed to update configuration", "error"),
  });

  const healthMutation = useMutation({
    mutationFn: checkGPUHealth,
    onSuccess: (data) => {
      queryClient.invalidateQueries({ queryKey: ["gpu-config"] });
      if (data.status === "online") {
        showToast("GPU worker is online", "success");
      } else {
        showToast(data.error || `Status: ${data.status}`, "error");
      }
    },
    onError: () => showToast("Health check failed", "error"),
  });

  const config = configQuery.data;
  const queue = queueQuery.data;

  const [workerUrl, setWorkerUrl] = useState<string | null>(null);
  const [apiKey, setApiKey] = useState<string | null>(null);

  const effectiveUrl = workerUrl ?? config?.worker_url ?? "";
  const effectiveApiKey = apiKey ?? config?.api_key ?? "";

  if (configQuery.isLoading) return <CardSkeleton />;

  const statusColor =
    config?.last_health_status === "online"
      ? "bg-green-500"
      : config?.last_health_status === "offline"
        ? "bg-red-500"
        : "bg-gray-500";

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-lg font-semibold text-gray-100">
          Character Voice Engine
        </h2>
        <p className="text-sm text-gray-400 mt-1">
          Configure how Coqui XTTS v2 runs for character voice cloning.
        </p>
      </div>

      <div className="bg-gray-800 rounded-lg border border-gray-700 p-6 space-y-4">
        <h3 className="font-medium text-gray-200">Mode</h3>

        <div className="space-y-3">
          <label className="flex items-start gap-3 p-3 rounded-lg border border-gray-600 cursor-pointer hover:border-gray-500 transition-colors">
            <input
              type="radio"
              name="mode"
              checked={config?.mode === "disabled"}
              onChange={() => updateMutation.mutate({ mode: "disabled" })}
              className="mt-1 text-indigo-600 focus:ring-indigo-500"
            />
            <div>
              <div className="font-medium text-gray-200">Disabled</div>
              <div className="text-xs text-gray-400">
                Character voices feature is off. Basic and Gendered TTS still
                available.
              </div>
            </div>
          </label>

          <label className="flex items-start gap-3 p-3 rounded-lg border border-gray-600 cursor-pointer hover:border-gray-500 transition-colors">
            <input
              type="radio"
              name="mode"
              checked={config?.mode === "local_cpu"}
              onChange={() => updateMutation.mutate({ mode: "local_cpu" })}
              className="mt-1 text-indigo-600 focus:ring-indigo-500"
            />
            <div>
              <div className="flex items-center gap-2">
                <Cpu className="h-4 w-4 text-amber-400" />
                <span className="font-medium text-gray-200">Local (CPU)</span>
              </div>
              <div className="text-xs text-gray-400 mt-0.5">
                XTTS runs on this server. Slow (~30-60s per paragraph). Suitable
                for testing or occasional use.
              </div>
            </div>
          </label>

          <label className="flex items-start gap-3 p-3 rounded-lg border border-gray-600 cursor-pointer hover:border-gray-500 transition-colors">
            <input
              type="radio"
              name="mode"
              checked={config?.mode === "remote_gpu"}
              onChange={() => updateMutation.mutate({ mode: "remote_gpu" })}
              className="mt-1 text-indigo-600 focus:ring-indigo-500"
            />
            <div>
              <div className="flex items-center gap-2">
                <Server className="h-4 w-4 text-green-400" />
                <span className="font-medium text-gray-200">
                  Remote GPU Worker
                </span>
              </div>
              <div className="text-xs text-gray-400 mt-0.5">
                XTTS runs on a separate GPU machine. Fast (~5-10s per
                paragraph).
              </div>
            </div>
          </label>
        </div>
      </div>

      {config?.mode === "remote_gpu" && (
        <div className="bg-gray-800 rounded-lg border border-gray-700 p-6 space-y-4">
          <div className="flex items-center justify-between">
            <h3 className="font-medium text-gray-200">GPU Worker Connection</h3>
            <div className="flex items-center gap-2">
              <span className={`h-2.5 w-2.5 rounded-full ${statusColor}`} />
              <span className="text-xs text-gray-400">
                {config.last_health_status || "Unknown"}
              </span>
            </div>
          </div>

          <div>
            <label className="block text-sm font-medium text-gray-300 mb-1">
              Worker URL
            </label>
            <div className="flex items-center gap-1.5 mb-1">
              <Globe className="h-3.5 w-3.5 text-gray-500" />
              <span className="text-xs text-gray-500">
                Route through Cloudflare Zero Trust for remote access
              </span>
            </div>
            <input
              type="url"
              value={effectiveUrl}
              onChange={(e) => setWorkerUrl(e.target.value)}
              placeholder="https://gpu.yourdomain.com"
              className="w-full px-3 py-2 bg-gray-700 border border-gray-600 rounded-lg text-gray-100 placeholder-gray-500 focus:ring-2 focus:ring-indigo-500 focus:border-transparent"
            />
          </div>

          <div>
            <label className="block text-sm font-medium text-gray-300 mb-1">
              API Key
            </label>
            <input
              type="password"
              value={effectiveApiKey}
              onChange={(e) => setApiKey(e.target.value)}
              placeholder="Shared secret for authentication"
              className="w-full px-3 py-2 bg-gray-700 border border-gray-600 rounded-lg text-gray-100 placeholder-gray-500 focus:ring-2 focus:ring-indigo-500 focus:border-transparent"
            />
          </div>

          <div className="flex gap-3">
            <button
              onClick={() =>
                updateMutation.mutate({
                  worker_url: effectiveUrl,
                  api_key: effectiveApiKey,
                })
              }
              disabled={updateMutation.isPending}
              className="px-4 py-2 bg-indigo-600 text-white text-sm font-medium rounded-lg hover:bg-indigo-500 disabled:opacity-50 transition-colors"
            >
              Save
            </button>
            <button
              onClick={() => healthMutation.mutate()}
              disabled={healthMutation.isPending}
              className="flex items-center gap-2 px-4 py-2 bg-gray-700 text-gray-200 text-sm font-medium rounded-lg hover:bg-gray-600 disabled:opacity-50 transition-colors"
            >
              <Activity className="h-4 w-4" />
              {healthMutation.isPending ? "Checking..." : "Test Connection"}
            </button>
          </div>

          {config.last_health_check && (
            <p className="text-xs text-gray-500">
              Last checked:{" "}
              {new Date(config.last_health_check).toLocaleString()}
            </p>
          )}
        </div>
      )}

      {config?.mode !== "disabled" && queue && queue.length > 0 && (
        <div className="bg-gray-800 rounded-lg border border-gray-700 p-6 space-y-3">
          <h3 className="font-medium text-gray-200">Job Queue</h3>
          <div className="space-y-2">
            {queue.map((job) => (
              <div
                key={job.id}
                className="flex items-center justify-between py-2 px-3 bg-gray-750 rounded-lg text-sm"
              >
                <span className="text-gray-300">
                  Job #{job.id} — Fic {job.fic_id}, Chapter {job.chapter_id}
                </span>
                <span
                  className={`px-2 py-0.5 rounded-full text-xs ${
                    job.status === "queued"
                      ? "bg-amber-500/10 text-amber-400"
                      : job.status === "processing"
                        ? "bg-blue-500/10 text-blue-400"
                        : job.status === "complete"
                          ? "bg-green-500/10 text-green-400"
                          : "bg-red-500/10 text-red-400"
                  }`}
                >
                  {job.status}
                </span>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

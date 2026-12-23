import {
  CheckCircle,
  ClipboardCopy,
  Loader2,
  XCircle,
} from "lucide-react";
import { useContext, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import {
  getScannerConfig,
  getScannerConfigSnippet,
  updateScannerConfig,
  type ScannerConfig,
} from "../../api/scanner";
import { CardSkeleton } from "../../components/ui/LoadingSkeleton";
import { ToastContext } from "../../contexts/ToastContext";

export function ScannerSettingsPage() {
  const { showToast } = useContext(ToastContext);
  const queryClient = useQueryClient();
  const [configPath, setConfigPath] = useState("");
  const [snippetJson, setSnippetJson] = useState<string | null>(null);
  const [initialized, setInitialized] = useState(false);

  const { data: config, isLoading } = useQuery<ScannerConfig>({
    queryKey: ["scanner", "config"],
    queryFn: getScannerConfig,
  });

  if (config?.config_path && !initialized) {
    setConfigPath(config.config_path);
    setInitialized(true);
  }

  const saveMutation = useMutation({
    mutationFn: () => updateScannerConfig(configPath),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["scanner"] });
      showToast("Scanner config path saved", "success");
    },
    onError: () => showToast("Failed to save config path", "error"),
  });

  const snippetMutation = useMutation({
    mutationFn: getScannerConfigSnippet,
    onSuccess: (data) => setSnippetJson(data.snippet_json),
    onError: () => showToast("Failed to generate snippet", "error"),
  });

  const copySnippet = () => {
    if (snippetJson) {
      navigator.clipboard.writeText(snippetJson);
      showToast("Snippet copied to clipboard", "success");
    }
  };

  if (isLoading) {
    return (
      <div className="space-y-6">
        <CardSkeleton />
        <CardSkeleton />
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-lg font-semibold text-gray-900 dark:text-gray-100">
          Scanner Integration
        </h2>
        <p className="text-sm text-gray-500 dark:text-gray-400">
          Configure integration with the Archive Scanner. The Scanner must be in
          SQLite mode so this application can read its discovered works.
        </p>
      </div>

      <div className="rounded-lg border border-gray-200 p-4 dark:border-gray-700">
        <h3 className="mb-3 text-sm font-medium text-gray-900 dark:text-gray-100">
          Scanner Config Path
        </h3>
        <p className="mb-3 text-xs text-gray-500 dark:text-gray-400">
          Absolute path to the Archive Scanner's <code>config.json</code> file.
        </p>

        <div className="flex gap-2">
          <input
            type="text"
            value={configPath}
            onChange={(e) => setConfigPath(e.target.value)}
            placeholder="C:\Path\To\Archive Scanner\config.json"
            className="flex-1 rounded-lg border border-gray-300 px-3 py-2 text-sm dark:border-gray-600 dark:bg-gray-700 dark:text-gray-100"
          />
          <button
            onClick={() => saveMutation.mutate()}
            disabled={saveMutation.isPending}
            className="inline-flex items-center gap-2 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700 disabled:opacity-50"
          >
            {saveMutation.isPending && (
              <Loader2 className="h-4 w-4 animate-spin" />
            )}
            Save
          </button>
        </div>

        {config && config.config_path && (
          <div className="mt-2 flex items-center gap-2 text-xs">
            {config.config_exists ? (
              <>
                <CheckCircle className="h-4 w-4 text-green-500" />
                <span className="text-green-600 dark:text-green-400">
                  Config file found
                </span>
                {config.storage_mode && (
                  <span className="text-gray-400">
                    (storage mode: {config.storage_mode})
                  </span>
                )}
              </>
            ) : (
              <>
                <XCircle className="h-4 w-4 text-red-500" />
                <span className="text-red-600 dark:text-red-400">
                  Config file not found
                </span>
              </>
            )}
          </div>
        )}

        {config?.config_exists && config.storage_mode === "sqlite" && (
          <div className="mt-2 flex items-center gap-2 text-xs">
            {config.db_accessible ? (
              <>
                <CheckCircle className="h-4 w-4 text-green-500" />
                <span className="text-green-600 dark:text-green-400">
                  Scanner database accessible
                </span>
                {config.db_resolved_path && (
                  <span className="text-gray-400">
                    ({config.db_resolved_path})
                  </span>
                )}
              </>
            ) : (
              <>
                <XCircle className="h-4 w-4 text-red-500" />
                <span className="text-red-600 dark:text-red-400">
                  {config.db_error || "Scanner database not accessible"}
                </span>
              </>
            )}
          </div>
        )}

        {config?.storage_mode === "json" && (
          <p className="mt-2 text-xs text-amber-600 dark:text-amber-400">
            The Scanner is in JSON mode. Switch it to SQLite mode for the
            integration to work. Use the config snippet below.
          </p>
        )}
      </div>

      <div className="rounded-lg border border-gray-200 p-4 dark:border-gray-700">
        <h3 className="mb-3 text-sm font-medium text-gray-900 dark:text-gray-100">
          Config Snippet
        </h3>
        <p className="mb-3 text-xs text-gray-500 dark:text-gray-400">
          Generate the <code>storage</code> section to paste into the Scanner's{" "}
          <code>config.json</code>. This sets the Scanner to SQLite mode with
          its own database.
        </p>

        <button
          onClick={() => snippetMutation.mutate()}
          disabled={snippetMutation.isPending}
          className="inline-flex items-center gap-2 rounded-lg border border-gray-300 px-3 py-2 text-sm text-gray-700 hover:bg-gray-50 dark:border-gray-600 dark:text-gray-300 dark:hover:bg-gray-700"
        >
          {snippetMutation.isPending && (
            <Loader2 className="h-4 w-4 animate-spin" />
          )}
          Generate Snippet
        </button>

        {snippetJson && (
          <div className="mt-3">
            <div className="flex items-center justify-between mb-1">
              <span className="text-xs font-medium text-gray-500 dark:text-gray-400">
                Paste this into your Scanner's config.json:
              </span>
              <button
                onClick={copySnippet}
                className="inline-flex items-center gap-1 text-xs text-blue-600 hover:underline dark:text-blue-400"
              >
                <ClipboardCopy className="h-3 w-3" />
                Copy
              </button>
            </div>
            <pre className="overflow-x-auto rounded-lg bg-gray-900 p-3 text-xs text-green-400">
              {snippetJson}
            </pre>
          </div>
        )}
      </div>
    </div>
  );
}

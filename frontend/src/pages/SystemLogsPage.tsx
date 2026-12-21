import { ChevronDown, Search, Trash2 } from "lucide-react";
import { useContext, useState, type ReactNode } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { getSystemLogs, purgeSystemLogs, type SystemLog } from "../api/systemLogs";
import { TableSkeleton } from "../components/ui/LoadingSkeleton";
import { ToastContext } from "../contexts/ToastContext";

function formatJson(value: unknown, indent = 0): ReactNode {
  const pad = "  ".repeat(indent);
  const pad1 = "  ".repeat(indent + 1);

  if (value === null) {
    return <span className="text-gray-500 dark:text-gray-500">null</span>;
  }

  if (typeof value === "boolean") {
    return <span className="text-purple-600 dark:text-purple-400">{value ? "true" : "false"}</span>;
  }

  if (typeof value === "number") {
    return <span className="text-amber-600 dark:text-amber-400">{value}</span>;
  }

  if (typeof value === "string") {
    if (value.includes("\n")) {
      return (
        <span className="text-green-600 dark:text-green-400">
          {"\""}
          {value.split("\n").map((line, i, arr) => (
            <span key={i}>
              {line}
              {i < arr.length - 1 && <>{"\n"}</>}
            </span>
          ))}
          {"\""}
        </span>
      );
    }
    return <span className="text-green-600 dark:text-green-400">"{value}"</span>;
  }

  if (Array.isArray(value)) {
    if (value.length === 0) return <span className="text-gray-400">[]</span>;
    return (
      <>
        {"[\n"}
        {value.map((item, i) => (
          <span key={i}>
            {pad1}{formatJson(item, indent + 1)}
            {i < value.length - 1 ? "," : ""}
            {"\n"}
          </span>
        ))}
        {pad}{"]"}
      </>
    );
  }

  if (typeof value === "object") {
    const entries = Object.entries(value as Record<string, unknown>);
    if (entries.length === 0) return <span className="text-gray-400">{"{}"}</span>;
    return (
      <>
        {"{\n"}
        {entries.map(([k, v], i) => (
          <span key={k}>
            {pad1}<span className="text-cyan-600 dark:text-cyan-400">"{k}"</span>
            <span className="text-gray-500">: </span>
            {formatJson(v, indent + 1)}
            {i < entries.length - 1 ? "," : ""}
            {"\n"}
          </span>
        ))}
        {pad}{"}"}
      </>
    );
  }

  return <span className="text-gray-400">{String(value)}</span>;
}

const LEVEL_STYLES: Record<string, string> = {
  info: "bg-blue-100 dark:bg-blue-900/40 text-blue-700 dark:text-blue-300",
  warning: "bg-yellow-100 dark:bg-yellow-900/40 text-yellow-700 dark:text-yellow-300",
  error: "bg-red-100 dark:bg-red-900/40 text-red-700 dark:text-red-300",
};

export function SystemLogsPage() {
  const { showToast } = useContext(ToastContext);
  const queryClient = useQueryClient();

  const [logLevel, setLogLevel] = useState("");
  const [eventType, setEventType] = useState("");
  const [search, setSearch] = useState("");
  const [page, setPage] = useState(0);
  const [expandedId, setExpandedId] = useState<number | null>(null);
  const [showPurge, setShowPurge] = useState(false);
  const [retentionDays, setRetentionDays] = useState(30);
  const pageSize = 50;

  const { data, isLoading } = useQuery({
    queryKey: ["system-logs", logLevel, eventType, search, page],
    queryFn: () =>
      getSystemLogs({
        log_level: logLevel || undefined,
        event_type: eventType || undefined,
        search: search || undefined,
        limit: pageSize,
        offset: page * pageSize,
      }),
  });

  const purgeMutation = useMutation({
    mutationFn: () => purgeSystemLogs(retentionDays),
    onSuccess: (data) => {
      queryClient.invalidateQueries({ queryKey: ["system-logs"] });
      showToast(`Purged ${data.purged} old log entries`, "success");
      setShowPurge(false);
    },
    onError: () => showToast("Failed to purge logs", "error"),
  });

  const logs = data?.items || [];
  const total = data?.total || 0;
  const totalPages = Math.ceil(total / pageSize);

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-gray-900 dark:text-gray-100">
            System Logs
          </h1>
          <p className="text-sm text-gray-500 dark:text-gray-400 mt-1">
            {total} log entr{total !== 1 ? "ies" : "y"}
          </p>
        </div>
        <button
          onClick={() => setShowPurge(true)}
          className="flex items-center gap-2 px-3 py-2 text-sm font-medium text-red-600 dark:text-red-400 border border-red-300 dark:border-red-700 rounded-lg hover:bg-red-50 dark:hover:bg-red-900/20 transition-colors"
        >
          <Trash2 className="h-4 w-4" />
          Purge Old Logs
        </button>
      </div>

      <div className="flex flex-wrap items-center gap-3">
        <select
          value={logLevel}
          onChange={(e) => { setLogLevel(e.target.value); setPage(0); }}
          className="rounded-lg border border-gray-300 dark:border-gray-600 bg-white dark:bg-gray-700 text-gray-900 dark:text-gray-100 px-3 py-2 text-sm"
        >
          <option value="">All Levels</option>
          <option value="info">Info</option>
          <option value="warning">Warning</option>
          <option value="error">Error</option>
        </select>

        <select
          value={eventType}
          onChange={(e) => { setEventType(e.target.value); setPage(0); }}
          className="rounded-lg border border-gray-300 dark:border-gray-600 bg-white dark:bg-gray-700 text-gray-900 dark:text-gray-100 px-3 py-2 text-sm"
        >
          <option value="">All Types</option>
          <option value="import">Import</option>
          <option value="sync">Sync</option>
          <option value="update_check">Update Check</option>
          <option value="audio">Audio</option>
          <option value="dialogue">Dialogue</option>
          <option value="voice_profile">Voice Profile</option>
          <option value="gpu">GPU</option>
          <option value="maintenance">Maintenance</option>
          <option value="auth_health">Auth Health</option>
          <option value="rate_limit">Rate Limit</option>
          <option value="validation">Validation</option>
          <option value="error">Error</option>
        </select>

        <div className="relative flex-1 min-w-[200px]">
          <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-gray-400" />
          <input
            type="text"
            value={search}
            onChange={(e) => { setSearch(e.target.value); setPage(0); }}
            placeholder="Search messages..."
            className="w-full pl-9 pr-3 py-2 rounded-lg border border-gray-300 dark:border-gray-600 bg-white dark:bg-gray-700 text-sm text-gray-900 dark:text-gray-100 focus:outline-none focus:ring-2 focus:ring-indigo-500"
          />
        </div>
      </div>

      {isLoading ? (
        <TableSkeleton rows={5} />
      ) : logs.length === 0 ? (
        <div className="text-center py-16 bg-white dark:bg-gray-800 border border-gray-200 dark:border-gray-700 rounded-lg">
          <p className="text-gray-500 dark:text-gray-400">No log entries found.</p>
        </div>
      ) : (
        <div className="bg-white dark:bg-gray-800 border border-gray-200 dark:border-gray-700 rounded-lg overflow-hidden">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-gray-200 dark:border-gray-700 text-left text-xs font-medium text-gray-500 dark:text-gray-400 uppercase tracking-wider">
                <th className="px-4 py-3">Time</th>
                <th className="px-4 py-3">Level</th>
                <th className="px-4 py-3">Type</th>
                <th className="px-4 py-3 hidden sm:table-cell">Source</th>
                <th className="px-4 py-3">Message</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-gray-100 dark:divide-gray-700">
              {logs.map((log: SystemLog) => (
                <>
                  <tr
                    key={log.id}
                    onClick={() =>
                      setExpandedId(expandedId === log.id ? null : log.id)
                    }
                    className="cursor-pointer hover:bg-gray-50 dark:hover:bg-gray-700/50 transition-colors"
                  >
                    <td className="px-4 py-3 whitespace-nowrap text-xs text-gray-500 dark:text-gray-400">
                      {log.created_at
                        ? new Date(log.created_at).toLocaleString()
                        : "—"}
                    </td>
                    <td className="px-4 py-3">
                      <span
                        className={`inline-block px-2 py-0.5 text-xs rounded-full ${
                          LEVEL_STYLES[log.log_level] || LEVEL_STYLES.info
                        }`}
                      >
                        {log.log_level}
                      </span>
                    </td>
                    <td className="px-4 py-3 text-xs text-gray-700 dark:text-gray-300">
                      {log.event_type}
                    </td>
                    <td className="px-4 py-3 text-xs text-gray-500 dark:text-gray-400 hidden sm:table-cell">
                      {log.source_site?.toUpperCase() || "—"}
                    </td>
                    <td className="px-4 py-3 text-gray-900 dark:text-gray-100 max-w-md truncate">
                      {log.details && (
                        <ChevronDown
                          className={`inline h-3 w-3 mr-1 transition-transform ${
                            expandedId === log.id ? "rotate-180" : ""
                          }`}
                        />
                      )}
                      {log.message}
                    </td>
                  </tr>
                  {expandedId === log.id && log.details && (
                    <tr key={`${log.id}-details`}>
                      <td colSpan={5} className="px-4 py-3 bg-gray-50 dark:bg-gray-900">
                        <pre className="text-xs whitespace-pre-wrap font-mono max-h-48 overflow-auto">
                          {(() => {
                            try {
                              const parsed = JSON.parse(log.details);
                              return formatJson(parsed);
                            } catch {
                              return <span className="text-gray-600 dark:text-gray-400">{log.details}</span>;
                            }
                          })()}
                        </pre>
                      </td>
                    </tr>
                  )}
                </>
              ))}
            </tbody>
          </table>
        </div>
      )}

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

      {showPurge && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50">
          <div className="bg-white dark:bg-gray-800 rounded-lg shadow-xl w-full max-w-sm mx-4 p-6">
            <h3 className="text-lg font-semibold text-gray-900 dark:text-gray-100 mb-4">
              Purge Old Logs
            </h3>
            <div className="mb-4">
              <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-1">
                Delete logs older than (days)
              </label>
              <input
                type="number"
                value={retentionDays}
                onChange={(e) => setRetentionDays(Number(e.target.value))}
                min={1}
                className="w-full rounded-lg border border-gray-300 dark:border-gray-600 bg-white dark:bg-gray-700 px-3 py-2 text-sm text-gray-900 dark:text-gray-100 focus:outline-none focus:ring-2 focus:ring-indigo-500"
              />
            </div>
            <div className="flex justify-end gap-3">
              <button
                onClick={() => setShowPurge(false)}
                className="px-4 py-2 text-sm font-medium text-gray-700 dark:text-gray-300 bg-gray-100 dark:bg-gray-700 rounded-md hover:bg-gray-200 dark:hover:bg-gray-600 transition-colors"
              >
                Cancel
              </button>
              <button
                onClick={() => purgeMutation.mutate()}
                disabled={purgeMutation.isPending}
                className="px-4 py-2 text-sm font-medium text-white bg-red-600 rounded-md hover:bg-red-700 disabled:opacity-50 transition-colors"
              >
                Purge
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

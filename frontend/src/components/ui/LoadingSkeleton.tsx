function Pulse({ className = "" }: { className?: string }) {
  return (
    <div
      className={`rounded bg-gray-200 dark:bg-gray-700 animate-pulse ${className}`}
    />
  );
}

export function CardSkeleton() {
  return (
    <div className="rounded-xl bg-white dark:bg-gray-800 shadow-sm border border-gray-200 dark:border-gray-700 p-6 space-y-4">
      <Pulse className="h-5 w-40" />
      <div className="space-y-2">
        <Pulse className="h-4 w-full" />
        <Pulse className="h-4 w-3/4" />
      </div>
    </div>
  );
}

export function ListSkeleton({ rows = 5 }: { rows?: number }) {
  return (
    <div className="space-y-3">
      {Array.from({ length: rows }, (_, i) => (
        <div key={i} className="flex items-center justify-between">
          <Pulse className="h-4 w-48" />
          <Pulse className="h-4 w-12" />
        </div>
      ))}
    </div>
  );
}

export function GridSkeleton({ cards = 6 }: { cards?: number }) {
  return (
    <div className="grid gap-4 grid-cols-1 sm:grid-cols-2 lg:grid-cols-3">
      {Array.from({ length: cards }, (_, i) => (
        <div
          key={i}
          className="bg-white dark:bg-gray-800 border border-gray-200 dark:border-gray-700 rounded-lg p-4 space-y-3"
        >
          <div className="flex items-start justify-between">
            <Pulse className="h-5 w-40" />
            <Pulse className="h-4 w-4 rounded-full" />
          </div>
          <Pulse className="h-3 w-28" />
          <div className="flex gap-2">
            <Pulse className="h-5 w-12 rounded-full" />
            <Pulse className="h-5 w-16 rounded-full" />
            <Pulse className="h-3 w-14 mt-1" />
          </div>
        </div>
      ))}
    </div>
  );
}

export function TableSkeleton({ rows = 5 }: { rows?: number }) {
  return (
    <div className="bg-white dark:bg-gray-800 border border-gray-200 dark:border-gray-700 rounded-lg overflow-hidden">
      <div className="px-4 py-3 border-b border-gray-200 dark:border-gray-700 flex gap-6">
        <Pulse className="h-3 w-16" />
        <Pulse className="h-3 w-12" />
        <Pulse className="h-3 w-12" />
        <Pulse className="h-3 w-20" />
        <Pulse className="h-3 w-48 flex-1" />
      </div>
      {Array.from({ length: rows }, (_, i) => (
        <div
          key={i}
          className="px-4 py-3 border-b border-gray-100 dark:border-gray-700 last:border-b-0 flex gap-6"
        >
          <Pulse className="h-4 w-24" />
          <Pulse className="h-4 w-12 rounded-full" />
          <Pulse className="h-4 w-16" />
          <Pulse className="h-4 w-14" />
          <Pulse className="h-4 flex-1" />
        </div>
      ))}
    </div>
  );
}

export function DetailSkeleton() {
  return (
    <div className="space-y-6">
      <div className="flex items-center gap-4">
        <Pulse className="h-5 w-5 rounded" />
        <Pulse className="h-7 w-64" />
      </div>
      <div className="bg-white dark:bg-gray-800 border border-gray-200 dark:border-gray-700 rounded-lg p-6 space-y-4">
        <Pulse className="h-4 w-40" />
        <div className="flex gap-2">
          <Pulse className="h-5 w-12 rounded-full" />
          <Pulse className="h-5 w-16 rounded-full" />
          <Pulse className="h-5 w-20 rounded-full" />
        </div>
        <div className="space-y-2">
          <Pulse className="h-4 w-full" />
          <Pulse className="h-4 w-5/6" />
          <Pulse className="h-4 w-2/3" />
        </div>
        <div className="space-y-2 pt-2">
          {[1, 2, 3].map((i) => (
            <div key={i} className="flex gap-3">
              <Pulse className="h-4 w-24" />
              <div className="flex gap-1.5">
                <Pulse className="h-5 w-20 rounded-full" />
                <Pulse className="h-5 w-24 rounded-full" />
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}

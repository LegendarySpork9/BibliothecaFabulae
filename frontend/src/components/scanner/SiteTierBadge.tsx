interface SiteTierBadgeProps {
  tier: number;
  tierLabel: string;
}

export function SiteTierBadge({ tier, tierLabel }: SiteTierBadgeProps) {
  if (tier === 1) {
    return (
      <span className="inline-flex items-center rounded-full bg-green-100 px-2 py-0.5 text-xs font-medium text-green-700 dark:bg-green-900/30 dark:text-green-400">
        {tierLabel}
      </span>
    );
  }

  return (
    <span
      className="inline-flex items-center rounded-full bg-amber-100 px-2 py-0.5 text-xs font-medium text-amber-700 dark:bg-amber-900/30 dark:text-amber-400"
      title="This adapter is experimental and may break without notice"
    >
      {tierLabel}
    </span>
  );
}

import clsx from "clsx";
import { NavLink, useLocation } from "react-router-dom";

import type { LucideIcon } from "lucide-react";

interface SidebarLinkProps {
  to: string;
  icon: LucideIcon;
  label: string;
  collapsed: boolean;
}

export function SidebarLink({
  to,
  icon: Icon,
  label,
  collapsed,
}: SidebarLinkProps) {
  const location = useLocation();

  const hasQuery = to.includes("?");
  const [toPath, toSearch] = hasQuery ? to.split("?") : [to, ""];

  const isMatch = hasQuery
    ? location.pathname === toPath && location.search === `?${toSearch}`
    : location.pathname === to && !location.search;

  return (
    <NavLink
      to={to}
      className={() =>
        clsx(
          "flex items-center gap-3 rounded-lg px-3 py-2 text-sm transition-colors",
          isMatch
            ? "bg-indigo-50 text-indigo-600 dark:bg-indigo-950 dark:text-indigo-400 font-medium"
            : "text-gray-700 dark:text-gray-300 hover:bg-gray-100 dark:hover:bg-gray-700"
        )
      }
    >
      <Icon className="h-5 w-5 shrink-0" />
      {!collapsed && <span className="truncate">{label}</span>}
    </NavLink>
  );
}

import {
  Archive,
  Bell,
  BellRing,
  BookOpen,
  ChevronDown,
  ChevronLeft,
  ChevronRight,
  Compass,
  Cpu,
  Download,
  FolderOpen,
  Globe,
  Globe2,
  HardDrive,
  Heart,
  LayoutDashboard,
  Languages,
  Link2,
  ListChecks,
  LogOut,
  Mail,
  Mic,
  Palette,
  Radar,
  RefreshCw,
  ScrollText,
  Search,
  Settings,
  Sparkles,
  Tags,
  UserCircle,
  Users,
  Volume2,
  X,
} from "lucide-react";
import { useEffect, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { useLocation } from "react-router-dom";

import { getUnreadCount } from "../../api/notifications";
import { useAuth } from "../../hooks/useAuth";
import { SidebarLink } from "./SidebarLink";

interface SidebarProps {
  open: boolean;
  collapsed: boolean;
  onClose: () => void;
  onToggleCollapse: () => void;
}

export function Sidebar({
  open,
  collapsed,
  onClose,
  onToggleCollapse,
}: SidebarProps) {
  const location = useLocation();
  const { logout } = useAuth();
  const [libraryExpanded, setLibraryExpanded] = useState(true);
  const [discoverExpanded, setDiscoverExpanded] = useState(false);
  const [settingsExpanded, setSettingsExpanded] = useState(false);

  const { data: unreadData } = useQuery({
    queryKey: ["notifications", "unread-count"],
    queryFn: getUnreadCount,
    refetchInterval: 10000,
  });

  const unreadCount = unreadData?.unread_count || 0;

  useEffect(() => {
    onClose();
    if (location.pathname.startsWith("/settings")) {
      setSettingsExpanded(true);
    }
    if (location.pathname.startsWith("/discover")) {
      setDiscoverExpanded(true);
    }
  }, [location.pathname, onClose]);

  useEffect(() => {
    const handleEscape = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        onClose();
      }
    };

    if (open) {
      document.addEventListener("keydown", handleEscape);

      return () => document.removeEventListener("keydown", handleEscape);
    }
  }, [open, onClose]);

  const navContent = (
    <>
      <div className="flex-1 overflow-y-auto py-4">
        <nav className="space-y-1 px-2">
          <SidebarLink
            to="/dashboard"
            icon={LayoutDashboard}
            label="Dashboard"
            collapsed={collapsed}
          />

          {!collapsed ? (
            <div>
              <button
                onClick={() => setLibraryExpanded(!libraryExpanded)}
                className="flex w-full items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium text-gray-600 dark:text-gray-400 hover:bg-gray-100 dark:hover:bg-gray-700 transition-colors"
              >
                <BookOpen className="h-5 w-5 shrink-0" />
                <span className="flex-1 text-left">Library</span>
                {libraryExpanded ? (
                  <ChevronDown className="h-4 w-4" />
                ) : (
                  <ChevronRight className="h-4 w-4" />
                )}
              </button>
              {libraryExpanded && (
                <div className="ml-6 mt-1 space-y-0.5">
                  <SidebarLink
                    to="/library"
                    icon={BookOpen}
                    label="All Fics"
                    collapsed={false}
                  />
                  <SidebarLink
                    to="/library?favourites=true"
                    icon={Heart}
                    label="Favourites"
                    collapsed={false}
                  />
                  <SidebarLink
                    to="/library/collections"
                    icon={FolderOpen}
                    label="Collections"
                    collapsed={false}
                  />
                  <SidebarLink
                    to="/library/bulk"
                    icon={ListChecks}
                    label="Bulk Operations"
                    collapsed={false}
                  />
                </div>
              )}
            </div>
          ) : (
            <SidebarLink
              to="/library"
              icon={BookOpen}
              label="Library"
              collapsed={collapsed}
            />
          )}

          {!collapsed ? (
            <div>
              <button
                onClick={() => setDiscoverExpanded(!discoverExpanded)}
                className="flex w-full items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium text-gray-600 dark:text-gray-400 hover:bg-gray-100 dark:hover:bg-gray-700 transition-colors"
              >
                <Compass className="h-5 w-5 shrink-0" />
                <span className="flex-1 text-left">Discover</span>
                {discoverExpanded ? (
                  <ChevronDown className="h-4 w-4" />
                ) : (
                  <ChevronRight className="h-4 w-4" />
                )}
              </button>
              {discoverExpanded && (
                <div className="ml-6 mt-1 space-y-0.5">
                  <SidebarLink
                    to="/discover"
                    icon={Sparkles}
                    label="New Works Feed"
                    collapsed={false}
                  />
                  <SidebarLink
                    to="/discover/tags"
                    icon={Tags}
                    label="Tracked Tags"
                    collapsed={false}
                  />
                </div>
              )}
            </div>
          ) : (
            <SidebarLink
              to="/discover"
              icon={Compass}
              label="Discover"
              collapsed={collapsed}
            />
          )}

          <SidebarLink
            to="/search"
            icon={Search}
            label="Search"
            collapsed={collapsed}
          />
          <SidebarLink
            to="/characters"
            icon={Users}
            label="Characters"
            collapsed={collapsed}
          />
          <SidebarLink
            to="/downloads"
            icon={Download}
            label="Downloads"
            collapsed={collapsed}
          />
          <SidebarLink
            to="/sites"
            icon={Globe2}
            label="Supported Sites"
            collapsed={collapsed}
          />
          <div className="relative">
            <SidebarLink
              to="/notifications"
              icon={Bell}
              label="Notifications"
              collapsed={collapsed}
            />
            {unreadCount > 0 && (
              <span className="absolute -top-0.5 left-5 flex h-4 min-w-[1rem] items-center justify-center rounded-full bg-red-500 px-1 text-[10px] font-bold text-white pointer-events-none">
                {unreadCount > 99 ? "99+" : unreadCount}
              </span>
            )}
          </div>

          {!collapsed ? (
            <div>
              <button
                onClick={() => setSettingsExpanded(!settingsExpanded)}
                className="flex w-full items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium text-gray-600 dark:text-gray-400 hover:bg-gray-100 dark:hover:bg-gray-700 transition-colors mt-4"
              >
                <Settings className="h-5 w-5 shrink-0" />
                <span className="flex-1 text-left">Settings</span>
                {settingsExpanded ? (
                  <ChevronDown className="h-4 w-4" />
                ) : (
                  <ChevronRight className="h-4 w-4" />
                )}
              </button>
              {settingsExpanded && (
                <div className="ml-6 mt-1 space-y-0.5">
                  <SidebarLink to="/settings/sources" icon={Globe} label="Sources" collapsed={false} />
                  <SidebarLink to="/settings/sync" icon={RefreshCw} label="Sync" collapsed={false} />
                  <SidebarLink to="/settings/collections" icon={FolderOpen} label="Collections" collapsed={false} />
                  <SidebarLink to="/settings/tags" icon={Tags} label="Tags" collapsed={false} />
                  <SidebarLink to="/settings/audio" icon={Volume2} label="Audio" collapsed={false} />
                  <SidebarLink to="/settings/gpu" icon={Cpu} label="GPU" collapsed={false} />
                  <SidebarLink to="/settings/voices" icon={Mic} label="Voices" collapsed={false} />
                  <SidebarLink to="/settings/aliases" icon={Link2} label="Aliases" collapsed={false} />
                  <SidebarLink to="/settings/pronunciation" icon={Languages} label="Pronunciation" collapsed={false} />
                  <SidebarLink to="/settings/scanner" icon={Radar} label="Scanner" collapsed={false} />
                  <SidebarLink to="/settings/theme" icon={Palette} label="Theme" collapsed={false} />
                  <SidebarLink to="/settings/storage" icon={HardDrive} label="Storage" collapsed={false} />
                  <SidebarLink to="/settings/smtp" icon={Mail} label="SMTP" collapsed={false} />
                  <SidebarLink to="/settings/notifications" icon={BellRing} label="Notification Prefs" collapsed={false} />
                  <SidebarLink to="/settings/backup" icon={Archive} label="Backup" collapsed={false} />
                  <SidebarLink to="/settings/account" icon={UserCircle} label="Account" collapsed={false} />
                  <SidebarLink to="/settings/logs" icon={ScrollText} label="System Logs" collapsed={false} />
                </div>
              )}
            </div>
          ) : (
            <SidebarLink
              to="/settings/storage"
              icon={Settings}
              label="Settings"
              collapsed={collapsed}
            />
          )}
        </nav>
      </div>

      <div className="border-t border-gray-200 dark:border-gray-700 p-2">
        <button
          onClick={logout}
          className="flex w-full items-center gap-3 rounded-lg px-3 py-2 text-sm text-gray-600 dark:text-gray-400 hover:bg-gray-100 dark:hover:bg-gray-700 transition-colors"
        >
          <LogOut className="h-5 w-5 shrink-0" />
          {!collapsed && <span>Logout</span>}
        </button>

        <button
          onClick={onToggleCollapse}
          className="hidden md:flex w-full items-center gap-3 rounded-lg px-3 py-2 text-sm text-gray-600 dark:text-gray-400 hover:bg-gray-100 dark:hover:bg-gray-700 transition-colors"
        >
          {collapsed ? (
            <ChevronRight className="h-5 w-5 shrink-0" />
          ) : (
            <>
              <ChevronLeft className="h-5 w-5 shrink-0" />
              <span>Collapse</span>
            </>
          )}
        </button>
      </div>
    </>
  );

  return (
    <>
      {/* Mobile overlay */}
      {open && (
        <div
          className="fixed inset-0 z-40 bg-black/50 md:hidden"
          onClick={onClose}
        />
      )}

      {/* Mobile sidebar */}
      <div
        className={`fixed inset-y-0 left-0 z-50 w-64 bg-white dark:bg-gray-800 shadow-xl transform transition-transform duration-300 md:hidden ${
          open ? "translate-x-0" : "-translate-x-full"
        }`}
      >
        <div className="flex h-14 items-center justify-between px-4 border-b border-gray-200 dark:border-gray-700">
          <div className="flex items-center gap-2">
            <img src="/logo.png" alt="Logo" className="h-8 w-8" />
            <span className="text-lg font-bold text-gray-900 dark:text-gray-100">
              Bibliotheca Fabulae
            </span>
          </div>
          <button
            onClick={onClose}
            className="p-1 rounded-lg text-gray-400 hover:text-gray-600 dark:hover:text-gray-300"
          >
            <X className="h-5 w-5" />
          </button>
        </div>
        <div className="flex flex-col h-[calc(100%-3.5rem)]">{navContent}</div>
      </div>

      {/* Desktop sidebar */}
      <div
        className={`hidden md:flex md:flex-col md:fixed md:inset-y-0 md:left-0 bg-white dark:bg-gray-800 border-r border-gray-200 dark:border-gray-700 transition-all duration-300 ${
          collapsed ? "md:w-16" : "md:w-64"
        }`}
      >
        <div className="flex h-14 items-center px-4 border-b border-gray-200 dark:border-gray-700">
          {!collapsed ? (
            <div className="flex items-center gap-2">
              <img src="/logo.png" alt="Logo" className="h-8 w-8" />
              <span className="text-lg font-bold text-gray-900 dark:text-gray-100 truncate">
                Bibliotheca Fabulae
              </span>
            </div>
          ) : (
            <img src="/logo.png" alt="Logo" className="h-8 w-8 mx-auto" />
          )}
        </div>
        <div className="flex flex-col flex-1 overflow-hidden">{navContent}</div>
      </div>
    </>
  );
}

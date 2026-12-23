import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";

import { AuthGuard } from "./components/guards/AuthGuard";
import { SetupGuard } from "./components/guards/SetupGuard";
import { AppLayout } from "./components/layout/AppLayout";
import { AuthProvider } from "./contexts/AuthContext";
import { ThemeProvider } from "./contexts/ThemeContext";
import { ToastProvider } from "./contexts/ToastContext";
import { DashboardPage } from "./pages/DashboardPage";
import { DownloadsPage } from "./pages/DownloadsPage";
import { FicDetailPage } from "./pages/FicDetailPage";
import { LibraryPage } from "./pages/LibraryPage";
import { LoginPage } from "./pages/LoginPage";
import { NotificationsPage } from "./pages/NotificationsPage";
import { SitesPage } from "./pages/SitesPage";
import { AccountSettingsPage } from "./pages/settings/AccountSettingsPage";
import { BackupSettingsPage } from "./pages/settings/BackupSettingsPage";
import { NotificationPrefsPage } from "./pages/settings/NotificationPrefsPage";
import { SettingsLayout } from "./pages/settings/SettingsLayout";
import { EmailSettingsPage } from "./pages/settings/EmailSettingsPage";
import { SourcesSettingsPage } from "./pages/settings/SourcesSettingsPage";
import { StorageSettingsPage } from "./pages/settings/StorageSettingsPage";
import { SyncSettingsPage } from "./pages/settings/SyncSettingsPage";
import { ThemeSettingsPage } from "./pages/settings/ThemeSettingsPage";
import { CollectionDetailPage } from "./pages/CollectionDetailPage";
import { CollectionsPage } from "./pages/CollectionsPage";
import { BulkOperationsPage } from "./pages/BulkOperationsPage";
import { ReaderPage } from "./pages/ReaderPage";
import { SearchPage } from "./pages/SearchPage";
import { SystemLogsPage } from "./pages/SystemLogsPage";
import { CollectionsSettingsPage } from "./pages/settings/CollectionsSettingsPage";
import { TagsSettingsPage } from "./pages/settings/TagsSettingsPage";
import { AudioSettingsPage } from "./pages/settings/AudioSettingsPage";
import { GPUSettingsPage } from "./pages/settings/GPUSettingsPage";
import { SpeakerAliasesPage } from "./pages/settings/SpeakerAliasesPage";
import { VoiceProfilesPage } from "./pages/settings/VoiceProfilesPage";
import { CharactersPage } from "./pages/CharactersPage";
import { PronunciationPage } from "./pages/settings/PronunciationPage";
import { ScannerSettingsPage } from "./pages/settings/ScannerSettingsPage";
import { DiscoveryFeedPage } from "./pages/DiscoveryFeedPage";
import { TrackedTagsPage } from "./pages/TrackedTagsPage";
import { SetupWizard } from "./pages/setup/SetupWizard";

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      retry: 1,
      staleTime: 30_000,
    },
  },
});

function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <ThemeProvider>
        <ToastProvider>
          <BrowserRouter>
            <AuthProvider>
              <Routes>
                <Route
                  path="/setup/*"
                  element={
                    <SetupGuard>
                      <SetupWizard />
                    </SetupGuard>
                  }
                />
                <Route path="/login" element={<LoginPage />} />
                <Route
                  path="/library/:ficId/read"
                  element={
                    <AuthGuard>
                      <ReaderPage />
                    </AuthGuard>
                  }
                />
                <Route
                  element={
                    <AuthGuard>
                      <AppLayout />
                    </AuthGuard>
                  }
                >
                  <Route path="/dashboard" element={<DashboardPage />} />
                  <Route path="/sites" element={<SitesPage />} />
                  <Route path="/downloads" element={<DownloadsPage />} />
                  <Route path="/discover" element={<DiscoveryFeedPage />} />
                  <Route path="/discover/tags" element={<TrackedTagsPage />} />
                  <Route path="/search" element={<SearchPage />} />
                  <Route path="/library/collections" element={<CollectionsPage />} />
                  <Route path="/library/bulk" element={<BulkOperationsPage />} />
                  <Route path="/characters" element={<CharactersPage />} />
                  <Route path="/library" element={<LibraryPage />} />
                  <Route path="/library/:ficId" element={<FicDetailPage />} />
                  <Route
                    path="/collections/:collectionId"
                    element={<CollectionDetailPage />}
                  />
                  <Route
                    path="/notifications"
                    element={<NotificationsPage />}
                  />
                  <Route path="/settings" element={<SettingsLayout />}>
                    <Route index element={<Navigate to="storage" replace />} />
                    <Route path="storage" element={<StorageSettingsPage />} />
                    <Route path="theme" element={<ThemeSettingsPage />} />
                    <Route path="account" element={<AccountSettingsPage />} />
                    <Route path="backup" element={<BackupSettingsPage />} />
                    <Route path="smtp" element={<EmailSettingsPage />} />
                    <Route path="sources" element={<SourcesSettingsPage />} />
                    <Route path="sync" element={<SyncSettingsPage />} />
                    <Route
                      path="notifications"
                      element={<NotificationPrefsPage />}
                    />
                    <Route path="logs" element={<SystemLogsPage />} />
                    <Route
                      path="collections"
                      element={<CollectionsSettingsPage />}
                    />
                    <Route path="tags" element={<TagsSettingsPage />} />
                    <Route path="audio" element={<AudioSettingsPage />} />
                    <Route path="gpu" element={<GPUSettingsPage />} />
                    <Route path="voices" element={<VoiceProfilesPage />} />
                    <Route path="aliases" element={<SpeakerAliasesPage />} />
                    <Route path="pronunciation" element={<PronunciationPage />} />
                    <Route path="scanner" element={<ScannerSettingsPage />} />
                  </Route>
                  <Route
                    path="/"
                    element={<Navigate to="/dashboard" replace />}
                  />
                </Route>
              </Routes>
            </AuthProvider>
          </BrowserRouter>
        </ToastProvider>
      </ThemeProvider>
    </QueryClientProvider>
  );
}

export default App;

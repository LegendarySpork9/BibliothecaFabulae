# Bibliotheca Fabulae - Infrastructure Document

## Overview

Bibliotheca Fabulae is a self-hosted personal fanfiction archive and reader. It downloads and preserves fics from 100+ supported sites, stores them locally with full metadata, and provides a private web interface for reading, searching, and organising. Includes server-side text-to-speech with neural voices.

- **Author:** Hunter Industries / Toby Hunter
- **Version:** 1.0.0
- **Repository:** https://github.com/LegendarySpork9/BibliothecaFabulae

## Technology Stack

### Backend

| Component | Technology | Version |
|---|---|---|
| Framework | FastAPI | 0.115.6 |
| Language | Python | 3.12 |
| ASGI Server | Uvicorn | 0.34.0 |
| ORM | SQLAlchemy (async) | 2.0.36 |
| Database | SQLite (WAL mode, FTS5) | - |
| Migrations | Alembic | 1.14.0 |
| Async SQLite Driver | aiosqlite | 0.20.0 |
| Authentication | PyJWT | 2.10.1 |
| Password Hashing | bcrypt | 4.2.1 |
| TOTP | pyotp | 2.9.0 |
| QR Code Generation | qrcode (with PIL) | 8.0 |
| Encryption | cryptography (AES-256-GCM) | 44.0.0 |
| Validation | Pydantic | 2.10.3 |
| Configuration | pydantic-settings | 2.7.0 |
| Scheduling | APScheduler | 3.10.4 |
| Rate Limiting | SlowAPI | 0.1.9 |
| Download Engine | FanFicFare | 4.35.0+ |
| HTML Parsing | BeautifulSoup4 | 4.12.0+ |
| XML Parser | lxml | 5.0.0+ |
| PDF Generation | WeasyPrint | 62.0+ |
| Text-to-Speech | edge-tts | 6.1.0+ |
| Testing | pytest | 8.3.4 |
| Test Coverage | pytest-cov | 6.0.0 |
| Async Testing | pytest-asyncio | 0.24.0 |
| HTTP Test Client | httpx | 0.28.1 |

### Frontend

| Component | Technology | Version |
|---|---|---|
| Framework | React | 19.0.0 |
| Language | TypeScript | 5.7.2 |
| Build Tool | Vite | 6.0.3 |
| Routing | React Router | 7.1.0 |
| Server State | TanStack React Query | 5.62.0 |
| HTTP Client | Axios | 1.7.9 |
| CSS Framework | Tailwind CSS | 3.4.17 |
| Icons | Lucide React | 0.468.0 |
| Testing | Vitest | 5.1.1 |
| Test Utilities | Testing Library (React) | 16.3.3 |

### Deployment

| Component | Technology |
|---|---|
| Containerisation | Docker (multi-stage) |
| Orchestration | Docker Compose |
| Reverse Proxy (Linux) | Nginx |
| Reverse Proxy (Windows) | IIS with URL Rewrite |

## Project Structure

```
BibliothecaFabulae/
+-- backend/                        # FastAPI application
|   +-- api/                        # Route handlers
|   |   +-- auth.py                 # Authentication endpoints
|   |   +-- audio.py                # Audio generation and cache endpoints
|   |   +-- bulk.py                 # Bulk operations on fics
|   |   +-- collections.py          # Collection CRUD endpoints
|   |   +-- dependencies.py         # Dependency injection (get_current_user)
|   |   +-- fics.py                 # Fic CRUD, import, reading position, search
|   |   +-- health.py               # Health check endpoint
|   |   +-- middleware.py            # Setup guard middleware
|   |   +-- notifications.py        # Notification CRUD endpoints
|   |   +-- saved_filters.py        # Saved filter CRUD endpoints
|   |   +-- settings.py             # Settings, account, and storage endpoints
|   |   +-- setup.py                # Setup wizard endpoints
|   |   +-- sources.py              # Source site configuration endpoints
|   |   +-- system_logs.py          # System log viewing endpoints
|   |   +-- tags.py                 # Tag CRUD endpoints
|   +-- cli/                        # CLI utilities
|   |   +-- rotate_keys.py          # Encryption key rotation
|   +-- core/                       # Configuration and utilities
|   |   +-- auth.py                 # JWT, bcrypt, TOTP utilities
|   |   +-- config.py               # Pydantic settings with .env overrides
|   |   +-- database.py             # Async SQLAlchemy engine and session
|   |   +-- encryption.py           # AES-256-GCM encrypt/decrypt
|   |   +-- logging_config.py       # Rotating file log handler
|   |   +-- scheduler.py            # APScheduler job management
|   |   +-- security.py             # Rate limiting configuration
|   |   +-- utils.py                # Shared utilities (utcnow)
|   +-- downloader/                 # FanFicFare integration
|   |   +-- ao3_sync.py             # AO3 bookmark sync
|   |   +-- fanficfare_wrapper.py   # FanFicFare CLI wrapper
|   |   +-- ffnet_sync.py           # FFNet favourites sync
|   |   +-- fimfiction_sync.py      # Fimfiction sync
|   |   +-- generic_list_sync.py    # Generic list sync base
|   |   +-- html_generator.py       # Chapter HTML generation
|   |   +-- metadata_extractor.py   # EPUB metadata and chapter extraction
|   |   +-- parallel.py             # Parallel download management
|   |   +-- rating_map.py           # Rating normalisation
|   |   +-- series_metadata_scraper.py # Series metadata extraction
|   +-- models/                     # SQLAlchemy ORM models
|   |   +-- audio.py                # AudioJob, AudioCache, AudioStorageConfig
|   |   +-- author.py               # Author and FicAuthor
|   |   +-- base.py                 # Declarative base
|   |   +-- chapter_version.py      # ChapterVersion (version history)
|   |   +-- character.py            # Character and FicCharacter
|   |   +-- collection.py           # Collection, FicCollection, SourceCollection
|   |   +-- download_job.py         # DownloadJob
|   |   +-- fandom.py               # Fandom and FicFandom
|   |   +-- fic.py                  # Fic and Chapter
|   |   +-- notification.py         # Notification and NotificationPreference
|   |   +-- relationship.py         # Relationship and FicRelationship
|   |   +-- saved_filter.py         # SavedFilter
|   |   +-- session.py              # RefreshToken
|   |   +-- settings.py             # Settings (singleton)
|   |   +-- source.py               # Source and BookmarkSyncState
|   |   +-- system_log.py           # SystemLog
|   |   +-- tag.py                  # Tag and FicTag
|   |   +-- user.py                 # User
|   +-- scanner/                    # Archive Scanner integration (future)
|   +-- services/                   # Business logic
|   |   +-- audio_service.py        # Audio generation, caching, budget management
|   |   +-- auth_health_service.py  # Source authentication health checks
|   |   +-- auth_service.py         # Authentication and session management
|   |   +-- bulk_service.py         # Bulk fic operations
|   |   +-- collection_service.py   # Collection management
|   |   +-- download_job_service.py # Download job tracking
|   |   +-- email_service.py        # SMTP email sending
|   |   +-- fic_service.py          # Fic CRUD, reading position, search
|   |   +-- fts_service.py          # Full-text search indexing
|   |   +-- import_service.py       # Fic import orchestration
|   |   +-- notification_service.py # Notification creation and delivery
|   |   +-- pdf_service.py          # Print-ready PDF generation
|   |   +-- saved_filter_service.py # Saved filter CRUD
|   |   +-- settings_service.py     # Settings CRUD and account management
|   |   +-- setup_service.py        # Setup wizard logic
|   |   +-- site_directory.py       # Supported site catalogue
|   |   +-- source_service.py       # Source site configuration
|   |   +-- storage_service.py      # Disk and storage usage monitoring
|   |   +-- sync_service.py         # Bookmark sync orchestration
|   |   +-- system_log_service.py   # System log creation and querying
|   |   +-- tag_service.py          # Tag management
|   |   +-- update_service.py       # Fic update checking
|   +-- tts/                        # Text-to-speech engine
|   |   +-- edge_tts_engine.py      # edge-tts wrapper, paragraph extraction, silent MP3 generation
+-- frontend/                       # React SPA
|   +-- public/                     # Static assets (favicon, logo)
|   +-- src/
|   |   +-- api/                    # API client and typed endpoints
|   |   |   +-- audio.ts            # Audio generation and cache API
|   |   |   +-- bulk.ts             # Bulk operations API
|   |   |   +-- client.ts           # Axios instance with auth interceptors
|   |   |   +-- collections.ts      # Collections API
|   |   |   +-- fics.ts             # Fics, chapters, reading position API
|   |   |   +-- notifications.ts    # Notifications API
|   |   |   +-- savedFilters.ts     # Saved filters API
|   |   |   +-- settings.ts         # Settings API
|   |   |   +-- sources.ts          # Sources API
|   |   |   +-- storage.ts          # Storage API
|   |   |   +-- sync.ts             # Sync API
|   |   |   +-- systemLogs.ts       # System logs API
|   |   |   +-- tags.ts             # Tags API
|   |   +-- components/             # Reusable UI components
|   |   |   +-- collections/        # Collection modals
|   |   |   +-- fics/               # Fic cards, filters, import, tags, print export
|   |   |   +-- guards/             # Auth and setup route guards
|   |   |   +-- layout/             # App shell (sidebar, topbar)
|   |   |   +-- reader/             # TTS controls, mode modal, voice selector, progress bar
|   |   |   +-- sources/            # Source cards and modals
|   |   |   +-- ui/                 # Shared UI primitives
|   |   +-- contexts/               # React contexts (Auth, Theme, Toast)
|   |   +-- hooks/                  # Custom hooks
|   |   |   +-- useAuth.ts          # Authentication state
|   |   |   +-- useReaderSettings.ts # Reader preferences (font, theme, TTS mode/voice)
|   |   |   +-- useReadingPosition.ts # Auto-save reading position on scroll
|   |   |   +-- useServerTTS.ts     # Server-side TTS (edge-tts) playback hook
|   |   |   +-- useTheme.ts         # Dark/light theme
|   |   |   +-- useToast.ts         # Toast notifications
|   |   |   +-- useTTS.ts           # Browser-native TTS (Web Speech API) hook
|   |   +-- pages/                  # Page components
|   |   |   +-- settings/           # Settings sub-pages
|   |   |   +-- setup/              # Setup wizard and steps
|   |   +-- test/                   # Test setup
|   |   +-- types/                  # TypeScript type definitions
+-- alembic/                        # Database migration scripts
+-- Deployments/                    # Deployment configuration
+-- tests/                          # Backend test suite (51 files, 587 tests)
+-- iis/                            # IIS configuration files
+-- nginx/                          # Nginx configuration
+-- .github/workflows/              # CI/CD pipeline definitions
```

## Application Architecture

### Backend (FastAPI)

The backend is an async FastAPI application served by Uvicorn. It uses SQLAlchemy with aiosqlite for non-blocking database access, and serves the built React frontend as static files with a catch-all SPA fallback route. Background tasks (audio generation, fic downloads) use FastAPI's `BackgroundTasks` for async processing.

### Frontend (React SPA)

The frontend is a single-page application built with Vite. It uses React Router for client-side routing, TanStack React Query for server state management with polling for long-running operations, and Tailwind CSS for styling with a class-based dark/light theme toggle.

### Database

SQLite in WAL (Write-Ahead Logging) mode with FTS5 for full-text search, configured via SQLAlchemy async engine. WAL mode and foreign keys are enabled on every connection via event listeners. Database schema is managed by Alembic migrations, with `create_all` as a fallback on startup.

### Data Models

| Model | Table | Purpose |
|---|---|---|
| User | `users` | Single admin account (username, bcrypt password hash, encrypted TOTP secret) |
| Settings | `settings` | Singleton configuration row (storage path, theme, SMTP, backup, Cloudflare trust) |
| Notification | `notifications` | Individual notification records with type, severity, and read status |
| NotificationPreference | `notification_preferences` | Per-type delivery preferences (UI and email toggles) |
| RefreshToken | `refresh_tokens` | Active session tracking with token rotation |
| Fic | `fics` | Archived fic metadata, reading position, favourite status, source availability |
| Chapter | `chapters` | Chapter content paths, word counts, notes |
| ChapterVersion | `chapter_versions` | Compressed snapshots of previous chapter content |
| Author | `authors` | Author names and profile URLs |
| Fandom | `fandoms` | Fandom names per source site |
| Tag | `tags` | Source tags and user-defined tags |
| Relationship | `relationships` | Ship/pairing tags |
| Character | `characters` | Character names with gender metadata |
| Collection | `collections` | User-defined fic groupings |
| SavedFilter | `saved_filters` | Saved search/filter configurations |
| Source | `sources` | Enabled site configurations with auth and sync settings |
| BookmarkSyncState | `bookmark_sync_state` | Per-source sync progress tracking |
| DownloadJob | `download_jobs` | Fic download/import job tracking |
| SystemLog | `system_logs` | Application event logging |
| AudioJob | `audio_jobs` | TTS audio generation job tracking (status, progress) |
| AudioCache | `audio_cache` | Cached chapter audio metadata (paths, sizes, retention) |
| AudioStorageConfig | `audio_storage_config` | Audio cache budget and TTL configuration |

Junction tables: `fic_authors`, `fic_fandoms`, `fic_tags`, `fic_relationships`, `fic_characters`, `fic_collections`.

### Services

| Service | Responsibility |
|---|---|
| `auth_service` | Username/password authentication, TOTP verification, JWT token issuance, refresh token rotation, session management |
| `auth_health_service` | Source site authentication health checks |
| `setup_service` | Setup wizard: account creation, TOTP enrolment, storage configuration, SMTP setup, completion |
| `settings_service` | Settings CRUD, password changes, TOTP regeneration, theme/backup/SMTP updates |
| `storage_service` | Disk usage monitoring, per-subdirectory size breakdown, database size, low storage warnings |
| `email_service` | SMTP email sending with TLS, connection testing with live and stored credentials |
| `notification_service` | Notification creation with preference checks, async email dispatch, CRUD operations |
| `import_service` | Fic import orchestration (URL identification, FanFicFare download, metadata extraction) |
| `fic_service` | Fic CRUD, chapter content serving, reading position, search, favourites |
| `fts_service` | Full-text search indexing via SQLite FTS5 |
| `source_service` | Source site configuration, supported site catalogue, auth management |
| `sync_service` | Bookmark sync orchestration (AO3, FFNet, Fimfiction) |
| `update_service` | Fic update checking and chapter version tracking |
| `download_job_service` | Download job lifecycle management and cleanup |
| `collection_service` | Collection CRUD, fic membership, source collection import |
| `tag_service` | Tag creation, assignment, and filtering |
| `saved_filter_service` | Saved filter CRUD |
| `bulk_service` | Bulk operations (favourite, tag, collection, delete) |
| `system_log_service` | System log creation, querying, and purging |
| `pdf_service` | Print-ready PDF generation via WeasyPrint (book, manuscript, document formats) |
| `audio_service` | TTS audio generation orchestration, cache management, storage budget enforcement, preview cleanup |

### Scheduled Jobs

| Job ID | Schedule | Purpose |
|---|---|---|
| `bookmark_sync_{source_id}` | Per-source (default daily) | Sync bookmarks from source sites |
| `update_check_{source_id}` | Per-source (default daily) | Check archived fics for updates |
| `download_cleanup` | Daily 07:00 UTC | Purge old completed download jobs |
| `log_purge` | Daily 04:00 UTC | Purge old system log entries |
| `audio_cache_cleanup` | Daily 05:00 UTC | Purge expired audio cache, enforce storage budget, clean old previews |
| `audio_preview_cleanup` | Hourly | Delete voice preview files older than 1 hour |

### API Endpoints

| Prefix | Purpose | Auth Required |
|---|---|---|
| `/api/health` | Health check and setup status | No |
| `/api/auth/*` | Login, TOTP verification, token refresh, logout, sessions | Varies |
| `/api/setup/*` | Setup wizard (account, TOTP, storage, SMTP, complete) | No (guarded by setup state) |
| `/api/settings/*` | Application settings and SMTP configuration | Yes |
| `/api/account/*` | Account management (password, TOTP) | Yes |
| `/api/storage/*` | Storage usage and warnings | Yes |
| `/api/notifications/*` | Notification CRUD and preferences | Yes |
| `/api/sources/*` | Source site configuration, auth, sync triggers | Yes |
| `/api/fics/*` | Fic CRUD, import, chapters, reading position, search, favourites, EPUB/PDF export | Yes |
| `/api/tags/*` | Tag CRUD and fic assignment | Yes |
| `/api/collections/*` | Collection CRUD and fic membership | Yes |
| `/api/saved-filters/*` | Saved filter CRUD | Yes |
| `/api/bulk/*` | Bulk operations on fics | Yes |
| `/api/system-logs/*` | System log viewing and stats | Yes |
| `/api/audio/*` | Voice listing, audio generation, job polling, file serving, cache management, storage config | Yes |

## Text-to-Speech

### Browser TTS (Phase 1)

Uses the Web Speech API for instant paragraph-by-paragraph playback with no server dependency. Voice selection from the browser's available voices, playback rate control (0.5x-2x), and keyboard shortcuts (Space for play/pause, Shift+Arrow for skip).

### Server TTS (Phase 2)

Uses edge-tts for high-quality neural voice synthesis with 300+ Microsoft Edge voices.

| Component | Detail |
|---|---|
| Generation | Per-paragraph MP3 files, generated on demand |
| Storage | `{storage_path}/audio/{fic_id}/{chapter_id}/p{NNNN}.mp3` |
| Playback | HTML5 Audio with authenticated blob pre-fetch and 5-paragraph lookahead buffer |
| Progress | Polling-based (2-second interval) with paragraph counter |
| Cache | Storage budget with configurable max size and TTL, favourite fic retention |
| Scene Breaks | Separator paragraphs (`***`, `---`, etc.) produce a 2.5-second silent pause |
| Next Chapter | Auto-generates next chapter at 50% playback through current chapter |
| Position | Resumes from saved reading position |
| Voices | Searchable voice selector with locale grouping, gender badges, and audio preview |

### Mode Selection

When the user clicks the TTS button, a modal offers "Browser TTS" (instant) or "Basic" (edge-tts). The choice can be remembered and changed later via the mode icon in the playback controls.

## Authentication and Security

### Single-User Authentication

- Username and password login with bcrypt hashing (12 rounds minimum)
- Two-step flow: credentials → temporary JWT → TOTP verification → access + refresh tokens

### JWT Tokens

| Token | Scope | Lifetime | Storage |
|---|---|---|---|
| Access Token | `access` | 15 minutes | In-memory (frontend) |
| Temp Token | `totp_verification` | 5 minutes | Passed between login steps |
| Refresh Token | - | 24 hours (default) or 7 days (remember device) | HTTP-only cookie |

### TOTP Two-Factor Authentication

- 32-character Base32-encoded secrets
- QR code generated for authenticator app enrolment
- Verification window: ±1 time step
- Secrets encrypted at rest using AES-256-GCM

### Refresh Token Rotation

Every refresh invalidates the old token and issues a new one. If a stolen token is replayed after the legitimate user already refreshed, it fails. Device name (parsed from User-Agent) is tracked and validated on refresh.

### Cloudflare Zero Trust Mode

Optional setting that skips username/password login when the site is behind Cloudflare Zero Trust. Only TOTP verification is required. The `/api/auth/totp-only` endpoint validates the `CF-Connecting-IP` header before proceeding.

### Encryption at Rest

- AES-256-GCM via the `cryptography` library
- TOTP secrets and SMTP passwords encrypted before database storage
- Key derived from `ENCRYPTION_KEY` via PBKDF2 (480,000 iterations) or used directly if 64-char hex
- Supports key rotation via `ENCRYPTION_KEY_PREVIOUS`

### Rate Limiting

- SlowAPI with in-memory backend
- Login endpoints: 5 requests/minute per IP
- Setup endpoints: 3-5 requests/minute per IP
- Account-level lockout after repeated failures

### Web Security

- CORS locked to configured origins with explicit method and header allow lists
- CSRF origin checking on all mutating `/api` requests
- Security headers on all responses: `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, `Permissions-Policy`
- HSTS in production (`max-age=63072000; includeSubDomains`)
- HTTP-only, secure, SameSite cookies for refresh tokens (relaxed in development)
- Path traversal protection on SPA static file serving

### Setup Guard Middleware

When `setup_complete` is false, all API endpoints except `/api/health` and `/api/setup/*` return 403. This prevents any authenticated endpoints from being called before initial setup.

## Pages

| Page | Route | Purpose |
|---|---|---|
| Dashboard | `/dashboard` | Welcome card, storage overview, recent notifications |
| Login | `/login` | Username/password + TOTP, or TOTP-only (Cloudflare trust) |
| Setup Wizard | `/setup` | 5-step first-run: Account, 2FA, Storage, Email, Summary |
| Library | `/library` | Paginated fic grid with sort, filter, and search |
| Fic Detail | `/library/:ficId` | Full fic metadata, chapters, actions (download, export, delete) |
| Reader | `/library/:ficId/read` | Chapter-by-chapter reader with settings, TTS, position tracking |
| Favourites | `/library?favourites=true` | Filtered library view showing favourited fics |
| Collections | `/library/collections` | Collection listing and management |
| Collection Detail | `/collections/:collectionId` | Fics within a collection |
| Bulk Operations | `/library/bulk` | Filter → select → action on multiple fics |
| Search | `/search` | Full-text content search with FTS5 |
| Downloads | `/downloads` | Download job queue and history |
| Supported Sites | `/sites` | Available source sites and their capabilities |
| Notifications | `/notifications` | Full notification list with filters and pagination |
| Settings — Sources | `/settings/sources` | Source site configuration and authentication |
| Settings — Sync | `/settings/sync` | Sync schedules and status per source |
| Settings — Storage | `/settings/storage` | Storage path and usage breakdown |
| Settings — Audio | `/settings/audio` | Audio cache budget, TTL, and cached fic management |
| Settings — Theme | `/settings/theme` | Dark/light theme toggle |
| Settings — Account | `/settings/account` | Password change, TOTP regeneration, Cloudflare trust, active sessions |
| Settings — Backup | `/settings/backup` | Backup path and schedule configuration |
| Settings — SMTP | `/settings/smtp` | SMTP email configuration with connection test |
| Settings — Notifications | `/settings/notifications` | Per-type notification delivery preferences |
| Settings — Collections | `/settings/collections` | Collection management |
| Settings — Tags | `/settings/tags` | Tag management |
| Settings — System Logs | `/settings/logs` | Application event log viewer |

## Data Persistence

### SQLite Database

| Table | Purpose |
|---|---|
| `users` | Single admin user account |
| `settings` | Application configuration (singleton row) |
| `notifications` | Notification records |
| `notification_preferences` | Per-type delivery toggles |
| `refresh_tokens` | Active session tracking |
| `fics` | Archived fic metadata and reading state |
| `chapters` | Chapter metadata and HTML file paths |
| `chapter_versions` | Compressed previous chapter content |
| `authors` | Author records |
| `fandoms` | Fandom records |
| `tags` | Source and user-defined tags |
| `relationships` | Ship/pairing tags |
| `characters` | Character records with gender |
| `collections` | User-defined fic groupings |
| `saved_filters` | Saved search configurations |
| `sources` | Enabled site configurations |
| `bookmark_sync_state` | Per-source sync progress |
| `download_jobs` | Fic download/import job tracking |
| `system_logs` | Application event records |
| `audio_jobs` | TTS generation job tracking |
| `audio_cache` | Cached chapter audio metadata |
| `audio_storage_config` | Audio cache budget configuration |
| `alembic_version` | Migration version tracking |

### File System

| Data | Location |
|---|---|
| SQLite Database | `./data/bibliothecafabulae.db` |
| Application Logs | `./logs/app.log` (rotating, 10 MB, 5 backups) |
| Fic HTML | `{storage_path}/fics_html/{site}/{source_id}/chapter_{NNN}.html` |
| Fic EPUB | `{storage_path}/fics_epub/{site}/{source_id}/{title}.epub` |
| Audio Cache | `{storage_path}/audio/{fic_id}/{chapter_id}/p{NNNN}.mp3` |
| Voice Previews | `{storage_path}/audio/_previews/{voice_name}.mp3` (auto-cleaned hourly) |
| Silent Pauses | `{storage_path}/audio/_pauses/pause.mp3` |
| Collection Covers | `{storage_path}/collection_covers/` |

### Datetime Handling

All datetimes are stored as naive UTC in SQLite. The `utcnow()` utility in `backend/core/utils.py` returns `datetime.now(UTC).replace(tzinfo=None)` for consistency.

## Notification System

### Notification Types

| Type | Description |
|---|---|
| `fic_updated` | A fic in the archive has new chapters |
| `sync_complete` | Bookmark sync finished successfully |
| `sync_failed` | Bookmark sync encountered errors |
| `auth_required` | A source site needs re-authentication |
| `storage_low` | Storage usage approaching the limit |
| `fic_unavailable` | A fic has been deleted or made private |
| `scanner_new_works` | Archive Scanner discovered new fics |
| `audio_ready` | TTS audio generation complete (triggered when generation takes >10 seconds) |

### Delivery Channels

Each notification type has configurable UI and email toggles. Email delivery requires SMTP to be configured. Email toggles are disabled in the UI when SMTP is not set up.

## Configuration

### Environment Variables (.env)

```
SECRET_KEY=<64-char hex string>
ENCRYPTION_KEY=<64-char hex string>
ENCRYPTION_KEY_PREVIOUS=<optional, for key rotation>
DATABASE_URL=sqlite+aiosqlite:///./data/bibliothecafabulae.db
CORS_ORIGINS=["http://localhost:8000"]
ENVIRONMENT=production|development
LOG_DIR=./logs
LOG_MAX_BYTES=10485760
LOG_BACKUP_COUNT=5
ACCESS_TOKEN_EXPIRE_MINUTES=15
REFRESH_TOKEN_EXPIRE_DAYS=7
FLARESOLVERR_URL=<optional, for Cloudflare-protected sites>
EDGE_TTS_DEFAULT_VOICE=en-US-AriaNeural
AUDIO_GENERATION_TIMEOUT=300
```

### Runtime Settings (Database)

Managed via the Settings page after setup:

| Setting | Default | Purpose |
|---|---|---|
| `storage_path` | (set during setup) | Fic file storage directory |
| `theme` | `dark` | UI theme (dark/light) |
| `smtp_host/port/username/password` | (optional) | Email notification delivery |
| `backup_location` | (optional) | Backup destination path |
| `backup_schedule` | (optional) | Backup frequency |
| `cloudflare_trust_enabled` | `false` | Skip username/password on login |
| `remember_device_days` | `30` | Days a remembered device stays logged in |

### Audio Storage Settings (Database)

| Setting | Default | Purpose |
|---|---|---|
| `max_budget_mb` | `5000` | Maximum audio cache size in MB |
| `cache_ttl_days` | `7` | Days before non-favourite audio is purged |
| `favourite_retention_permanent` | `true` | Keep audio for favourite fics indefinitely |

## Logging

- **Framework:** Python `logging` with `RotatingFileHandler`
- **Output:** Rolling file
- **File:** `{LOG_DIR}/app.log`
- **Max File Size:** 10 MB (configurable)
- **Backup Count:** 5 rolling files (configurable)
- **Format:** `{ISO8601 Timestamp} | {LEVEL} | {Logger Name} | {Message}`
- **Console Output:** Enabled in development mode only

## CI/CD

### GitHub Actions Workflows

| Workflow | Trigger | Steps |
|---|---|---|
| **CI on Commit** (`Commit.yml`) | Push to any branch | Checkout, Setup Python 3.12, Install backend deps, Setup Node.js 22, Install frontend deps, Build frontend |
| **CI on Pull Request** (`Pull Request.yml`) | PR to any branch | All Commit steps + Run frontend tests (`npm test`), Run backend tests with coverage (`pytest --cov=backend`), Post coverage status, Upload coverage artifact |
| **Check for Linked Issue** (`PR Linked Issue.yml`) | PR opened/edited/reopened/synchronised | Verifies PR has linked GitHub issues |

### Test Suite

| Suite | Runner | Tests | Coverage Target |
|---|---|---|---|
| Backend | pytest | 587 tests | `backend/` package |
| Frontend | Vitest | Component and API client tests | - |

## Deployment

### Docker (Linux)

Multi-stage Dockerfile:
1. **Stage 1** (`node:22-alpine`): Builds React frontend
2. **Stage 2** (`python:3.12-slim`): Installs Python dependencies, copies backend + built frontend, runs as non-root user

**Production (`docker-compose.yml`):**
- `app` service: FastAPI + built frontend, volumes for data/logs/storage
- `nginx` service: Reverse proxy with SSL termination, security headers, rate limiting
- SSL certificates mounted from `nginx/ssl/`

**Development (`docker-compose.dev.yml`):**
- `app` service on port 7000, hardcoded dev secrets, bind-mounted data/logs/storage volumes
- `flaresolverr` service for Cloudflare-protected site access

### IIS (Windows)

- URL Rewrite reverse proxy: `/api/*` → `http://localhost:8000`
- SPA fallback rule for client-side routing
- Security headers and request filtering for sensitive paths
- Backend runs as a Windows service via NSSM + Uvicorn

### Deployment Scripts

| Script | Platform | Purpose |
|---|---|---|
| `deploy.sh` | Linux | Generates .env secrets, self-signed SSL cert, runs `docker compose up` |
| `deploy.bat` | Windows | Creates venv, installs deps, builds frontend, runs Alembic, prints service instructions |

## Hosting Requirements

### Runtime Prerequisites

- Python 3.12+
- Node.js 22+ (build only)
- Docker and Docker Compose (Linux deployment)
- IIS with URL Rewrite and ARR (Windows deployment)

### Network Requirements

- HTTPS (port 443) for client access (or port 80 for HTTP redirect)
- Outbound HTTPS for FanFicFare downloads, edge-tts voice synthesis, and source site access
- Outbound SMTP for email notifications

### File System Requirements

- Read/write access to the database directory (`./data/`)
- Read/write access to the log directory (`./logs/`)
- Read/write access to the configured storage path (HTML, EPUB, audio cache)
- Read access to the frontend build directory

### Development Ports

| Service | URL |
|---|---|
| Docker Dev (app) | `http://localhost:7000` |
| FastAPI (direct) | `http://localhost:8000` |
| Vite Dev Server | `http://localhost:5173` |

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
| Language | Python | 3.11 |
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
| Voice Cloning | Coqui TTS (XTTS v2) | 0.22.0 |
| Dialogue Attribution | BookNLP | - |
| Vocal Isolation | Demucs | 4.0.0+ |
| ML Framework | PyTorch (CPU) | 2.1.0+ |
| Audio Processing | pydub | 0.25.1+ |
| Audio I/O | soundfile | 0.12.0+ |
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
|   |   +-- demucs.py               # Demucs vocal isolation endpoints
|   |   +-- dialogue.py             # Dialogue attribution and character voice assignment endpoints
|   |   +-- game_voices.py          # Game voice file extraction endpoints
|   |   +-- gpu.py                  # GPU machine configuration endpoints
|   |   +-- collections.py          # Collection CRUD endpoints
|   |   +-- dependencies.py         # Dependency injection (get_current_user)
|   |   +-- fics.py                 # Fic CRUD, import, reading position, search
|   |   +-- health.py               # Health check endpoint
|   |   +-- middleware.py            # Setup guard middleware
|   |   +-- notifications.py        # Notification CRUD endpoints
|   |   +-- pronunciation.py        # Pronunciation override CRUD endpoints
|   |   +-- saved_filters.py        # Saved filter CRUD endpoints
|   |   +-- settings.py             # Settings, account, and storage endpoints
|   |   +-- setup.py                # Setup wizard endpoints
|   |   +-- sources.py              # Source site configuration endpoints
|   |   +-- system_logs.py          # System log viewing endpoints
|   |   +-- tags.py                 # Tag CRUD endpoints
|   |   +-- voice_profiles.py       # Voice profile CRUD and clip management endpoints
|   |   +-- scanner.py              # Scanner integration endpoints (config, tags, discoveries, poll)
|   +-- cli/                        # CLI utilities
|   |   +-- rotate_keys.py          # Encryption key rotation
|   +-- core/                       # Configuration and utilities
|   |   +-- auth.py                 # JWT, bcrypt, TOTP utilities
|   |   +-- config.py               # Pydantic settings with .env overrides
|   |   +-- database.py             # Async SQLAlchemy engine and session
|   |   +-- encryption.py           # AES-256-GCM encrypt/decrypt
|   |   +-- cloudflare.py            # Cloudflare IP range validation
|   |   +-- logging_config.py       # Unified hybrid logging (console + file + SystemLogHandler)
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
|   |   +-- gpu_config.py           # GPUMachineConfig and GPUJobQueue
|   |   +-- notification.py         # Notification and NotificationPreference
|   |   +-- relationship.py         # Relationship and FicRelationship
|   |   +-- saved_filter.py         # SavedFilter
|   |   +-- session.py              # RefreshToken
|   |   +-- settings.py             # Settings (singleton)
|   |   +-- source.py               # Source and BookmarkSyncState
|   |   +-- system_log.py           # SystemLog
|   |   +-- tag.py                  # Tag and FicTag
|   |   +-- user.py                 # User
|   |   +-- voice_profile.py        # VoiceProfile, VoiceProfileClip, CharacterVoiceAssignment, SpeakerNameAlias, PronunciationOverride
|   |   +-- scanner.py              # ScannerDiscovery and ScannerSyncState
|   +-- scanner/                    # Archive Scanner integration
|   +-- services/                   # Business logic
|   |   +-- audio_service.py        # Audio generation, caching, budget management
|   |   +-- auth_health_service.py  # Source authentication health checks
|   |   +-- auth_service.py         # Authentication and session management
|   |   +-- bulk_service.py         # Bulk fic operations
|   |   +-- collection_service.py   # Collection management
|   |   +-- demucs_service.py       # Demucs vocal isolation and clip search
|   |   +-- dialogue_service.py     # Dialogue processing, character attribution, voice config
|   |   +-- download_job_service.py # Download job tracking
|   |   +-- email_service.py        # Email sending (Graph API or SMTP fallback)
|   |   +-- fic_service.py          # Fic CRUD, reading position, search
|   |   +-- fts_service.py          # Full-text search indexing
|   |   +-- gpu_service.py          # GPU worker configuration, health checks, synthesis routing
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
|   |   +-- backup_service.py       # Backup creation, listing, deletion, auto-pruning
|   |   +-- system_log_service.py   # System log querying and purging
|   |   +-- tag_service.py          # Tag management
|   |   +-- update_service.py       # Fic update checking
|   |   +-- voice_profile_service.py # Voice profile CRUD, clip management, character voice assignments
|   +-- tts/                        # Text-to-speech engine
|   |   +-- dialogue_detector.py    # Dialogue detection heuristics
|   |   +-- edge_tts_engine.py      # edge-tts wrapper, paragraph extraction, silent MP3 generation
|   |   +-- xtts_engine.py          # XTTS v2 engine, pronunciation overrides, text chunking
+-- frontend/                       # React SPA
|   +-- public/                     # Static assets (favicon, logo)
|   +-- src/
|   |   +-- api/                    # API client and typed endpoints
|   |   |   +-- audio.ts            # Audio generation and cache API
|   |   |   +-- bulk.ts             # Bulk operations API
|   |   |   +-- client.ts           # Axios instance with auth interceptors
|   |   |   +-- demucs.ts           # Demucs vocal isolation API
|   |   |   +-- dialogue.ts         # Dialogue attribution and character voices API
|   |   |   +-- gameVoices.ts       # Game voice file extraction API
|   |   |   +-- gpu.ts              # GPU configuration API
|   |   |   +-- collections.ts      # Collections API
|   |   |   +-- fics.ts             # Fics, chapters, reading position API
|   |   |   +-- notifications.ts    # Notifications API
|   |   |   +-- pronunciation.ts    # Pronunciation overrides API
|   |   |   +-- savedFilters.ts     # Saved filters API
|   |   |   +-- settings.ts         # Settings API
|   |   |   +-- sources.ts          # Sources API
|   |   |   +-- storage.ts          # Storage API
|   |   |   +-- sync.ts             # Sync API
|   |   |   +-- systemLogs.ts       # System logs API
|   |   |   +-- tags.ts             # Tags API
|   |   |   +-- voiceProfiles.ts    # Voice profiles API
|   |   |   +-- scanner.ts          # Scanner integration API
|   |   +-- components/             # Reusable UI components
|   |   |   +-- collections/        # Collection modals
|   |   |   +-- fics/               # Fic cards, filters, import, tags, print export
|   |   |   +-- guards/             # Auth and setup route guards
|   |   |   +-- layout/             # App shell (sidebar, topbar)
|   |   |   +-- reader/             # TTS controls, mode modal, voice selector, progress bar, dialogue attribution panel
|   |   |   +-- sources/            # Source cards and modals
|   |   |   +-- scanner/            # Scanner integration components (DiscoveryCard, AddTrackedTagModal, SiteTierBadge)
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
|   |   |   +-- CharactersPage.tsx  # Global character voice assignment
|   |   |   +-- settings/           # Settings sub-pages (GPU, Voices, Pronunciation, Speaker Aliases, Audio, etc.)
|   |   |   +-- setup/              # Setup wizard and steps
|   |   +-- test/                   # Test setup
|   |   +-- types/                  # TypeScript type definitions
+-- gpu_worker/                     # Standalone XTTS GPU worker service (optional, for remote GPU inference)
|   +-- main.py                    # FastAPI app (health, synthesize endpoints)
|   +-- tts_engine.py              # XTTS v2 wrapper (GPU inference, text chunking, silence trimming)
|   +-- requirements.txt           # Python dependencies
|   +-- Dockerfile                 # Python 3.11 + CUDA base image
|   +-- docker-compose.yml         # GPU worker deployment with NVIDIA runtime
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
| Settings | `settings` | Singleton configuration row (storage path, theme, SMTP, Graph API email, backup location/schedule/retain count, Cloudflare trust, scanner config) |
| Notification | `notifications` | Individual notification records with type, severity, and read status |
| NotificationPreference | `notification_preferences` | Per-type delivery preferences (UI and email toggles) |
| RefreshToken | `refresh_tokens` | Active session tracking with token rotation |
| Fic | `fics` | Archived fic metadata, reading position, favourite status, source availability, completion status (unknown/in_progress/hiatus/complete) |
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
| VoiceProfile | `voice_profiles` | Voice cloning reference profiles with inference parameters |
| VoiceProfileClip | `voice_profile_clips` | Individual reference clips per voice profile (up to 10) |
| CharacterVoiceAssignment | `character_voice_assignments` | Character to voice profile mapping (global) |
| SpeakerNameAlias | `speaker_name_aliases` | Maps speaker names to characters for dialogue attribution |
| PronunciationOverride | `pronunciation_overrides` | XTTS pronunciation word replacements |
| GPUMachineConfig | `gpu_machine_config` | GPU worker mode/URL/API key (singleton) |
| GPUJobQueue | `gpu_job_queue` | GPU synthesis job tracking |
| ScannerDiscovery | `scanner_discoveries` | Enriched works discovered by the Archive Scanner |
| ScannerSyncState | `scanner_sync_state` | Last-processed position per Scanner tag |

Junction tables: `fic_authors`, `fic_fandoms`, `fic_tags`, `fic_relationships`, `fic_characters`, `fic_collections`.

### Services

| Service | Responsibility |
|---|---|
| `auth_service` | Username/password authentication, TOTP verification, JWT token issuance, refresh token rotation, session management |
| `auth_health_service` | Source site authentication health checks |
| `setup_service` | Setup wizard: account creation, TOTP enrolment, storage configuration, SMTP setup, completion |
| `settings_service` | Settings CRUD, password changes, TOTP regeneration, theme/backup/SMTP/Graph API updates |
| `storage_service` | Disk usage monitoring, per-subdirectory size breakdown, database size, low storage warnings |
| `email_service` | Email sending via Microsoft Graph API (preferred) or SMTP fallback, connection testing |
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
| `system_log_service` | System log querying and purging (creation now handled by SystemLogHandler) |
| `backup_service` | Backup creation (SQLite + storage tar.gz), listing, deletion, auto-pruning |
| `pdf_service` | Print-ready PDF generation via WeasyPrint (book, manuscript, document formats) |
| `audio_service` | TTS audio generation orchestration, cache management, storage budget enforcement, preview cleanup |
| `dialogue_service` | Dialogue processing via BookNLP/heuristics, character attribution, voice config hash computation |
| `voice_profile_service` | Voice profile CRUD, multi-clip management, character voice assignments, inference parameter handling |
| `gpu_service` | GPU worker configuration, health checks, job queuing, synthesis routing (local CPU / remote GPU) |
| `demucs_service` | Demucs vocal isolation, audio clip search, clip segment extraction |
| `scanner_config_service` | Scanner config.json reading/writing, tracked tag CRUD, DB path resolution |
| `scanner_discovery_service` | Scanner polling, work enrichment (AO3, FFNet, Fimfiction, XenForo, Wattpad, Quotev), archive/dismiss |

### Scheduled Jobs

| Job ID | Schedule | Purpose |
|---|---|---|
| `bookmark_sync_{source_id}` | Per-source (default daily) | Sync bookmarks from source sites |
| `update_check_{source_id}` | Per-source (default daily) | Check archived fics for updates |
| `download_cleanup` | Daily 07:00 UTC | Purge old completed download jobs |
| `log_purge` | Daily 04:00 UTC | Purge old system log entries |
| `audio_cache_cleanup` | Daily 05:00 UTC | Purge expired audio cache, enforce storage budget, clean old previews |
| `audio_preview_cleanup` | Hourly | Delete voice preview files older than 1 hour |
| `gpu_queue_processor` | Every 5 minutes | Process queued GPU synthesis jobs when worker is online |
| `storage_check` | Daily 06:00 UTC | Check disk usage and fire low-storage warning notifications |
| `scanner_poll` | Every 15 minutes | Poll Scanner DB for new works, enrich metadata (enabled when scanner config path is set) |
| `scheduled_backup` | Configurable cron | Create database + storage backup (enabled when backup_schedule is set) |

### API Endpoints

| Prefix | Purpose | Auth Required |
|---|---|---|
| `/api/health` | Health check and setup status | No |
| `/api/auth/*` | Login, TOTP verification, token refresh, logout, sessions | Varies |
| `/api/setup/*` | Setup wizard (account, TOTP, storage, SMTP, complete) | No (guarded by setup state) |
| `/api/settings/*` | Application settings, SMTP configuration, backup management | Yes |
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
| `/api/dialogue/*` | Dialogue attribution, character voice assignment, speaker aliases | Yes |
| `/api/gpu/*` | GPU mode configuration, health checks, job queue | Yes |
| `/api/voice-profiles/*` | Voice profile CRUD, clip management, audio preview | Yes |
| `/api/demucs/*` | Clip search, vocal isolation, result approval | Yes |
| `/api/game-voices/*` | Game voice file scanning, preview, approval | Yes |
| `/api/pronunciation/*` | Pronunciation override CRUD | Yes |
| `/api/scanner/*` | Scanner integration: config, tracked tags, discoveries, poll | Yes |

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

### Gendered Voices (Phase 3)

Uses BookNLP and heuristic fallback for dialogue attribution, then assigns different edge-tts voices by speaker gender.

| Component | Detail |
|---|---|
| Attribution | BookNLP entity/quote pipeline with heuristic fallback for short chapters |
| Voices | Configurable narrator, male dialogue, and female dialogue voices |
| Speaker Aliases | Maps ambiguous speaker names to characters for attribution |
| Storage | `{storage_path}/audio/{fic_id}/{chapter_id}_gendered/p{NNNN}.mp3` |
| Cache | Invalidated when voice configuration or assignments change |

### Character Voices (Phase 4)

Uses Coqui XTTS v2 for zero-shot voice cloning with character-specific voices.

| Component | Detail |
|---|---|
| Engine | Coqui XTTS v2 with zero-shot voice cloning (experimental — quality varies) |
| Execution Modes | Local CPU (slow, ~30-60s/paragraph) or Remote GPU Worker (fast, ~5-10s/paragraph) |
| Voice Profiles | Up to 10 reference clips per profile, 1-30s each (WAV/FLAC/OGG/MP3) |
| Clip Acquisition | Manual upload, Demucs vocal isolation from audio files, game voice file extraction |
| Clip Preprocessing | Silence trimming at -35dB threshold, normalisation to -20 dBFS, stereo-to-mono conversion on upload |
| Inference Parameters | Per-profile temperature, repetition_penalty, top_k, top_p, speed, gpt_cond_len, cleanup_voice, seed |
| Conditioning Latents | Computed once per synthesis call via `get_conditioning_latents()`, reused across all chunks for voice consistency |
| Pronunciation | Word-level overrides for XTTS (regex word-boundary substitution) |
| Semicolon Trick | Sentence-ending periods replaced with semicolons before synthesis to prevent XTTS end-of-sequence hallucination |
| Text Chunking | 150-char max per chunk, sentence-boundary splitting, silence trimming, 300ms sentence-boundary gap, 100ms mid-sentence gap |
| Hybrid Output | XTTS for characters with profiles, edge-tts fallback for characters without |
| GPU Job Queue | Scheduler-based queue processing when remote GPU worker is offline |
| Storage | `{storage_path}/audio/{fic_id}/{chapter_id}_character/p{NNNN}.mp3` |

### Mode Selection

When the user clicks the TTS button, a modal offers four columns: "Browser TTS" (instant, Web Speech API), "Basic" (single edge-tts voice), "Gendered" (male/female/narrator voices), and "Character Voices" (XTTS voice cloning). Character Voices is disabled with a link to Settings when GPU is not configured. The choice can be remembered and changed later via the mode icon in the playback controls.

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

Optional setting that skips username/password login when the site is behind Cloudflare Zero Trust. Only TOTP verification is required. The `/api/auth/totp-only` endpoint validates the request's source IP against Cloudflare's published IP ranges (fetched at startup and cached in `backend/core/cloudflare.py`).

### Encryption at Rest

- AES-256-GCM via the `cryptography` library
- TOTP secrets, SMTP passwords, Graph API client secrets, and source auth credentials encrypted before database storage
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
- Path traversal protection on SPA static file serving and all file-serving API endpoints (voice preview, demucs preview, game voice scan)
- File upload size limits (50 MB for voice profile clips)

### Setup Guard Middleware

When `setup_complete` is false, all API endpoints except `/api/health` and `/api/setup/*` return 403. This prevents any authenticated endpoints from being called before initial setup. Database errors during the setup check return 503 rather than allowing the request through.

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
| Settings — Email | `/settings/smtp` | Email configuration (Graph API and SMTP) with connection test |
| Settings — Scanner | `/settings/scanner` | Archive Scanner integration config and DB path |
| Settings — Notifications | `/settings/notifications` | Per-type notification delivery preferences |
| Settings — Collections | `/settings/collections` | Collection management |
| Settings — Tags | `/settings/tags` | Tag management |
| Settings — GPU | `/settings/gpu` | GPU mode configuration, worker URL, health check |
| Settings — Voices | `/settings/voices` | Voice profile management (upload, clip search, game extract) |
| Settings — Pronunciation | `/settings/pronunciation` | XTTS pronunciation overrides |
| Settings — Speaker Aliases | `/settings/speaker-aliases` | Speaker name to character mapping |
| Settings — System Logs | `/settings/logs` | Application event log viewer |
| New Works Feed | `/discover` | Scanner discovery feed with enrichment, archive, and dismiss |
| Tracked Tags | `/discover/tags` | Manage tracked relationship tags in Scanner config |
| Characters | `/characters` | Global character voice assignment across all fics |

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
| `voice_profiles` | Voice cloning reference profiles |
| `voice_profile_clips` | Reference clips per profile |
| `character_voice_assignments` | Character to voice profile mapping |
| `speaker_name_aliases` | Speaker name to character mapping |
| `pronunciation_overrides` | XTTS pronunciation replacements |
| `gpu_machine_config` | GPU worker configuration (singleton) |
| `gpu_job_queue` | GPU synthesis job tracking |
| `scanner_discoveries` | Enriched works discovered by the Archive Scanner |
| `scanner_sync_state` | Last-processed position per Scanner tag |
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
| Gendered Audio | `{storage_path}/audio/{fic_id}/{chapter_id}_gendered/p{NNNN}.mp3` |
| Character Audio | `{storage_path}/audio/{fic_id}/{chapter_id}_character/p{NNNN}.mp3` |
| Voice Profiles | `{storage_path}/voice_profiles/{profile_id}/` |
| Demucs Output | `{storage_path}/demucs_output/` |
| Backups | `{backup_location}/backup_{YYYY-MM-DD_HHMMSS}/` (database.db + storage.tar.gz) |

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

Each notification type has configurable UI and email toggles. Email delivery requires either Microsoft Graph API or SMTP to be configured. Graph API is preferred when both are configured. Email toggles are disabled in the UI when neither is set up.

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
FLARESOLVERR_URL=<optional, URL of standalone FlareSolverr container for Cloudflare-protected sites>
EDGE_TTS_DEFAULT_VOICE=en-US-AriaNeural
AUDIO_GENERATION_TIMEOUT=300
COQUI_TOS_AGREED=1 (required for XTTS model download)
TORCH_FORCE_WEIGHTS_ONLY_LOAD=0 (required for XTTS checkpoint loading)
```

### Runtime Settings (Database)

Managed via the Settings page after setup:

| Setting | Default | Purpose |
|---|---|---|
| `storage_path` | (set during setup) | Fic file storage directory |
| `theme` | `dark` | UI theme (dark/light) |
| `graph_tenant_id/client_id/client_secret/sender_address` | (optional) | Microsoft Graph API email (recommended) |
| `smtp_host/port/username/password` | (optional) | SMTP email fallback |
| `scanner_config_path` | (optional) | Path to Archive Scanner's config.json |
| `backup_location` | (optional) | Backup destination path |
| `backup_schedule` | (optional) | Backup frequency (cron expression) |
| `backup_retain_count` | `5` | Number of backups to keep before auto-pruning |
| `cloudflare_trust_enabled` | `false` | Skip username/password on login |
| `remember_device_days` | `30` | Days a remembered device stays logged in |

### Audio Storage Settings (Database)

| Setting | Default | Purpose |
|---|---|---|
| `max_budget_mb` | `5000` | Maximum audio cache size in MB |
| `cache_ttl_days` | `7` | Days before non-favourite audio is purged |
| `favourite_retention_permanent` | `true` | Keep audio for favourite fics indefinitely |

## Logging

Unified hybrid logging: a single `logger.info()` call writes to both stdout and the SystemLog database table automatically.

| Channel | Handler | Level | Scope |
|---|---|---|---|
| Console | StreamHandler (stdout) | INFO+ | All loggers |
| File | RotatingFileHandler | INFO+ | All loggers |
| Database | SystemLogHandler | INFO+ | `backend.*` loggers only |

- **File:** `{LOG_DIR}/app.log` (rotating, 10 MB max, 5 backups)
- **Format:** `{ISO8601 Timestamp} | {LEVEL} | {Logger Name} | {Message}`
- **Structured metadata:** `extra={"event_type": "sync", "source_site": "ao3", "details": "..."}` maps to SystemLog columns
- **Failure isolation:** SystemLogHandler uses its own short-lived DB session, decoupled from request transactions; DB write failures are swallowed and logged to stderr
- **Sensitive data redaction:** `_RedactingFilter` scrubs passwords, tokens, keys, auth headers from all log output
- **Start/end pairs:** Every logged operation has both a start and completion/failure message

## CI/CD

### GitHub Actions Workflows

| Workflow | Trigger | Steps |
|---|---|---|
| **CI on Commit** (`Commit.yml`) | Push to any branch | Checkout, Setup Python 3.11, Install backend deps, Setup Node.js 22, Install frontend deps, Build frontend |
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
2. **Stage 2** (`python:3.11-slim`): Installs Python dependencies (including Coqui TTS, PyTorch CPU, BookNLP, Demucs), copies backend + built frontend, runs as non-root user

**Production (`docker-compose.yml`):**
- `app` service: FastAPI + built frontend, volumes for data/logs/storage
- `nginx` service: Reverse proxy with SSL termination, security headers, rate limiting
- SSL certificates mounted from `nginx/ssl/`

**Development (`docker-compose.dev.yml`):**
- `app` service on port 7000, hardcoded dev secrets, bind-mounted data/logs/storage volumes
- FlareSolverr runs as a standalone external container (accessed via `host.docker.internal:8191`)

**GPU Worker (`gpu_worker/docker-compose.yml`):**
- Optional standalone service deployed on a GPU machine for fast XTTS v2 inference
- Python 3.11 base with NVIDIA CUDA runtime, `COQUI_TOS_AGREED=1` and `TORCH_FORCE_WEIGHTS_ONLY_LOAD=0`
- Exposes port 8001, authenticated via `API_KEY` header (constant-time comparison)
- Can also be run directly via VS Code for development (Python 3.11 venv)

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

- Python 3.11 (3.12+ is incompatible with Coqui TTS)
- Node.js 22+ (build only)
- Docker and Docker Compose (Linux deployment)
- IIS with URL Rewrite and ARR (Windows deployment)
- NVIDIA GPU with CUDA (optional, for remote GPU worker)

### Network Requirements

- HTTPS (port 443) for client access (or port 80 for HTTP redirect)
- Outbound HTTPS for FanFicFare downloads, edge-tts voice synthesis, and source site access
- Outbound HTTPS to `graph.microsoft.com` and `login.microsoftonline.com` for Graph API email (or outbound SMTP for SMTP fallback)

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
| FlareSolverr | `http://localhost:8191` |
| GPU Worker | `http://<gpu-machine-ip>:8001` |

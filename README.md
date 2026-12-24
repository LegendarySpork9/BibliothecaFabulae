# BibliothecaFabulae [![Commit Status](https://github.com/LegendarySpork9/BibliothecaFabulae/actions/workflows/Commit.yml/badge.svg?event=push)](https://github.com/LegendarySpork9/BibliothecaFabulae/actions/workflows/Commit.yml) [![PR Status](https://github.com/LegendarySpork9/BibliothecaFabulae/actions/workflows/Pull%20Request.yml/badge.svg)](https://github.com/LegendarySpork9/BibliothecaFabulae/actions/workflows/Pull%20Request.yml)

Self-hosted personal fanfiction archive and reader. Downloads fics from bookmarks and favourites across 100+ supported sites (AO3, FFNet, Wattpad, SpaceBattles, Royal Road, etc.), stores them locally with full metadata, and provides a private web interface for reading, searching, and organising your collection. Integrates with the separate Archive Scanner project for new work discovery by relationship tag. Supports email notifications via Microsoft Graph API (recommended) or SMTP. Includes a multi-phase text-to-speech reader with gender-differentiated and character-specific voice cloning.

## Features

- **Archive** — Download and preserve fics from 100+ sites via FanFicFare, with full metadata, version history, and automatic update checking
- **Read** — Web reader with reading position tracking, full-text search (FTS5), and PDF export (A5, 6x9, A4, Letter)
- **Organise** — Collections (manual and smart), custom tags, saved filters, bulk operations, favourites
- **Discover** — Archive Scanner integration for new work discovery by relationship tag across AO3, FFNet, Fimfiction, SpaceBattles, Sufficient Velocity, Wattpad, and Quotev
- **Listen** — Four TTS modes: browser-native (Web Speech API), basic (edge-tts), gendered (dialogue attribution + male/female/narrator voices), and character voices (XTTS v2 voice cloning)
- **Notify** — Email notifications (Graph API or SMTP) for new chapters, sync results, auth issues, and low storage warnings
- **Backup** — Scheduled or manual backups of the SQLite database and storage directory with auto-pruning

## Tech Stack

| Technology | Purpose |
|------------|---------|
| Python 3.11 | Backend language |
| FastAPI | Backend framework |
| React 19 + TypeScript | Frontend SPA |
| Tailwind CSS | Styling |
| SQLite | Database (WAL mode, FTS5) |
| SQLAlchemy | ORM (async) |
| Alembic | Database migrations |
| FanFicFare | Download engine (100+ sites) |
| edge-tts | Text-to-speech (300+ neural voices) |
| Coqui XTTS v2 | Voice cloning (optional GPU worker) |
| BookNLP | Dialogue attribution |
| Demucs | Vocal isolation |
| PyTorch | ML framework |
| Docker + Nginx | Deployment (Linux) |
| IIS | Deployment (Windows) |
| pytest | Testing (587 tests) |

## Deployment

| Mode | Description |
|------|-------------|
| Docker + Nginx | Production deployment on Linux with TLS termination |
| Docker Dev | Development with exposed port 7000 and bind-mounted volumes |
| IIS | Windows deployment with URL Rewrite reverse proxy |
| GPU Worker | Optional NVIDIA GPU container for fast XTTS v2 inference |

See [infrastructure.md](infrastructure.md) for full architecture, data models, security details, and configuration reference.

## Status

Active development

## Documentation

Setup, configuration, and usage documentation is available on the [LegendarySpork9 Wiki](https://wiki.legendaryspork9.co.uk).

---

Copyright © 2026 Toby Hunter, All rights reserved.

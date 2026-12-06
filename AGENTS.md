# AGENTS.md — AI Context & Orchestration Guide for SUMITRO × ARTEX

> **Untuk AI Coding Models / Agents:** Baca file ini terlebih dahulu sebelum mengubah kode apa pun di repository `sumitro`.

## 1. Apa itu Project Ini?

**SUMITRO × ARTEX** adalah platform pertahanan dan intelijen anti-judi online (judol) 3-tier:
- **SUMITRO (`core/`, `api/`, `db/`, `blocker/`, `scripts/`)**: Sistem deteksi domain judol 2-layer (**Layer 1** deterministic infrastructure fingerprinting + bulk-registration burst scoring; **Layer 2** Vision bootstrap) dengan blokir real-time di Chrome MV3 (`declarativeNetRequest` + WebSocket `LISTEN/NOTIFY`).
- **Integration Bridge (`integration/bridge.go`)**: Penghubung HTTP stdlib-only antara SUMITRO API (`:8000`) dan ARTEX Engine (`:8787`).
- **ARTEX (`artex/`)**: Platform autonomous multi-agent recon berbasis **Dual-Graph** (Asset Graph + Exploration Graph), MITM Traffic Recorder, Evidence Store, Multi-LLM Pool, Sandboxed Workers, dan Next.js Operator Dashboard.

---

## 2. Aturan Keras (Non-Negotiable Invariants)

Setiap AI agent & subagent **WAJIB** mematuhi aturan berikut tanpa pengecualian:

1. **Core Seam (`core/contract.go`) Tidak Boleh Bocor**:
   - Package `core/` **HARUS** Go stdlib-only. **Dilarang keras** mengimpor Chrome API, WebSocket, HTTP server, database driver, atau kode UI di dalam `core/`.
   - Tes mental wajib sebelum commit di `core/`: *"Apakah file ini tetap bisa di-compile jika folder `blocker/` dihapus?"* Jika tidak, pindahkan ke `api/` atau `blocker/`.
2. **Layer 1 Bersifat Deterministik (Tanpa ML)**:
   - Jangan menambahkan model ML di `core/layer1/`. Scoring deterministik berbasis field correlation + registration-burst adalah kunci agar halaman blokir bisa menjelaskan `matched_fields` secara transparan.
3. **Cold-Start Honesty**:
   - Database produksi dimulai **kosong**. Jangan pernah menganggap `db/fixtures.sql` sebagai data produksi. Domain yang dikonfirmasi oleh Layer 2 tidak boleh dihitung sebagai Layer 1 preemptive catch.
4. **Zero DB Credentials di Client (`blocker/`)**:
   - Chrome Extension tidak boleh mengakses Supabase/PostgreSQL secara langsung. Semua komunikasi wajib lewat SUMITRO API (`/api/v1/*`).
5. **No CAPTCHA Bypass & Non-Destructive Recon**:
   - Jangan pernah membuat automasi bypass CAPTCHA (mis. untuk `trustpositif.komdigi.go.id` atau `aduankonten.id`). `/trustpositif/verify` adalah stub permanen.
   - Worker ARTEX untuk domain judol hanya boleh melakukan **reconnaissance, pemetaan infrastruktur, dan pengumpulan bukti** di dalam sandbox — bukan aksi destruktif.
6. **Clean Branding**:
   - Gunakan nama **SUMITRO** / module `sumitro` untuk codebase inti dan **ARTEX** hanya untuk komponen di dalam `artex/`.

---

## 3. Pemetaan Subagent & Ownership

Saat menerima tugas dari user atau dari `docs/TASKS.md`, **Lead Orchestrator** memetakan pekerjaan ke subagent spesialis berikut (definisi prompt & jobdesc lengkap ada di `docs/agents/`):

| Subagent | File Definisi | Area Kepemilikan (File Ownership) | Scope Tasks |
|---|---|---|---|
| **Orchestrator** | [`docs/agents/00-orchestrator.md`](docs/agents/00-orchestrator.md) | Koordinasi lintas modul, `README.md`, `docs/` | Pemecahan task, delegasi, review seam & gate |
| **Core Engine Agent** | [`docs/agents/01-core-engine-agent.md`](docs/agents/01-core-engine-agent.md) | `core/`, `scripts/` | Epic 1 (`contract.go`), Epic 2, 3, 4, 7 (`SM-102`, `SM-2xx`, `SM-3xx`, `SM-4xx`, `SM-7xx`) |
| **API, DB & Bridge Agent** | [`docs/agents/02-api-db-agent.md`](docs/agents/02-api-db-agent.md) | `api/`, `db/`, `integration/` | Epic 1 (`schema.sql`, fixtures, stubs), API routes, realtime WS, SUMITRO↔ARTEX bridge |
| **Blocker Extension Agent** | [`docs/agents/03-blocker-extension-agent.md`](docs/agents/03-blocker-extension-agent.md) | `blocker/` | Epic 5, Epic 6 (block page & popup), evidence capture, realtime + polling adapters |
| **ARTEX Intel Agent** | [`docs/agents/04-artex-intel-agent.md`](docs/agents/04-artex-intel-agent.md) | `artex/agent/`, `artex/skills/`, `artex/enrich/`, `artex/llmpool/`, `artex/evidence/`, `artex/traffic/`, `artex/report/`, `artex/guard/` | Playbook recon judol, Asset Graph → SUMITRO feedback, Multi-LLM pool, laporan bukti |
| **Dashboard & UI Agent** | [`docs/agents/05-dashboard-presentation-agent.md`](docs/agents/05-dashboard-presentation-agent.md) | `artex/web/` | Epic 6 (dashboard & Cold-Start tab), visualisasi Asset Graph, triage false-positive |
| **QA, Security & DevOps Agent** | [`docs/agents/06-qa-security-devops-agent.md`](docs/agents/06-qa-security-devops-agent.md) | Dockerfiles, compose, CI, security tests, E2E checks | Epic 8 (demo reliability, fallbacks, fixture purge), auth hardening, sandbox verification |

---

## 4. Cara Eksekusi & Verifikasi

Baca playbook orkestrasi lengkap di [`docs/AI_ORCHESTRATION.md`](docs/AI_ORCHESTRATION.md) sebelum melakukan fan-out subagent.

**Verifikasi wajib sebelum menandai task selesai:**
```bash
# SUMITRO Go modules
go build ./...
go vet ./...
go test ./...

# Pastikan core/ tidak mengimpor dependensi terlarang
grep -rnE 'chrome|websocket|pgx|net/http/server' core/ || true
```

**Referensi Sumber Kebenaran:**
- Arsitektur Gabungan: [`docs/ARCHITECTURE_INTEGRATION.md`](docs/ARCHITECTURE_INTEGRATION.md)
- PRD & Kontrak Produk: [`docs/PRD.md`](docs/PRD.md)
- Epics & Critical Path: [`docs/EPICS.md`](docs/EPICS.md)
- Backlog Detail (`SM-xxx`): [`docs/TASKS.md`](docs/TASKS.md)
- API & Deploy Docs: [`docs/API_DOCS.md`](docs/API_DOCS.md) · [`docs/API_DEPLOY_DOCS.md`](docs/API_DEPLOY_DOCS.md)

<div align="center">
  <img src="https://openmoji.org/data/color/svg/1F6D1.svg" width="72" alt="stop sign" />
  <h1>SUMITRO × ARTEX</h1>
  <p><strong>Preemptive Online Gambling Defense + Autonomous Dual-Graph Threat Intelligence</strong></p>
  <p><em>One Block, Thousand Futures Secured!</em></p>

  ![Go](https://img.shields.io/badge/Go-1.25%2B-00ADD8?style=flat-square)
  ![PostgreSQL](https://img.shields.io/badge/PostgreSQL-Supabase%20%2F%20PG16-336791?style=flat-square)
  ![Chrome Extension](https://img.shields.io/badge/Chrome-MV3-4285F4?style=flat-square)
  ![Next.js](https://img.shields.io/badge/Dashboard-Next.js-000000?style=flat-square)
  ![Multi-LLM](https://img.shields.io/badge/AI-Gemini%20%2B%20Multi--LLM%20Pool-8E44AD?style=flat-square)
</div>

---

## Ringkasan Platform

Repository ini menggabungkan dua sistem yang saling melengkapi menjadi satu platform pertahanan & intelijen anti-judi online (judol) yang jauh lebih kuat:

1. **SUMITRO (Core Detection & Real-time Edge Blocker)** — Deteksi 2-layer (**Layer 1** deterministic infrastructure fingerprinting & bulk-registration burst scoring + **Layer 2** Vision bootstrap) dengan propagasi blokir real-time via WebSocket (`LISTEN/NOTIFY`) ke **Chrome Extension MV3** (`declarativeNetRequest`) dan halaman blokir yang menjelaskan alasan blokir (`matched_fields`).
2. **ARTEX (`artex/` — Autonomous Multi-Agent Intel & Evidence Engine)** — Platform multi-agent berbasis **Dual-Graph** (**Asset Graph** + **Exploration Graph**), **MITM Traffic Recorder**, **Evidence Store**, **Multi-LLM Pool & Failover**, **Sandboxed Workers**, serta **Next.js Operator Dashboard**.

**Kenapa digabung?**
- **SUMITRO** sangat cepat memblokir situs di browser user secara real-time, tapi awalnya pasif menunggu user mengunjungi situs baru dan hanya menyimpan tabel flat.
- **ARTEX** melengkapi SUMITRO dengan investigasi otonom di sandbox untuk memetakan seluruh jaringan sindikat (mirror domain, subdomain, redirect chain, IP bersama, payment gateway), merekam bukti HTTP lengkap untuk laporan Komdigi/ISP/Bank, menyediakan rotasi Multi-LLM, dan langsung memberi dashboard operator siap pakai.

> Baca blueprint teknis lengkapnya di [**`docs/ARCHITECTURE_INTEGRATION.md`**](docs/ARCHITECTURE_INTEGRATION.md).

---

## Daftar Isi

- [Struktur Repository](#struktur-repository)
- [Arsitektur Gabungan](#arsitektur-gabungan)
- [Quick Start (Menjalankan Lokal)](#quick-start-menjalankan-lokal)
  - [1. Jalankan SUMITRO API & Database](#1-jalankan-sumitro-api--database)
  - [2. Pasang Chrome Extension (Blocker)](#2-pasang-chrome-extension-blocker)
  - [3. Jalankan ARTEX Autonomous Intel Engine](#3-jalankan-artex-autonomous-intel-engine)
  - [4. Aktifkan Bridge SUMITRO ↔ ARTEX](#4-aktifkan-bridge-sumitro--artex)
- [Panduan Implementasi untuk Tim](#panduan-implementasi-untuk-tim)
- [Ringkasan API SUMITRO](#ringkasan-api-sumitro)
- [Environment Variables](#environment-variables)
- [Dokumentasi Teknis](#dokumentasi-teknis)
- [Keamanan & Lisensi](#keamanan--lisensi)

---

## Struktur Repository

```text
sumitro/
├── core/                       # Core Detection Engine SUMITRO (Go stdlib-only)
│   ├── contract.go             # Kontrak Verdict (portabel ke Chrome / Android VpnService)
│   ├── feedback.go             # Loop umpan balik Layer 2 -> Layer 1 cluster seeding
│   ├── layer1/                 # Fingerprint extractor, cluster matcher, burst & fillrate
│   └── layer2/                 # Vision client (Gemini), verdict decider, cache fallback
├── api/                        # SUMITRO HTTP & WebSocket API (:8000)
├── db/                         # PostgreSQL/Supabase schema, fixtures, repositories
├── blocker/                    # Chrome Extension Manifest V3 (declarativeNetRequest + UI)
├── scripts/                    # Utilitas bootstrap_run & fillrate_report
├── integration/                # Bridge Go (SUMITRO <-> ARTEX HTTP client & contracts)
│   └── bridge.go               # TriggerInvestigation() & FeedBackToSumitro()
├── artex/                      # Autonomous Multi-Agent Intel Engine (:8787)
│   ├── agent/                  # Planner, worker orchestration, budgets, hypothesis ledger
│   ├── db/                     # Dual-Graph storage (Asset Graph + Exploration Graph)
│   ├── enrich/                 # Asset & DNS/infrastructure enrichment
│   ├── evidence/ & traffic/    # MITM traffic capture & verifiable HTTP receipts
│   ├── guard/ & egress-guard/  # Scope rules, approval gates, egress controls
│   ├── llmpool/                # Multi-provider LLM rotation & failover (termasuk Ollama)
│   ├── report/                 # Generator laporan bukti
│   ├── sandbox/                # Isolasi container worker
│   └── web/                    # Next.js Operator Dashboard
├── docs/                       # PRD, Epics, Tasks, API Docs, Deploy Docs, Integration Blueprint
│   ├── AI_ORCHESTRATION.md     # Playbook orkestrasi AI Agent & Subagent untuk eksekusi tasks
│   └── agents/                 # Definisi role & prompt subagent terpisah (00 s/d 06)
├── AGENTS.md                   # Entry-point konteks AI model (aturan keras, routing, verifikasi)
├── .env.example                # Template environment variable SUMITRO + ARTEX Bridge
├── go.mod / go.sum             # Go module `sumitro`
└── RELEASES.md                 # Catatan rilis SUMITRO
```

---

## Arsitektur Gabungan

```mermaid
flowchart LR
    USER["User Browser + Chrome Extension (blocker/)"]
    SAPI["SUMITRO API (:8000) + L1/L2 Engine (core/)"]
    BR["Integration Bridge (integration/bridge.go)"]
    ART["ARTEX Engine (:8787) — Planner, Sandboxed Workers & Dual-Graph"]
    UI["Operator Dashboard (artex/web/) + Evidence Reports"]

    USER <-->|"WS /realtime & /check"| SAPI
    SAPI -->|"L2 Confirmed Judol"| BR
    BR -->|"POST /api/tasks"| ART
    ART --> UI
    ART -->|"Discovered Mirror / Sibling Domains"| BR
    BR -->|"POST /api/v1/fingerprint (Preemptive Block)"| SAPI
```

**5 Pilar Kolaborasi Utama:**
1. **Closed-Loop Discovery**: Domain yang terkonfirmasi di SUMITRO Layer 2 otomatis memicu investigasi ARTEX untuk melacak mirror/sibling domain dan mengirimnya kembali ke SUMITRO Layer 1.
2. **Dual-Graph Syndicate Mapping**: ARTEX memetakan relasi `root_domain → subdomain → ip → service → endpoint` sehingga pola sindikat terlihat utuh.
3. **Court-Grade Evidence**: Bukti HTTP request/response dari `artex/traffic/` dan `artex/evidence/` memperkuat laporan ke Komdigi, ISP, dan bank/e-wallet.
4. **Multi-LLM Resilience**: `artex/llmpool/` menghilangkan ketergantungan pada satu API key tunggal.
5. **Sandboxed Execution**: Semua probing situs judol berjalan di container terisolasi (`artex/sandbox/` & `artex/egress-guard/`) dengan guardrail ketat.

---

## Quick Start (Menjalankan Lokal)

**Prasyarat:**
- **Go 1.25+** (untuk SUMITRO API)
- **PostgreSQL / Supabase** (untuk SUMITRO)
- **Docker & Docker Compose** (untuk menjalankan ARTEX Engine + Runner + Sandbox)
- **Google Chrome** (untuk memuat unpacked extension `blocker/`)
- **Gemini API Key** (dan opsional provider LLM lain untuk ARTEX)

### 1. Jalankan SUMITRO API & Database

```bash
# 1. Konfigurasi environment
cp .env.example .env
# Isi DATABASE_URL, DATABASE_DIRECT_URL, GEMINI_API_KEY di .env

# 2. Terapkan schema database (idempotent, aman dijalankan ulang)
psql "$DATABASE_URL" -f db/schema.sql
# Opsional data demo (hapus sebelum demo/produksi):
# psql "$DATABASE_URL" -f db/fixtures.sql

# 3. Build dan jalankan SUMITRO API (port :8000)
go build -o sumitro-api ./api
./sumitro-api
# atau langsung:
# go run ./api
```

Verifikasi API berjalan:
```bash
curl http://localhost:8000/api/v1/blocklist
```

Jalankan unit test SUMITRO (tidak membutuhkan DB live atau API key):
```bash
go build ./...
go vet ./...
go test ./...
```

### 2. Pasang Chrome Extension (Blocker)

1. Buka `chrome://extensions` di Google Chrome.
2. Aktifkan **Developer mode** (pojok kanan atas).
3. Klik **Load unpacked** → pilih folder `blocker/`.
4. Pastikan `blocker/lib/config.js` mengarah ke `http://localhost:8000/api/v1`.

### 3. Jalankan ARTEX Autonomous Intel Engine

```bash
cd artex
cp .env.example .env
# Set POSTGRES_PASSWORD, ARTEX_RUNNER_TOKEN, dan LLM key di artex/.env

# Build service utama + worker sandbox
docker compose build artex artex-runner
docker compose --profile build-only build artex-worker artex-egress-proxy

# Jalankan PostgreSQL, panel ARTEX (:8787), dan runner
docker compose up -d
```

Buka **http://localhost:8787**, lalu ambil one-time setup token dari log:
```bash
docker compose logs artex | grep "Setup token"
```
*(Panduan troubleshooting & Docker Desktop Windows/macOS tersedia di [`artex/INSTALL.md`](artex/INSTALL.md).)*

### 4. Aktifkan Bridge SUMITRO ↔ ARTEX

1. Setelah login ke panel ARTEX (`http://localhost:8787`), buat API token dan konfigurasi profil LLM di **System → LLM**.
2. Kembali ke `.env` di root `sumitro/` dan isi:
   ```env
   ARTEX_BASE_URL=http://localhost:8787
   ARTEX_API_TOKEN=<token-dari-artex>
   SUMITRO_BASE_URL=http://localhost:8000/api/v1
   ```
3. Gunakan package [`integration`](integration/bridge.go) untuk menyambungkan event Layer 2 SUMITRO ke ARTEX dan umpan balik domain temuan ARTEX ke SUMITRO.

---

## Panduan Implementasi untuk Tim

Agar semua anggota tim bisa langsung bergerak paralel tanpa saling tabrakan, ikuti pembagian ownership dan checklist berikut:

### 1. Tim Backend & Core Engine (`core/`, `api/`, `db/`, `integration/`)
- **Aturan Emas (`core/`):** `core/` **tidak boleh** mengimpor kode Chrome, WebSocket, atau UI (jaga portabilitas ke Android `VpnService`).
- **Tugas Prioritas:**
  - [ ] Sambungkan `integration.NewBridge(integration.ConfigFromEnv()).TriggerInvestigation(...)` di `api/main.go` (dalam goroutine background) saat `layer2.Decide` mengonfirmasi `is_judol == true`.
  - [ ] Tambahkan endpoint penerima webhook (mis. `POST /api/v1/intel/ingest`) agar ARTEX bisa mengirim batch domain mirror + `evidence_ref` sekaligus ke Layer 1.
  - [ ] Tambahkan middleware API Key / JWT untuk seluruh route `/api/v1/*` sebelum deployment publik.

### 2. Tim AI, Agent & Recon (`artex/agent/`, `artex/skills/`, `artex/llmpool/`, `core/layer2/`)
- **Tugas Prioritas:**
  - [ ] Buat custom skill/playbook di `artex/skills/` khusus investigasi jaringan judol (DNS/WHOIS pivot, redirect tracer, mirror finder, deteksi keyword/payment gateway).
  - [ ] Konfigurasi guardrail di `artex/guard/` agar worker hanya melakukan **reconnaissance & pengumpulan bukti** (non-destruktif, patuh hukum).
  - [ ] Integrasikan `artex/llmpool/` agar rotasi multi-LLM & failover bisa dipakai bersama oleh Layer 2 Vision dan ARTEX Workers.

### 3. Tim Browser Extension & Mobile Blocker (`blocker/`)
- **Tugas Prioritas:**
  - [ ] Pastikan `blocker/` menampilkan metadata tambahan jika domain berasal dari hasil investigasi ARTEX (mis. badge/keterangan cluster sindikat & link ringkasan bukti).
  - [ ] Jaga agar extension **tidak pernah** menyimpan kredensial database langsung (semua akses tetap lewat SUMITRO API).
  - [ ] Siapkan adapter berikutnya (Android `VpnService`) mengikuti kontrak `core/contract.go`.

### 4. Tim Frontend & Operator Dashboard (`artex/web/`)
- **Tugas Prioritas:**
  - [ ] Kustomisasi tampilan dashboard ARTEX (`artex/web/`) dengan widget status SUMITRO (`GET /api/v1/bootstrap/latest`, total domain terblokir L1 vs L2, dan antrean laporan false-positive).
  - [ ] Manfaatkan visualisasi Asset Graph & Evidence Viewer bawaan ARTEX untuk menyajikan peta sindikat dan export laporan B2G/B2B (`artex/report/`).

### 5. Tim DevOps & Security (`artex/sandbox/`, `artex/egress-guard/`, `docs/API_DEPLOY_DOCS.md`)
- **Tugas Prioritas:**
  - [ ] Buat `docker-compose` terpadu di root untuk menyalakan SUMITRO API + ARTEX + PostgreSQL dalam satu jaringan internal.
  - [ ] Perketat origin check WebSocket (`api/realtime.go`), batasi CORS, dan aktifkan `artex/egress-guard/` agar worker tidak membocorkan IP internal saat mengakses situs judol.

### Alur Git Tim
- Ikuti panduan branch, Conventional Commits, dan PR review di [`docs/GIT_TIPS.md`](docs/GIT_TIPS.md).
- Satu branch = satu task (`feat/<ID>-nama-singkat`, `fix/<ID>-nama-singkat`).

---

## Ringkasan API SUMITRO

Base URL: `/api/v1` (JSON, kecuali `GET /realtime` yang menggunakan WebSocket).

```text
GET  /blocklist               ?since=<ISO>                   -> {domains:[...], updated_at}
POST /check                   {domain}                       -> {status, confidence, source, reason}
POST /analyze                 {domain, evidence_b64}         -> {is_judol, confidence, reason, domain_id}
POST /fingerprint             {domain}                       -> {cluster_id, registrar, ip, ns, tld, match_score, matched_fields}
GET  /domains                 ?limit&offset&source&status    -> {items:[...], total}
GET  /domains/{id}            —                              -> {domain, detections[], whois, cluster, siblings[], evidence_url}
POST /report-false-positive   {domain_id, note}              -> {ok:true}
GET  /bootstrap/latest        —                              -> {l2_confirmations, l1_preemptive_catches, l1_misses, ratio}
POST /trustpositif/verify     {domain}                       -> {domain, is_blocked} (permanent stub)
GET  /realtime                —                              -> WebSocket push setiap domain baru diblokir
```

Referensi lengkap request/response: [`docs/API_DOCS.md`](docs/API_DOCS.md).

---

## Environment Variables

Salin `.env.example` ke `.env` (file `.env` sudah masuk `.gitignore` — **jangan pernah commit secret**):

| Variable | Wajib | Fungsi |
|---|---|---|
| `DATABASE_URL` | Ya | Koneksi PostgreSQL/Supabase (pooler, transaction mode) untuk query normal |
| `DATABASE_DIRECT_URL` | Untuk realtime | Koneksi session-scoped untuk `LISTEN/NOTIFY` pada `GET /api/v1/realtime` |
| `GEMINI_API_KEY` | Untuk `/analyze` | Kunci API Vision Layer 2 (jika kosong, `/analyze` fallback ke stub) |
| `GEMINI_MODEL` | Opsional | Override model vision (default `gemini-2.0-flash`) |
| `GEMINI_CACHE_DIR` | Opsional | Direktori cache fallback verdict jika panggilan live gagal |
| `ARTEX_BASE_URL` | Untuk Bridge | URL panel/API ARTEX (default `http://localhost:8787`) |
| `ARTEX_API_TOKEN` | Untuk Bridge | API token ARTEX untuk memicu investigasi otonom |
| `SUMITRO_BASE_URL` | Untuk Bridge | URL base API SUMITRO (default `http://localhost:8000/api/v1`) |

---

## Dokumentasi Teknis

- **AI Context & Agent Orchestration**: [`AGENTS.md`](AGENTS.md) · [`docs/AI_ORCHESTRATION.md`](docs/AI_ORCHESTRATION.md) · [`docs/agents/`](docs/agents/)
- **Integrasi SUMITRO × ARTEX**: [`docs/ARCHITECTURE_INTEGRATION.md`](docs/ARCHITECTURE_INTEGRATION.md)
- **Product Requirements Document (PRD)**: [`docs/PRD.md`](docs/PRD.md)
- **Epics & Task Backlog**: [`docs/EPICS.md`](docs/EPICS.md) · [`docs/TASKS.md`](docs/TASKS.md)
- **API Reference & Deploy Notes**: [`docs/API_DOCS.md`](docs/API_DOCS.md) · [`docs/API_DEPLOY_DOCS.md`](docs/API_DEPLOY_DOCS.md)
- **Panduan Git Tim**: [`docs/GIT_TIPS.md`](docs/GIT_TIPS.md)
- **Dokumentasi ARTEX Engine**: [`artex/README.md`](artex/README.md) · [`artex/INSTALL.md`](artex/INSTALL.md) · [`artex/docs/ARCHITECTURE.md`](artex/docs/ARCHITECTURE.md)

---

## Keamanan & Lisensi

- **Keamanan**: Sebelum mengekspos API SUMITRO ke internet publik, wajib pasang autentikasi API Key/JWT, batasi CORS, dan perketat origin WebSocket (`docs/API_DEPLOY_DOCS.md`). Pastikan ARTEX worker selalu berjalan dengan sandbox & guardrail aktif (`artex/SECURITY.md`).
- **Lisensi**: Komponen `artex/` menggunakan lisensi **GNU Affero General Public License v3.0 (AGPL-3.0)** sesuai [`artex/LICENSE`](artex/LICENSE). Pastikan seluruh penggunaan dan distribusi mematuhi ketentuan lisensi tersebut.

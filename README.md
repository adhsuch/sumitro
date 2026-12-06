<div align="center">
  <img src="https://openmoji.org/data/color/svg/1F6D1.svg" width="72" alt="stop sign" />
  <h1>SUMITRO</h1>
  <p><strong>Preemptive Online Gambling Defense & Autonomous Dual-Graph Threat Intelligence Platform</strong></p>
  <p><em>One Block, Thousand Futures Secured!</em></p>

  ![Go](https://img.shields.io/badge/Go-1.25%2B-00ADD8?style=flat-square)
  ![PostgreSQL](https://img.shields.io/badge/PostgreSQL-Supabase%20%2F%20PG16-336791?style=flat-square)
  ![Chrome Extension](https://img.shields.io/badge/Chrome-MV3-4285F4?style=flat-square)
  ![Next.js](https://img.shields.io/badge/Dashboard-Next.js-000000?style=flat-square)
  ![Multi-LLM](https://img.shields.io/badge/AI-Gemini%20%2B%20Multi--LLM%20Pool-8E44AD?style=flat-square)
</div>

---

## Tentang SUMITRO

**SUMITRO** adalah platform pertahanan proaktif dan intelijen ancaman anti-judi online (judol) end-to-end. Mulai dari database kosong (cold-start), SUMITRO mendeteksi situs judol secara real-time, memblokir domain saudara (sibling/mirror) secara preemptif sebelum pernah dikunjungi siapa pun, memetakan jaringan sindikat secara otonom di dalam sandbox, merekam bukti HTTP terverifikasi untuk laporan Komdigi/ISP/Bank, dan menyiarkan pemblokiran ke seluruh perangkat terhubung dalam hitungan detik.

---

## Fitur Utama SUMITRO

- **Preemptive Layer 1 Detection (Deterministik, Tanpa ML)** — Ekstraksi fingerprint infrastruktur (hosting IP, ASN, nameserver, registrar, TLD, tanggal registrasi) dan deteksi *bulk-registration burst* yang menghasilkan `matched_fields` transparan sehingga setiap blokir selalu dapat dijelaskan.
- **Layer 2 Vision Bootstrap & Feedback Loop (`L2 → L1`)** — Konfirmasi visual otomatis berbasis Gemini Vision untuk domain baru yang langsung menyemai cluster Layer 1 secara asynchronous.
- **Real-time Browser Blocking (Chrome MV3)** — Pemblokiran instan menggunakan `declarativeNetRequest`, propagasi WebSocket (`LISTEN/NOTIFY`) dengan fallback polling 3 detik, perlindungan hasil pencarian, halaman blokir interaktif dalam bahasa Indonesia, serta pelaporan false-positive instan.
- **Autonomous Multi-Agent Syndicate Investigation** — Planner dan worker otonom di dalam container sandbox terisolasi (`sandbox/` & `egress-guard/`) untuk melacak mirror domain, subdomain, rantai redirect, shared hosting/CDN, dan endpoint pembayaran secara otomatis.
- **Dual-Graph Threat Intelligence** — Pemetaan terpisah namun terhubung antara **Asset Graph** (`root_domain → subdomain → ip → service → endpoint`) dan **Exploration Graph** (`goal → intent → fact → finding`) dengan jejak audit penuh.
- **Verifiable HTTP Traffic & Evidence Engine** — Perekaman traffic MITM dan penyimpanan bukti request/response mentah lengkap dengan generator laporan siap kirim untuk B2G (Komdigi) dan B2B (ISP/Bank/e-Wallet).
- **Multi-LLM Pool & Failover** — Rotasi multi-provider LLM, failover otomatis, cache fallback offline, serta dukungan model lokal (Ollama) tanpa ketergantungan pada satu API key tunggal.
- **Operator Command Center (Next.js Dashboard)** — Antarmuka web untuk memantau metrik Cold-Start (`L2 confirmations → L1 preemptive catches`), daftar domain & cluster siblings, grafik aset sindikat, traffic & bukti, approval gate, serta antrean false-positive.

---

## Daftar Isi

- [Struktur Repository](#struktur-repository)
- [Arsitektur SUMITRO](#arsitektur-sumitro)
- [Quick Start (Menjalankan Lokal)](#quick-start-menjalankan-lokal)
  - [1. Jalankan SUMITRO Core API & Database](#1-jalankan-sumitro-core-api--database)
  - [2. Pasang Chrome Extension (Blocker)](#2-pasang-chrome-extension-blocker)
  - [3. Jalankan SUMITRO Intel Engine & Dashboard](#3-jalankan-sumitro-intel-engine--dashboard)
  - [4. Aktifkan Bridge Internal](#4-aktifkan-bridge-internal)
- [Panduan Implementasi untuk Tim](#panduan-implementasi-untuk-tim)
- [Ringkasan API SUMITRO](#ringkasan-api-sumitro)
- [Environment Variables](#environment-variables)
- [Dokumentasi Teknis](#dokumentasi-teknis)
- [Pendiri](#pendiri)
- [Keamanan & Lisensi](#keamanan--lisensi)

---

## Struktur Repository

```text
sumitro/
├── core/                       # Core Detection Engine (Go stdlib-only, portabel ke Chrome & Android)
│   ├── contract.go             # Kontrak Verdict (seam tunggal Core -> Blocker)
│   ├── feedback.go             # Feedback loop Layer 2 -> Layer 1 cluster seeding
│   ├── layer1/                 # Fingerprint extractor, cluster matcher, burst & fillrate
│   └── layer2/                 # Vision client (Gemini), verdict decider, cache fallback
├── api/                        # SUMITRO HTTP & WebSocket API (:8000)
├── db/                         # PostgreSQL/Supabase schema, fixtures, repositories
├── blocker/                    # Chrome Extension Manifest V3 (declarativeNetRequest + Block Page)
├── scripts/                    # Utilitas bootstrap_run & fillrate_report
├── integration/                # Internal Service Bridge (Core API <-> Intel Engine)
│   └── bridge.go               # TriggerInvestigation() & FeedBackToSumitro()
├── artex/                      # Autonomous Intel Engine, Dual-Graph DB & Operator Dashboard (:8787)
│   ├── agent/                  # Planner, multi-agent workers, budgets, hypothesis ledger
│   ├── db/                     # Dual-Graph storage (Asset Graph + Exploration Graph)
│   ├── enrich/                 # Asset & DNS/infrastructure enrichment
│   ├── evidence/ & traffic/    # MITM traffic capture & verifiable HTTP receipts
│   ├── guard/ & egress-guard/  # Scope rules, approval gates, egress controls
│   ├── llmpool/                # Multi-provider LLM rotation & failover (termasuk Ollama)
│   ├── report/                 # Generator laporan bukti B2G/B2B
│   ├── sandbox/                # Isolasi container worker
│   └── web/                    # Next.js Operator Command Center
├── docs/                       # PRD, Epics, Tasks, API Docs, Deploy Docs, Architecture Blueprint
│   ├── AI_ORCHESTRATION.md     # Playbook orkestrasi AI Agent & Subagent untuk eksekusi tasks
│   └── agents/                 # Definisi role & prompt subagent terpisah (00 s/d 06)
├── AGENTS.md                   # Entry-point konteks AI model (aturan keras, routing, verifikasi)
├── .env.example                # Template environment variable
├── go.mod / go.sum             # Go module `sumitro`
└── RELEASES.md                 # Catatan rilis
```

---

## Arsitektur SUMITRO

```mermaid
flowchart LR
    USER["User Browser + Chrome Extension (blocker/)"]
    SAPI["SUMITRO Core API (:8000) + L1/L2 Engine (core/)"]
    BR["Internal Bridge (integration/bridge.go)"]
    INTEL["SUMITRO Intel Engine (:8787) — Planner, Sandboxed Workers & Dual-Graph"]
    UI["Operator Command Center (artex/web/) + Evidence Reports"]

    USER <-->|"WS /realtime & /check"| SAPI
    SAPI -->|"L2 Confirmed Judol"| BR
    BR -->|"POST /api/tasks"| INTEL
    INTEL --> UI
    INTEL -->|"Discovered Mirror / Sibling Domains"| BR
    BR -->|"POST /api/v1/fingerprint (Preemptive Block)"| SAPI
```

**Alur Kerja Closed-Loop:**
1. Domain baru yang belum dikenal dianalisis oleh **Layer 2 Vision** dan langsung menyemai cluster **Layer 1** serta menyiarkan blokir ke seluruh browser via WebSocket.
2. Konfirmasi Layer 2 secara otomatis memicu **Intel Engine** di container sandbox untuk memetakan seluruh jaringan sindikat (mirror, redirect, IP bersama, endpoint pembayaran) ke dalam **Dual-Graph** sambil merekam bukti HTTP.
3. Setiap domain mirror/sibling baru yang ditemukan langsung dikirim kembali ke **Layer 1** sehingga terblokir secara preemptif sebelum pernah diakses pengguna.

---

## Quick Start (Menjalankan Lokal)

**Prasyarat:**
- **Go 1.25+**
- **PostgreSQL / Supabase**
- **Docker & Docker Compose**
- **Google Chrome** (untuk memuat unpacked extension `blocker/`)
- **Gemini API Key** (dan opsional provider LLM tambahan untuk Multi-LLM Pool)

### 1. Jalankan SUMITRO Core API & Database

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

Jalankan unit test (tidak membutuhkan DB live atau API key):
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

### 3. Jalankan SUMITRO Intel Engine & Dashboard

```bash
cd artex
cp .env.example .env
# Set POSTGRES_PASSWORD, ARTEX_RUNNER_TOKEN, dan LLM key di artex/.env

# Build service utama + worker sandbox
docker compose build artex artex-runner
docker compose --profile build-only build artex-worker artex-egress-proxy

# Jalankan PostgreSQL, Operator Dashboard (:8787), dan sandbox runner
docker compose up -d
```

Buka **http://localhost:8787**, lalu ambil one-time setup token dari log:
```bash
docker compose logs artex | grep "Setup token"
```
*(Panduan troubleshooting & Docker Desktop Windows/macOS tersedia di [`artex/INSTALL.md`](artex/INSTALL.md).)*

### 4. Aktifkan Bridge Internal

1. Setelah login ke Operator Dashboard (`http://localhost:8787`), buat API token dan konfigurasi profil LLM di **System → LLM**.
2. Isi konfigurasi bridge pada `.env` di root `sumitro/`:
   ```env
   ARTEX_BASE_URL=http://localhost:8787
   ARTEX_API_TOKEN=<token-dari-dashboard>
   SUMITRO_BASE_URL=http://localhost:8000/api/v1
   ```
3. Gunakan package [`integration`](integration/bridge.go) untuk mengaktifkan loop otomatis antara Core API dan Intel Engine.

---

## Panduan Implementasi untuk Tim

Pembagian tanggung jawab dan checklist implementasi per tim:

### 1. Tim Backend & Core Engine (`core/`, `api/`, `db/`, `integration/`)
- **Aturan Emas (`core/`):** `core/` **tidak boleh** mengimpor kode Chrome, WebSocket, DB driver, atau UI agar tetap portabel ke Android `VpnService`.
- **Checklist:**
  - [ ] Sambungkan `integration.NewBridge(integration.ConfigFromEnv()).TriggerInvestigation(...)` di `api/main.go` (goroutine background) saat `layer2.Decide` mengonfirmasi `is_judol == true`.
  - [ ] Tambahkan endpoint batch ingest (`POST /api/v1/intel/ingest`) agar domain mirror + referensi bukti masuk langsung ke Layer 1 dan tersiar via `/realtime`.
  - [ ] Tambahkan middleware API Key / JWT pada seluruh route `/api/v1/*` sebelum rilis publik.

### 2. Tim AI, Agent & Threat Intel (`artex/agent/`, `artex/skills/`, `artex/llmpool/`, `core/layer2/`)
- **Checklist:**
  - [ ] Buat playbook recon khusus judol di `artex/skills/` (DNS/WHOIS pivot, pelacakan redirect, identifikasi mirror domain, pemetaan payment gateway).
  - [ ] Konfigurasi guardrail di `artex/guard/` agar worker hanya melakukan **reconnaissance & pengumpulan bukti non-destruktif**.
  - [ ] Hubungkan `artex/llmpool/` agar rotasi multi-LLM & failover mendukung analisis Layer 2 dan worker investigasi.

### 3. Tim Browser Extension & Mobile Blocker (`blocker/`)
- **Checklist:**
  - [ ] Tampilkan informasi tambahan di halaman blokir jika domain berasal dari pemetaan jaringan sindikat (cluster siblings & ringkasan bukti).
  - [ ] Pastikan extension **tidak pernah** menyimpan kredensial database langsung (semua akses melalui SUMITRO API).
  - [ ] Siapkan adapter berikutnya (Android `VpnService`) mengikuti kontrak `core/contract.go`.

### 4. Tim Frontend & Operator Dashboard (`artex/web/`)
- **Checklist:**
  - [ ] Tambahkan panel metrik Cold-Start (`GET /api/v1/bootstrap/latest`), daftar domain L1/L2, detail cluster siblings, dan antrean review false-positive.
  - [ ] Integrasikan tampilan Asset Graph, Evidence Viewer, dan export laporan B2G/B2B (`artex/report/`).

### 5. Tim DevOps & Security (`artex/sandbox/`, `artex/egress-guard/`, `docs/API_DEPLOY_DOCS.md`)
- **Checklist:**
  - [ ] Satukan orkestrasi Docker Compose di root (SUMITRO Core API + Intel Engine + PostgreSQL) dalam satu jaringan internal.
  - [ ] Perketat origin check WebSocket (`api/realtime.go`), batasi CORS, dan aktifkan `artex/egress-guard/` untuk isolasi penuh worker.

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
| `ARTEX_BASE_URL` | Untuk Intel Engine | URL internal Intel Engine (default `http://localhost:8787`) |
| `ARTEX_API_TOKEN` | Untuk Intel Engine | API token internal untuk memicu investigasi otonom |
| `SUMITRO_BASE_URL` | Untuk Bridge | URL base Core API SUMITRO (default `http://localhost:8000/api/v1`) |

---

## Dokumentasi Teknis

- **AI Context & Agent Orchestration**: [`AGENTS.md`](AGENTS.md) · [`docs/AI_ORCHESTRATION.md`](docs/AI_ORCHESTRATION.md) · [`docs/agents/`](docs/agents/)
- **Arsitektur Sistem**: [`docs/ARCHITECTURE_INTEGRATION.md`](docs/ARCHITECTURE_INTEGRATION.md)
- **Product Requirements Document (PRD)**: [`docs/PRD.md`](docs/PRD.md)
- **Epics & Task Backlog**: [`docs/EPICS.md`](docs/EPICS.md) · [`docs/TASKS.md`](docs/TASKS.md)
- **API Reference & Deploy Notes**: [`docs/API_DOCS.md`](docs/API_DOCS.md) · [`docs/API_DEPLOY_DOCS.md`](docs/API_DEPLOY_DOCS.md)
- **Panduan Git Tim**: [`docs/GIT_TIPS.md`](docs/GIT_TIPS.md)
- **Dokumentasi Intel Engine**: [`artex/INSTALL.md`](artex/INSTALL.md) · [`artex/docs/ARCHITECTURE.md`](artex/docs/ARCHITECTURE.md)

---

## Pendiri

SUMITRO didirikan oleh:

- **Ibrahim Ferizarizqi Permana**
- **Adham Sachadeva Purwadi**
- **Ahmad Rafli**

---

## Keamanan & Lisensi

- **Keamanan**: Sebelum mengekspos API ke internet publik, wajib pasang autentikasi API Key/JWT, batasi CORS, dan perketat origin WebSocket (`docs/API_DEPLOY_DOCS.md`). Pastikan worker investigasi selalu berjalan dengan sandbox & guardrail aktif (`artex/SECURITY.md`).
- **Lisensi**: Direktori `artex/` tunduk pada lisensi **GNU Affero General Public License v3.0 (AGPL-3.0)** sebagaimana tercantum pada [`artex/LICENSE`](artex/LICENSE).

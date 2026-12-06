# SUMITRO × ARTEX — Blueprint Arsitektur & Integrasi

Dokumen ini menjelaskan bagaimana **SUMITRO** (Preemptive Online Gambling Detection & Real-time Blocker) dan **ARTEX** (Autonomous Multi-Agent Recon, Dual-Graph Asset/Exploration Intelligence, & Evidence Engine) digabungkan menjadi satu sistem pertahanan dan intelijen siber yang jauh lebih kuat.

---

## 1. Kenapa SUMITRO + ARTEX Digabungkan?

| Kemampuan | SUMITRO (Existing) | ARTEX (`artex/`) | Hasil Kolaborasi |
|---|---|---|---|
| **Deteksi & Blocking Cepat** | Layer 1 fingerprint + burst scoring, Layer 2 Gemini Vision, Chrome MV3 `declarativeNetRequest`, WebSocket `LISTEN/NOTIFY` | Tidak fokus ke end-user browser blocking | Blocking real-time di perangkat pengguna tetap sub-detik lewat SUMITRO |
| **Pemetaan Jaringan Sindikat** | Tabel flat `domains` & `fingerprint_clusters` | **Dual-Graph**: Asset Graph (`root_domain → subdomain → ip → service → endpoint`) + Exploration Graph (`goal → intent → fact → finding`) | Satu domain judol terkonfirmasi otomatis diekspansi menjadi peta sindikat lengkap (mirror, redirect, CDN, payment gateway) |
| **Investigasi Otonom** | Pasif menunggu user mengunjungi situs baru | Multi-agent **Planner + Sandboxed Workers** (`artex/agent/`, `artex/enrich/`, `artex/sandbox/`) | Investigasi aktif & aman di container terisolasi untuk menemukan domain saudara (sibling) sebelum dibuka user |
| **Bukti & Laporan B2G/B2B** | Screenshot dasar + alasan singkat | **MITM Traffic Recorder** (`artex/traffic/`), **Evidence Store** (`artex/evidence/`), **Report Generator** (`artex/report/`) | Laporan ke Komdigi/ISP/Bank dilengkapi bukti HTTP request/response terverifikasi dan audit trail lengkap |
| **Ketahanan AI / LLM** | Single `GEMINI_API_KEY` | **Multi-LLM Pool** (`artex/llmpool/`) dengan rotasi provider, failover, & dukungan Ollama lokal | Tidak ada single point of failure saat kuota API habis |
| **Dashboard Operator** | Belum ada dashboard penuh | **Next.js Web UI** (`artex/web/`) untuk Tasks, Findings, Asset Graph, Traffic, Approvals, Logs | Operator punya command center visual tanpa bangun dari nol |

---

## 2. Arsitektur 3-Tier Terintegrasi

```mermaid
flowchart TB
    subgraph T1["Tier 1 — SUMITRO Edge & Fast Detection (:8000)"]
        EXT["Chrome Extension MV3 (blocker/)"]
        API["SUMITRO Go API (api/)"]
        L1["Layer 1: Fingerprint & Burst Matcher (core/layer1/)"]
        L2["Layer 2: Vision Bootstrap (core/layer2/)"]
        DB1[("PostgreSQL / Supabase (db/)")]
    end

    subgraph BR["Integration Bridge (integration/bridge.go)"]
        TRIG["TriggerInvestigation()"]
        FEED["FeedBackToSumitro()"]
    end

    subgraph T2["Tier 2 — ARTEX Autonomous Intel Engine (:8787)"]
        PLAN["Planner & Multi-Agent Workers (artex/agent/)"]
        GRAPH["Dual-Graph: Asset Graph + Exploration Graph (artex/db/)"]
        MITM["MITM Traffic & Evidence Store (artex/traffic/, artex/evidence/)"]
        LLM["Multi-LLM Pool & Failover (artex/llmpool/)"]
        SBX["Sandboxed Runner & Egress Guard (artex/sandbox/, artex/egress-guard/)"]
        UI["Next.js Operator Console (artex/web/)"]
    end

    EXT <-->|"WS /realtime & /check"| API
    API --> L1
    API --> L2
    L2 -->|"Confirmed judol"| DB1
    L1 -->|"Preemptive block"| DB1

    API -->|"Escalation saat L2 confirm"| TRIG
    TRIG -->|"POST /api/tasks"| PLAN
    PLAN --> SBX
    PLAN --> LLM
    SBX --> MITM
    MITM --> GRAPH
    GRAPH --> UI

    GRAPH -->|"Discovered mirrors & sibling domains"| FEED
    FEED -->|"POST /api/v1/fingerprint"| API
```

---

## 3. Alur Kerja End-to-End (Closed-Loop Intelligence)

1. **Deteksi Awal (SUMITRO Layer 2)**: User mengakses domain judol baru → Chrome Extension (`blocker/`) mengirim bukti ke `POST /api/v1/analyze` → Gemini Vision mengonfirmasi `is_judol: true`.
2. **Seeding Cluster Lokal (SUMITRO Layer 1)**: `core.Feedback` langsung mengekstrak fingerprint (IP, ASN, NS, registrar, TLD, burst window) dan menyiarkan blokir real-time via WebSocket `GET /api/v1/realtime` ke semua perangkat.
3. **Eskalasi Investigasi (Bridge → ARTEX)**: `integration.Bridge.TriggerInvestigation()` mengirim task ke ARTEX (`POST /api/tasks`) untuk menyelidiki domain tersebut secara otonom.
4. **Deep Recon di Sandbox (ARTEX)**:
   - Worker ARTEX berjalan di container terisolasi (`artex/sandbox/`, `artex/egress-guard/`) dengan guardrail scope & approval.
   - Worker memetakan subdomain, mirror domain, redirect chain, IP bersama, dan endpoint pembayaran ke **Asset Graph**.
   - **Traffic Recorder** menyimpan bukti HTTP request/response mentah di `artex/evidence/`.
5. **Umpan Balik ke Blocklist (ARTEX → Bridge → SUMITRO)**:
   - Setiap domain mirror/sibling baru yang ditemukan ARTEX dikirim balik lewat `integration.Bridge.FeedBackToSumitro()` ke `POST /api/v1/fingerprint`.
   - SUMITRO otomatis memblokir domain-domain tersebut **sebelum pernah dikunjungi siapa pun** dan menyebarkannya ke seluruh Chrome Extension dalam hitungan detik.

---

## 4. Kontrak Integrasi & Starter Code

Starter bridge sudah tersedia di [`integration/bridge.go`](../integration/bridge.go) (stdlib-only, tanpa dependency tambahan):

- `ConfigFromEnv()` membaca:
  - `ARTEX_BASE_URL` (default `http://localhost:8787`)
  - `ARTEX_API_TOKEN` (API token dari panel ARTEX)
  - `SUMITRO_BASE_URL` (default `http://localhost:8000/api/v1`)
- `TriggerInvestigation(ctx, InvestigationRequest)` → memanggil `POST /api/tasks` di ARTEX.
- `FeedBackToSumitro(ctx, DiscoveredAsset)` → memanggil `POST /api/v1/fingerprint` di SUMITRO.

---

## 5. Roadmap Implementasi Bertahap untuk Tim

### Fase 1 — Fondasi & Jalan Berdampingan (Minggu 1)
- [ ] Jalankan SUMITRO API (`:8000`) + Chrome Extension (`blocker/`) dan ARTEX (`:8787`) secara paralel.
- [ ] Buat API token di panel ARTEX (`http://localhost:8787`) dan isi `ARTEX_BASE_URL` + `ARTEX_API_TOKEN` di `.env` root.
- [ ] Uji panggilan manual `integration.Bridge.TriggerInvestigation()` dari unit test / script lokal.

### Fase 2 — Otomasi Loop SUMITRO ↔ ARTEX (Minggu 2)
- [ ] Panggil `bridge.TriggerInvestigation()` secara asynchronous (goroutine) di `api/main.go` tepat setelah `layer2.Decide` mengonfirmasi `is_judol == true`.
- [ ] Tambahkan webhook / poller di sisi ARTEX (atau worker skill khusus di `artex/skills/`) untuk memanggil `POST /api/v1/fingerprint` setiap kali Asset Graph menemukan domain mirror baru.
- [ ] Konfigurasi scope & egress guard (`artex/guard/`, `artex/egress-guard/`) agar worker hanya melakukan recon pasif/aman terhadap domain target judol (tanpa aksi destruktif).

### Fase 3 — Penguatan AI, Bukti & Dashboard (Minggu 3+)
- [ ] Arahkan panggilan Vision/LLM SUMITRO melalui `artex/llmpool/` agar mendukung multi-provider rotation & failover otomatis.
- [ ] Integrasikan bukti HTTP dari `artex/evidence/` & `artex/report/` untuk format laporan resmi B2G (Komdigi) dan B2B (ISP/Bank).
- [ ] Tambahkan autentikasi API Key/JWT pada seluruh endpoint `/api/v1/*` SUMITRO sebelum deploy publik.

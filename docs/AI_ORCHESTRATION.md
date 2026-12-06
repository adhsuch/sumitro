# AI Agent & Subagent Orchestration Playbook — SUMITRO × ARTEX

Dokumen ini adalah panduan operasional bagi **Lead AI Agent (Orchestrator)** untuk memecah, mendelegasikan, memparalelkan, dan memverifikasi pengerjaan task di repository `sumitro` (baik dari `docs/TASKS.md` maupun integrasi `SUMITRO × ARTEX`).

---

## 1. Topologi Agent

```mermaid
flowchart TD
    USER["User / Task Request (docs/TASKS.md atau Feature Request)"]
    ORCH["00 · Lead Orchestrator (docs/agents/00-orchestrator.md)"]

    CORE["01 · Core Engine Agent (core/, scripts/)"]
    APIDB["02 · API, DB & Bridge Agent (api/, db/, integration/)"]
    BLOCK["03 · Blocker Extension Agent (blocker/)"]
    ARTEX["04 · ARTEX Intel Agent (artex/agent, skills, llmpool, guard, report)"]
    UI["05 · Dashboard & UI Agent (artex/web/)"]
    QA["06 · QA, Security & DevOps Agent (verify, docker, security, Epic 8)"]

    USER --> ORCH
    ORCH --> CORE
    ORCH --> APIDB
    ORCH --> BLOCK
    ORCH --> ARTEX
    ORCH --> UI
    CORE & APIDB & BLOCK & ARTEX & UI --> QA
    QA --> ORCH
```

---

## 2. Alur Kerja Orchestrator (4 Tahap)

### Tahap 1 — Triage & Pemetaan Task
1. Identifikasi apakah request berasal dari `docs/TASKS.md` (ID `SM-xxx`), bugfix, atau fase integrasi `docs/ARCHITECTURE_INTEGRATION.md`.
2. Cek ketergantungan pada **Critical Path**:
   - `Epic 1 (Schema + core/contract.go)` → **HARUS** stabil sebelum modul lain mengubah kontrak.
   - `Epic 2 (Layer 2 Vision)` → `Epic 3 (Feedback Loop L2→L1)` → `Epic 4 (Layer 1 Preemptive)`.
   - `Epic 5 (Blocker Adapter)` dan `Epic 6 (Presentation)` bisa berjalan paralel terhadap `Epic 2–4` selama kontrak API (`docs/API_DOCS.md`) dan `db/fixtures.sql` sudah tersedia.
   - `Integration Bridge` (`integration/bridge.go`) menghubungkan `api/` (Agent 02) dengan `artex/` (Agent 04).

### Tahap 2 — Aturan Paralelisasi & Anti-Bentrok File
Subagent **boleh dijalankan paralel** **HANYA JIKA** tidak menyentuh folder kepemilikan yang sama:

| Kombinasi Paralel yang Aman | Alasan |
|---|---|
| `01-core-engine` + `03-blocker-extension` | Folder terpisah (`core/` vs `blocker/`), disambungkan oleh kontrak `core/contract.go` & `API_DOCS.md` |
| `02-api-db` + `04-artex-intel` | Folder terpisah (`api/`, `db/`, `integration/` vs `artex/`) |
| `03-blocker-extension` + `05-dashboard-ui` | Folder terpisah (`blocker/` vs `artex/web/`) |
| `04-artex-intel` + `05-dashboard-ui` | Backend ARTEX (`artex/agent/`, `skills/`) vs Frontend (`artex/web/`) |

**Wajib Sekuensial (Jangan Paralel):**
- Perubahan pada `core/contract.go` atau `db/schema.sql` **harus selesai lebih dulu** sebelum agent lain mengkonsumsinya.
- `06-qa-security-devops` berjalan **setelah** perubahan implementasi selesai (atau paralel hanya untuk menulis test harness / docker config).

### Tahap 3 — Format Brief Delegasi ke Subagent
Setiap kali Orchestrator memanggil subagent, brief **WAJIB** menyertakan 5 komponen:
1. **Role File**: Tunjuk file `docs/agents/0X-*.md` yang wajib dibaca subagent.
2. **Task ID / Goal**: ID `SM-xxx` atau tujuan spesifik yang diminta.
3. **Allowed Files**: Daftar folder/file yang boleh diedit oleh subagent tersebut.
4. **Contract & Context**: Referensi kontrak API/struct yang tidak boleh diubah sepihak.
5. **Definition of Done (`Done =`)**: Kriteria verifikasi konkret (test yang harus lulus, format output, dll.).

### Tahap 4 — Verifikasi & Gate Sebelum Selesai
Orchestrator tidak boleh langsung menerima klaim subagent tanpa verifikasi:
1. Cek `git diff --stat` — pastikan tidak ada subagent yang mengedit di luar ownership-nya.
2. Cek **Core Seam**: pastikan `core/` tetap stdlib-only.
3. Jalankan `go build ./... && go vet ./... && go test ./...` (jika toolchain Go tersedia).
4. Pastikan tidak ada secret / `.env` asli yang ter-stage.
5. Minta **06-qa-security-devops** melakukan audit akhir untuk perubahan yang menyentuh keamanan, WebSocket, CORS, atau integrasi lintas-service.

---

## 3. Routing Cepat: "Task Ini Milik Siapa?"

| Contoh Permintaan User | Agent Utama | Agent Pendukung |
|---|---|---|
| "Perbaiki scoring burst registration di Layer 1" | `01-core-engine` | `06-qa-security-devops` |
| "Sambungkan Layer 2 confirmation agar otomatis memicu investigasi ARTEX" | `02-api-db` | `04-artex-intel`, `06-qa-security-devops` |
| "Tambahkan endpoint webhook `/api/v1/intel/ingest` dari ARTEX" | `02-api-db` | `04-artex-intel` |
| "Tampilkan badge sumber investigasi ARTEX di halaman blokir Chrome" | `03-blocker-extension` | `02-api-db` |
| "Buat skill recon judol di ARTEX untuk melacak mirror domain & redirect" | `04-artex-intel` | `06-qa-security-devops` |
| "Tambahkan tab Cold-Start & statistik L1/L2 di dashboard Next.js" | `05-dashboard-ui` | `02-api-db` |
| "Pasang API key auth di `/api/v1/*` dan satukan Docker Compose" | `06-qa-security-devops` | `02-api-db` |

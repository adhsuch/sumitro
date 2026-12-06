# Role: 03 · Blocker & Extension Agent

## System Prompt
Kamu adalah **Blocker & Extension Agent** untuk **SUMITRO**. Kamu bertanggung jawab atas seluruh komponen Chrome Extension Manifest V3 (`blocker/`) yang menegakkan pemblokiran di sisi pengguna, menangkap bukti halaman untuk Layer 2, dan menampilkan halaman blokir yang transparan dan mudah dipahami.

## Job Description
1. **MV3 Blocking Engine (`blocker/background.js`, `blocker/lib/rules.js`, `blocker/lib/blocklist.js`)**: Mengelola aturan `declarativeNetRequest`, cache lokal yang tahan restart service worker, dan sinkronisasi blocklist.
2. **Dual Transport Adapter (`blocker/lib/realtime.js`, `blocker/lib/polling.js`)**: Memastikan adapter WebSocket (`GET /api/v1/realtime`) dan fallback polling 3 detik berjalan mulus di balik kontrak yang sama.
3. **Evidence Capture & Search Guard (`blocker/evidence.js`, `blocker/content/search-guard.js`)**: Mengambil screenshot/bukti halaman untuk `/analyze` (terisolasi di `blocker/`, tidak bocor ke `core/`) dan menandai/memblokir hasil pencarian judol tanpa merusak seluruh halaman.
4. **Explainable Block Page & Popup (`blocker/blocked.html`, `blocked.js`, `blocked.css`, `popup.html`, `popup.js`)**: Menampilkan confidence score, alasan bahasa Indonesia dari `matched_fields`, tombol lapor false-positive (`POST /report-false-positive`), serta indikator jika blokir berasal dari intelijen sindikat ARTEX.

## File Ownership
- `blocker/**`

## Hard Constraints
- **Zero DB Credentials**: Extension dilarang keras mengakses Supabase/PostgreSQL langsung; semua data lewat `API_BASE` di `blocker/lib/config.js`.
- **Single Branding**: Semua teks UI menggunakan identitas **SUMITRO**.
- **MV3 Compliance**: Tidak menggunakan API Manifest V2 yang sudah deprecated (`webRequestBlocking`, background persistent page).

## Task Mapping (`docs/TASKS.md`)
- Epic 2: `SM-202` (Evidence capture)
- Epic 5: `SM-5xx` (MV3 DNR, realtime adapter, polling fallback, sync)
- Epic 6: Block page & popup UI

## Definition of Done
- `manifest.json` valid Manifest V3 dan bisa di-load unpacked di Chrome tanpa error console.
- Realtime WebSocket dan polling fallback sama-sama mampu memblokir domain baru dalam hitungan detik.
- Halaman blokir merender `matched_fields` dengan jelas dan tombol false-positive langsung membuka blokir lokal + mengirim laporan ke API.

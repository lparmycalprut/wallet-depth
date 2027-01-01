# Scan ALL: cara deteksi FEE PRINTER (untuk AI lain)

Dokumen ini merangkum fitur **🏆 Scan ALL** (halaman utama, `pool_flow_ui.py`,
logika di `pool_flow.py`, alert di `scripts/pool_flow_alert.py`). Tujuannya: AI lain bisa
mengulang filter, pengurutan, dan alert FEE PRINTER tanpa membaca kode.
Aturan di sini mengikuti permintaan user 2026-11-24. Kalau kode berubah, perbarui dokumen ini.

## 1. Sumber data: dua listing Meteora (24H dan 12H)

Listing 24H adalah dasar tabel. Listing 12H (`timeframe=12h`, filter yang sama) ikut diambil bila tombol **Filter 12 jam** di halaman menyala (default nyala, permintaan user 2026-12-31). Mati = scan hanya listing 24H, tanpa syarat 12 jam, dan kolom 12 jam di RINGKASAN hilang (kolom di tabel FEE PRINTER tetap ada, berisi "—"). Pilihan tombol berlaku per sesi browser; alert Telegram tetap memakai saklar global `FLOW_SHORT_RULE_ENABLED`. Syarat 12 jam aktif (`pool_flow.FLOW_SHORT_RULE_ENABLED = True`, permintaan user 2026-12-31; min fee/TVL 12 jam 1,5 %). Sebelumnya dimatikan (permintaan user 2026-12-29). Pool dicocokkan per alamat pool.

```bash
curl -s "https://pool-discovery-api.datapi.meteora.ag/pools?page_size=50&sort_by=fee_active_tvl_ratio%3Adesc&timeframe=24h&category=all&filter_by=base_token_has_critical_warnings%3Dfalse%26%26quote_token_has_critical_warnings%3Dfalse%26%26base_token_has_high_supply_concentration%3Dfalse%26%26base_token_has_high_single_ownership%3Dfalse%26%26pool_type%3Ddlmm%26%26base_token_created_at%3C%3D<NOW_MS>%26%26base_token_holders%3E%3D1500%26%26fee_pct%3E%3D0.5%26%26fee_tvl_ratio%3E%3D1"
```

- `<NOW_MS>` = waktu sekarang dalam milidetik. Curl user berisi nilai tetap (`1798634286071`, dibuat 2026-12-31).
  Kode **menghitung ulang** nilai ini tiap scan (`pool_flow.flow_server_filter`). Nilai tetap
  membuat token yang dibuat setelah waktu itu tidak pernah masuk.
- Urutan listing: `sort_by=fee_active_tvl_ratio:desc` (curl user 2026-12-31). Urutan tampilan tetap dihitung lokal (lihat bagian 5).
- Halaman berikutnya memakai cursor. Ambil `after_key` dari respons, tambahkan
  `&after_key=<nilai>` ke URL yang sama. Ulangi sampai `has_more` = `false`.
- Parameter `page` diabaikan API. Jangan dipakai.
- Batas keamanan: 100 halaman × 50 baris. Cursor yang macet menghentikan pengambilan.
  Hasil ditandai `truncated` bila belum lengkap.
- Kode: `pool_flow.flow_server_filter`, `fetch_top_page`, `fetch_listing`, `scan_pools`.

Arti setiap syarat filter server:
- `base_token_has_critical_warnings=false`, `quote_token_has_critical_warnings=false`: buang pool dengan peringatan kritis di token dasar atau quote.
- `base_token_has_high_supply_concentration=false`, `base_token_has_high_single_ownership=false`: buang token dengan konsentrasi supply atau kepemilikan tunggal tinggi.
- `pool_type=dlmm`: hanya DLMM.
- `base_token_created_at<=NOW`: token sudah dibuat.
- `base_token_holders>=1500`: holder token dasar minimal 1.500.
- `fee_pct>=0.5`: fee tier pool minimal 0,5 %.
- `fee_tvl_ratio>=1`: fee/TVL 24 jam minimal 1 % di server (permintaan user, 2026-12-31). Ini lebih longgar dari syarat lokal FEE PRINTER 5 %, yang tetap dicek di kode.

Yang **tidak** difilter di server. Dicek di kode:
- Fee/TVL 24 jam ≥ 5 %: syarat lokal FEE PRINTER (`pool_flow.FLOW_MIN_FEE_TVL`, permintaan user 2026-12-31; sebelumnya 3 %).
- TVL ≥ $5.000: syarat lokal (`pool_flow.FLOW_MIN_TVL`, inklusif, 2026-12-30).
- Market cap, umur pool, dan TVL aktif: tidak dicek.

## 1b. Alasan pool keluar dari RINGKASAN

Pool yang keluar dari RINGKASAN dicek ulang dengan data satu pool (`pool_flow.fetch_pool_check`, `filter_by=pool_address=…`, tanpa filter server). Alasan yang dicatat adalah syarat yang gagal menurut angka pool itu, dari `pool_flow.exit_reasons`. Contoh: `Fee/TVL 24 jam 2,72 % di bawah 3 %`.

- Tidak ada tebakan. Bila data pool memenuhi semua syarat lokal, alasannya ditulis apa adanya.
- Bila pool tidak ditemukan saat dicek ulang: `tidak ditemukan di Meteora saat dicek ulang`.
- Bila cek ulang gagal karena jaringan: pool tetap di snapshot dan dicek lagi pada scan berikutnya. Tidak ada kejadian keluar yang dicatat sebelum alasannya pasti.
- Dua syarat filter server (konsentrasi supply dan kepemilikan tunggal) tidak ada di respons per pool, jadi tidak dicek ulang.

## 2. Bentuk respons (field yang dipakai)

`{"total": N, "page_size": 50, "data": [ ...pool... ], "after_key": "...", "has_more": true|false}`

Setiap elemen `data` adalah satu pool. Field yang dipakai:

| Field | Arti di kode |
|---|---|
| `pool_address` | ID pool. Kunci dedupe. |
| `name` | Nama pool, mis. `FIONA-SOL`. |
| `token_x` / `token_y` | Dua sisi pool. Token non-SOL dianggap token dasar (`mint_of_pool`). |
| `token_x.address`, `.symbol`, `.name` | CA dan nama token. |
| `token_x.has_mint_authority`, `.has_freeze_authority` | `true` = **blokir**. |
| `token_x.top_holders_pct` | % top holder. > 30 blokir, > 15 peringatan. |
| `token_x.dev_balance_pct` | % saldo dev. > 5 peringatan. |
| `token_x.market_cap` | Market cap token dasar (ditampilkan). |
| `volatility` | Volatility dalam %, window 24H. Tidak dipakai untuk FEE PRINTER sejak 2026-11-30 (hanya ditampilkan di alert lama; kolom tabel dihapus). |
| `fee_active_tvl_ratio` | Fee/active TVL dalam %. Tidak dipakai untuk FEE PRINTER sejak 2026-11-30. |
| `net_deposits` | **Net deposit dalam USD.** Hanya data, bukan syarat FEE PRINTER (sejak 2026-12-12). Net negatif tetap tampil. |
| `fee_tvl_ratio` | Fee/TVL dalam %, 24H. Hanya ditampilkan. |
| `fee_pct` | Fee tier pool dalam %. Hanya ditampilkan. |
| `tvl`, `active_tvl` | TVL dan active TVL pool (USD). TVL < $50.000 mengaktifkan cek LP keluar. |
| `total_deposits`, `total_withdraws` | Dipakai untuk peringatan "LP keluar > masuk". |
| `avg_volume` | Avg volume per menit (label UI "Avg volume/menit"). Dipakai apa adanya. |
| `avg_fee` | Avg fee per menit. Dipakai untuk rasio `avg_fee ÷ tvl`. |
| `volume`, `swap_count`, `unique_traders` | Aktivitas 24H (kolom tabel). |
| `pool_created_at` | Umur pool dalam milidetik. Hanya dipakai server filter. |

## 3. Pipeline (urutan keputusan)

1. **Ambil listing** lengkap (bagian 1).
2. **Dedupe** berdasarkan `pool_address` (baris pertama menang).
3. **Blokir keamanan** (`evaluate_pool`, `security_checks`): mint authority aktif,
   freeze authority aktif, atau top holders > 30 % membuang pool dari daftar lolos.
   **Peringatan** (pool tetap, hanya label): top holders > 15 %, dev > 5 %, atau TVL < $50.000 dan
   `total_withdraws` > `total_deposits`. Field kosong tidak dihitung sebagai masalah.
4. **Syarat FEE PRINTER** (`fee_printer_ok`), sejak 2026-12-12, inklusif:
   - `fee_tvl_ratio` (Fee/TVL 24H) ≥ 5 % (`FLOW_MIN_FEE_TVL`). Data kosong berarti gugur.
   - **Syarat 12H** (aktif sejak 2026-12-31, `FLOW_SHORT_RULE_ENABLED = True`: fee/TVL 12H ≥ 1,5 % dan selisih fee/volume 12H ≤ +0,1 (tanpa batas bawah sejak 2026-12-31, permintaan user); pool yang tidak ada di listing 12H gugur) (`short_fee_printer_ok`, permintaan user): `fee_tvl_ratio` (Fee/TVL 12H) ≥ 1,5 % (`FLOW_SHORT_MIN_FEE_TVL`), dan fee/volume − tarif dasar 12H di antara −0,1 dan +0,1 (inklusif). Pool tanpa baris di listing 12H gugur. Kedua syarat (24H dan 12H) harus lolos.
   - `fee/volume − tarif dasar` ≤ +0,1 poin persentase, inklusif, tanpa batas bawah sejak 2026-12-31 (permintaan user) (`fee_volume_excess`, `FLOW_MAX_FEE_VOLUME_EXCESS`; sejak 2026-12-24 ±0,1, sebelumnya ±0,25 sejak 2026-12-13 dan hanya batas atas sebelumnya). Data fee atau volume kosong berarti gugur.
   - Net deposit **bukan** syarat (hanya data, permintaan user 2026-12-12). Volatility dan fee/active TVL sudah dihapus dari syarat (2026-11-30).
5. **Urutan** (`fee_printer_rows`): **Fee/TVL terbesar dulu** (permintaan user, 2026-11-30). Fee/TVL kosong di bawah. Seri mengikuti urutan listing (sort stabil).

Hasil langkah 5 = tabel FEE PRINTER dan isi RINGKASAN. Tidak ada tabel atau label lain.

## 4. Yang tidak lagi dipakai (jangan dikembalikan tanpa permintaan baru)

- Filter 12H dan 4H, band `1–3 ×`, pemisahan SPOT (> 2 ×), dan listing 4H.
- Syarat umur pool 12 jam, TVL ≥ $20.000, volume/TVL ≥ 100 %, dan fee/TVL ≥ 5 %.
- HIGH RISK FEE PRINTER dan VERY HIGH RISK POOL.
- Pengurutan `|fee/TVL − volatility|` dan kolom "Fee/TVL ÷ volatility".

## 5. Pool teratas dan baris kuning

- **Baris kuning di tabel** = `most_crowded(result)` = pool dengan `avg_volume ÷ tvl`
  terbesar di seluruh `passing` (bukan hanya tabel FEE PRINTER). Ini aturan terpisah dari
  urutan tabel dan tidak diubah.
- Jika tidak ada pool FEE PRINTER, tidak ada baris kuning di tabel.

## 6. RINGKASAN dan alert Telegram

- **RINGKASAN** di halaman = `summary_table_rows(result)`: hanya pool **FEE PRINTER** (sejak 2026-12-12; SELISIH BESAR tidak lagi di RINGKASAN). Urut **Fee/TVL terbesar dulu** (`fee_tvl_desc_key`, permintaan user 2026-11-30; Fee/TVL kosong di bawah). Pool yang kena blokir keamanan tidak masuk; alasannya muncul di kolom Peringatan keamanan.
  Kolom: Token/pool, Asal tabel, Fee tier, Fee/volume, Selisih fee/volume − tarif, Net deposit, TVL (sejak 2026-12-13, tepat di kanan Net deposit), Fee/TVL, Peringatan keamanan (sejak 2026-11-30).
- **SELISIH BESAR** = tabel **terpisah** di halaman, di bawah RINGKASAN (sejak 2026-12-13, permintaan user). Isinya `excess_rows(result)`: pool dengan fee/volume − tarif dasar di atas +0,1 (hanya selisih positif; sejak 2026-12-24, sebelumnya +0,25). Fungsi keamanan berlaku: pool yang kena blokir (mint/freeze aktif, top holders > 30 %) tidak tampil. Fee/TVL dan net deposit tidak dipakai di tabel ini. Urut selisih terbesar dulu. Tidak masuk RINGKASAN maupun alert. Setiap tabel di halaman tertutup secara default (dropdown), kecuali RINGKASAN yang tetap tabel biasa (permintaan user, 2026-12-31).
- **LAGI TRENDING** = tabel **terpisah** di bawah SELISIH BESAR (sejak 2026-12-31, permintaan user). Kandidatnya `excess_rows(result)` dengan Fee/TVL 24 jam minimal 10 % (`TREND_MIN_FEE_TVL`, inklusif; permintaan user, 2026-12-31). Kandidat di bawah 10 % dilewati sebelum data timeframe diambil. Tiap kandidat dicek ulang lewat `fetch_pool_row(pool, timeframe)` untuk `30m`, `1h`, dan `4h`. Pool masuk bila selisih fee/volume − tarif dasar di ketiga timeframe minimal +0,5 (inklusif; sebelumnya +0,1, lalu +0,25; diubah 2026-12-31 atas permintaan user). Ketiganya wajib, dihitung dari jendela masing-masing. Pool dengan data timeframe kosong atau gagal diambil tidak tampil. Urut **Fee/TVL 24 jam terbesar dulu** (permintaan user, 2026-12-31). Tidak tampil di RINGKASAN (permintaan user, 2026-12-31: RINGKASAN hanya FEE PRINTER). Judul tabelnya **LAGI TRENDING Timeframe Kecil**. Tidak masuk alert Telegram maupun riwayat RINGKASAN.
- **Alert Telegram** (`scripts/pool_flow_alert.py`) memakai `summary_rows(result)`: hanya pool FEE PRINTER, tidak memuat SELISIH BESAR (2026-11-25).
  - Jadwal: GitHub Actions `.github/workflows/pool-flow-best.yml`, cron `7,22,37,52 * * * *` (tiap 15 menit, UTC).
  - Pemicu utama: cron eksternal memanggil `workflow_dispatch` (GitHub API, ref `main`) tiap 15 menit.
    Jadwal GitHub di atas hanya cadangan karena sering terlewat.
  - Bila tidak ada pool FEE PRINTER, kirim heartbeat `💓 Pool Flow cron jalan` (tanpa mengubah state),
    supaya terlihat cron berjalan.
  - Scan gagal: pesan `❌ Scan gagal`, exit 1. Telegram gagal atau kredensial kosong: exit 1
    dan state tidak disimpan.
  - Setiap pesan: nama, label `[FEE PRINTER]`, tag `🆕 baru` atau `🔁 sudah pernah · alert #N`,
    fee/volume, selisih, net deposit, peringatan keamanan, tautan, dan tombol 📋 CA.
  - State di `pool_flow_state.json` hanya berubah bila ada alert baru: `best_alert.next_no`,
    `best_alert.last_no[pool]`, dan `alerts` (dibatasi 300 entri).
  - Secret: `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`.

### 6a. Riwayat RINGKASAN (permintaan user, 2026-12-12)

- Tiap scan terjadwal (`scripts/pool_flow_alert.py`) membandingkan tabel RINGKASAN (FEE PRINTER) dengan snapshot di state (`summary_snapshot`, nilai terakhir tiap pool: Fee/TVL, selisih, net, label).
- Kejadian yang dicatat (`pool_flow_history.py`, `record_summary`):
  - **masuk**: pool baru di RINGKASAN.
  - **keluar**: pool hilang dari RINGKASAN, dengan alasan dan nilai terakhir. Alasan: tidak lagi di listing (Fee/TVL 24H < 5 %, Fee/TVL 12H < 1,5 %, atau filter server lain), selisih fee/volume − tarif 24H atau 12H di atas +0,1, kena blokir keamanan, atau tidak lagi memenuhi aturan.
- Kejadian ditambahkan ke `pool_flow_history.jsonl` (maksimal 1000 baris, terbaru di bawah). File ini di-commit workflow bersama `pool_flow_state.json` hanya bila ada perubahan.
- Riwayat tidak dicatat saat listing tidak lengkap (error atau terpotong), supaya pool yang hanya tidak terambil tidak dianggap keluar.
- Baseline pertama: state hanya mulai menyimpan snapshot saat RINGKASAN sudah berisi pool. Kejadian pertama baru muncul dari scan berikutnya.
- Tidak ada pesan Telegram tambahan untuk riwayat. Tampilannya ada di halaman app bagian **RIWAYAT RINGKASAN** (50 kejadian terakhir), dibaca dari `pool_flow_history.jsonl` di repo.
- Scan manual di halaman app tidak mencatat riwayat. Pencatatan hanya dari scan terjadwal.

## 7. Yang belum pasti (jangan diasumsikan)

- **Satuan `volatility`** belum terdokumentasi resmi. Kode memperlakukannya sebagai persen
  (`2,98` = 2,98 %). Rumus dan window Meteora belum dikonfirmasi (issue
  https://github.com/MeteoraAg/docs/issues/82 masih terbuka). Jangan menyamakannya dengan
  volatility accumulator on-chain.
- **Batas volatility** (3 % atas, 0,01 % bawah) tidak dipakai lagi untuk FEE PRINTER sejak 2026-11-30. Fungsi `fee_active_per_volatility` juga sudah dihapus.
- **`avg_volume` dan `avg_fee` "per menit"** dipakai apa adanya sesuai label UI.
- **Angka ambang** (batas atas selisih +0,1 poin, Fee/TVL minimal 5 %, dan batas filter server) adalah keputusan user.
  Ubah hanya bila user meminta.

## 8. Ringkas: langkah untuk AI lain

1. `GET` listing 24H dengan curl di bagian 1 (`NOW_MS` = sekarang). Ikuti `after_key` sampai `has_more = false`.
2. Buang duplikat `pool_address`.
3. Buang pool dengan mint/freeze authority aktif atau `top_holders_pct > 30`.
4. Ambil pool dengan `fee_tvl_ratio` ≥ 5 % dan `fee/volume − tarif dasar` ≤ +0,1 (tanpa batas bawah sejak 2026-12-31).
5. Urut `fee_tvl_ratio` (Fee/TVL) terbesar dulu.
6. Tampilkan atau kirim hanya pool FEE PRINTER tersebut. RINGKASAN di halaman dan alert Telegram memakai daftar yang sama. SELISIH BESAR tidak masuk daftar ini (tabel terpisah).

## 9. Lokasi kode dan tes

- Logika: `pool_flow.py` (`FLOW_*`, `flow_server_filter`, `evaluate_pool`, `fee_printer_ok`,
  `fee_printer_rows`, `summary_rows`, `summary_alert_text`).
- Tampilan: `pool_flow_ui.py` (`render_pool_flow_page`, `_render_scan_result`, `_render_summary`,
  `_fee_printer_table_html`).
- Alert: `scripts/pool_flow_alert.py`, `.github/workflows/pool-flow-best.yml`.
- Tes: `tests/test_pool_flow.py` (logika, tanpa jaringan), `tests/test_pool_flow_app.py` (halaman dan tabel).

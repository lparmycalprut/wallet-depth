# Kegiatan

## Riwayat scan manual juga satu pool per koin (2027-01-02, permintaan user: "ya")

- Tabel pool per scan di RIWAYAT SCAN MANUAL dan kolom FEE PRINTER (termasuk hitungan di pilihan scan) hanya menampilkan satu pool per koin, Fee/TVL 24 jam tertinggi. Caption menyebut jumlah pool yang disembunyikan.
- Entri pool baru menyimpan `mint` (field tambahan di `pool_flow_scan_log.jsonl`). Catatan lama tanpa `mint` tampil utuh, tidak disaring.
- Data tersimpan tidak dihapus atau diubah. Ini hanya penyaringan tampilan.
- Tes: `RiwayatSatuPoolPerKoinTest` (`tests/test_pool_flow_scan_log.py`).

## Satu pool per koin di tabel hasil scan (2026-12-31, permintaan user)

- Permintaan: jika hasil scan memuat beberapa pool dengan koin yang sama, hanya tampilkan yang Fee/TVL tertinggi.
- `pool_flow.best_per_token`: kunci koin = mint token dasar (`mint`), bukan simbol. Pilih Fee/TVL 24 jam tertinggi, seri ke yang lebih dulu. Urutan asal dipertahankan. Baris tanpa mint tidak disaring.
- Diterapkan per tabel di halaman: RINGKASAN, FEE PRINTER, SELISIH BESAR, dan LAGI TRENDING. Hitungan di judul expander ikut.
- Tidak berubah: alert Telegram, riwayat RINGKASAN, catatan scan manual, dan hasil scan (`passing`). Ini hanya penyaringan tampilan.
- Tes: `BestPerTokenTest` (`tests/test_pool_flow.py`) dan `test_satu_pool_per_koin_fee_tvl_tertinggi` (`tests/test_pool_flow_app.py`).

## Tombol Filter 12 jam di Scan ALL (2026-12-31, permintaan user)

- Permintaan: tombol on/off untuk filter 12 jam. Mati = scan hanya fokus listing 24 jam.
- UI: `st.toggle` "Filter 12 jam" di kartu Scan ALL (default = saklar global, nyala). Disimpan di `st.session_state` per sesi browser.
- `pool_flow.scan_pools(short_rule=...)`: mati → listing 12 jam tidak diambil. Hasil membawa `short_rule`, dan tiap pool `item["short_rule"]`. `short_rule_of(item)` membaca flag itu; tanpa flag (alert terjadwal, tes lama) dipakai saklar global.
- Syarat 12 jam (`fee_printer_rows`, `short_fail_reasons`) mengikuti flag scan. RINGKASAN dan caption menyesuaikan. Kolom 12 jam RINGKASAN hilang bila mati. Kolom 12 jam di FEE PRINTER tetap (permintaan sebelumnya) dan berisi "—".
- Alert Telegram dan riwayat terjadwal tidak terpengaruh tombol. Mereka tetap memakai `FLOW_SHORT_RULE_ENABLED`.
- Tes: `FilterDuaBelasJamTest` (`tests/test_pool_flow.py`), `test_toggle_*` (`tests/test_pool_flow_app.py`).

## FEE PRINTER: fee/TVL 12 jam minimal 1,5 % (2026-12-31, permintaan user)

- Permintaan: ganti syarat fee/TVL 12 jam FEE PRINTER menjadi minimal 1,5 %.
- `pool_flow.FLOW_SHORT_MIN_FEE_TVL` 2,5 → 1,5 (inklusif). Dipakai `short_fee_printer_ok`, `short_reasons_from` (alasan gugur dan keluar), dan caption UI.
- Filter server 12 jam tidak berubah (`FLOW_SERVER_MIN_FEE_TVL` 1 %), jadi ambang 1,5 % tetap di atas batas server.
- Dokumen (`AGENTS.md`, `docs/pool_flow_scan.md`) dan tes diperbarui. Tes batas: 1,5 lolos, 1,49 gugur.
- Pytest penuh 852 lolos.

## Alasan gugur lengkap di riwayat scan manual (2026-12-31, permintaan user)

- Masalah: di RIWAYAT SCAN MANUAL banyak pool tidak lolos FEE PRINTER tetapi kolom "Alasan gugur" kosong ("—"). Penyebabnya: `evaluate_pool` hanya mengisi `reasons` untuk keamanan, TVL, dan data kosong. Syarat Fee/TVL 24 jam dan selisih fee/volume hanya ada di `exit_reasons`, jadi tidak tercatat saat scan.
- `pool_flow.fee_printer_24h_reasons`: satu sumber untuk alasan 24 jam. Dipakai `exit_reasons` (alasan keluar RINGKASAN) dan `pool_flow_scan_log` (riwayat scan manual). Teks alasan sama seperti sebelumnya.
- `short_reasons_from`: selisih 12 jam kosong sekarang punya alasan (`fee/volume 12 jam atau tarif dasar 12 jam kosong`), sebelumnya pool gugur tanpa alasan.
- Tes: `AlasanGugurTest` di `tests/test_pool_flow_scan_log.py`. Tes utama memastikan setiap pool yang tidak masuk FEE PRINTER punya minimal satu alasan, dengan 12 jam aktif dan mati.
- Tidak mengubah `passes`, RINGKASAN, alert, atau urutan.

## FEE PRINTER: tanpa batas bawah selisih fee/volume, hanya ≤ +0,1 (2026-12-31, permintaan user)

- Permintaan: FEE PRINTER tidak lagi dibatasi band minus. Yang penting selisih fee/volume − tarif dasar di bawah 0,1.
- `pool_flow.FLOW_MIN_FEE_VOLUME_EXCESS` (−0,1) dihapus. `fee_printer_ok` dan `short_fee_printer_ok` memakai `excess <= FLOW_MAX_FEE_VOLUME_EXCESS` (+0,1, inklusif). Berlaku untuk 24 jam dan 12 jam.
- Alasan gugur (`exit_reasons`, `short_reasons_from`) hanya menyebut batas atas. SELISIH BESAR dan LAGI TRENDING tidak berubah (keduanya memakai batas atas yang sama).
- Tafsir yang dipakai: "di bawah 0,1" dibaca inklusif (≤ +0,1), sama dengan batas inklusif sebelumnya. Belum dikonfirmasi user.
- Teks UI (caption Scan ALL, caption FEE PRINTER, tabel) dan dokumen diperbarui.
- Tes: `FeePrinterRuleTest`, `FeeVolumeExcessRuleTest`, `FeePrinter12hTest`, tes keluar di `test_pool_flow_history`, dan caption di `test_pool_flow_app`.

## Riwayat scan manual mencatat syarat 12 jam (2026-12-31, permintaan user)

- Permintaan: pool yang tidak masuk FEE PRINTER (contoh Max) tidak punya keterangan di riwayat. Alasan 12 jam harus tercatat.
- `pool_flow.short_reasons_from` dan `short_fail_reasons`: alasan 12 jam (tidak ada di listing 12 jam, Fee/TVL 12 jam < 2,5 %, selisih 12 jam di luar ±0,1). Dipakai `exit_reasons` juga, hasilnya sama. Tidak masuk `reasons`, jadi `passes`, RINGKASAN, dan alert tidak berubah.
- Listing 12 jam yang gagal diambil ditulis sebagai `listing 12 jam belum lengkap`, bukan `tidak ada di listing`.
- `pool_flow_scan_log`: `short_listed` dan `short_reasons` per pool. Tabel RIWAYAT SCAN MANUAL menambah kolom `Fee/TVL 12 jam` dan `Selisih fee/volume 12 jam`. Alasan gugur memuat alasan 12 jam.
- Catatan lama tidak punya `short_reasons` dan tampil `—`. Data live tidak bisa diambil dari sandbox, jadi alasan Max hanya bisa dilihat dari scan baru.
- Tes: `ShortReasonLogTest` di `tests/test_pool_flow_scan_log.py`.

## Keterangan hasil scan dipindah ke paling bawah (2026-12-31, permintaan user)

- Permintaan: detail hasil scan (`Listing N baris · pool dievaluasi … · ditampilkan … · dicatat …`, dan keterangan "Geser tabel ke kanan … Baris kuning = pool teratas") diletakkan paling bawah.
- `pool_flow_ui._render_scan_result` kini memanggil `_render_scan_details` setelah tabel FEE PRINTER. Peringatan "Listing belum lengkap" tetap di atas, karena itu peringatan.
- Tes: `test_keterangan_hasil_scan_di_paling_bawah` di `tests/test_pool_flow_app.py`.

## FEE PRINTER: syarat 12 jam aktif, fee/TVL 12 jam ≥ 2,5 %, urut 24 jam lalu 12 jam (2026-12-31, permintaan user)

- Permintaan: tambah rule FEE PRINTER. Fee/TVL 12 jam minimal 2,5 %. Selisih fee/volume 12 jam dalam ±0,1. Urut Fee/TVL 24 jam terbesar dulu, lalu 12 jam, karena tujuannya mencari pool terbaik.
- `FLOW_SHORT_RULE_ENABLED = True` (sebelumnya False sejak 2026-12-29). `FLOW_SHORT_MIN_FEE_TVL` 1,5 → 2,5 (inklusif). Band 12 jam ±0,1 sudah sama dengan band 24 jam.
- Urutan: `pool_flow.fee_printer_sort_key`, dipakai `fee_printer_rows` untuk tabel FEE PRINTER dan RINGKASAN. Pemutus seri: Fee/TVL 12 jam.
- Akibat: pool yang tidak ada di listing 12 jam gugur. Alert Telegram, riwayat, dan RINGKASAN ikut berubah. Kolom 12 jam di RINGKASAN ikut tampil.
- Tafsir yang belum dikonfirmasi user: "24H dan 12H terbesar dulu" dibaca bertingkat (24 jam dulu, 12 jam sebagai pemutus seri), bukan dijumlahkan.
- Tes: `FeePrinterSortOrderTest` di `tests/test_pool_flow.py`. Tes lama yang tidak menguji 12 jam diberi saklar mati secara eksplisit. Pytest penuh 838 lolos.

## Tabel FEE PRINTER: kolom 12 jam sebagai info (2026-12-31, permintaan user)

- Tabel FEE PRINTER menampilkan dua kolom: `Fee/TVL 12 jam` dan `Selisih fee/vol 12 jam` (selisih fee/volume 12 jam − tarif dasar). Ditampilkan selalu, sebagai info.
- Kolom ini tidak menyaring pool. Aturan 12 jam tetap dimatikan (`FLOW_SHORT_RULE_ENABLED = False`).
- Data 12 jam berasal dari listing 12 jam yang sudah diambil saat scan. Pool yang tidak ada di listing 12 jam tampil `—`.
- RINGKASAN tidak berubah: kolom 12 jam di sana tetap mengikuti saklar.
- Tes: `FeePrinterShortInfoTest` di `tests/test_pool_flow_app.py`. Pytest penuh 835 lolos.

## RINGKASAN tidak dibuat dropdown (2026-12-31, permintaan user)

- RINGKASAN kembali menjadi tabel biasa dengan judul `RINGKASAN`, tidak di dalam expander. Dikecualikan dari aturan dropdown tertutup di entri sebelumnya.
- Semua tabel lain (SELISIH BESAR 24H, LAGI TRENDING Timeframe Kecil, FEE PRINTER, RIWAYAT RINGKASAN, RIWAYAT SCAN MANUAL) tetap dropdown tertutup.
- Tes: `test_semua_tabel_tertutup_saat_dimuat` dan `test_ringkasan_di_atas_tabel_dan_hanya_fee_printer` di `tests/test_pool_flow_app.py` disesuaikan.

## Tabel dropdown tertutup, judul baru, LAGI TRENDING keluar dari RINGKASAN (2026-12-31, permintaan user)

- RINGKASAN: LAGI TRENDING dihapus dari tampilan. Hanya FEE PRINTER. `pool_flow.summary_display_rows` dan `TREND_LABEL` dihapus, serta badge dan tes terkait.
- Judul tabel SELISIH BESAR di halaman menjadi **SELISIH BESAR 24H** (label expander).
- Judul tabel LAGI TRENDING di halaman menjadi **LAGI TRENDING Timeframe Kecil** (label expander).
- Semua tabel di halaman dibungkus `st.expander(..., expanded=False)`: RINGKASAN, SELISIH BESAR 24H, LAGI TRENDING Timeframe Kecil, FEE PRINTER, RIWAYAT RINGKASAN, dan RIWAYAT SCAN MANUAL. FEE PRINTER kembali tertutup, membatalkan `expanded=True` dari 2026-12-31 sebelumnya.
- Tes: `test_semua_tabel_tertutup_saat_dimuat`, `test_lagi_trending_judul_timeframe_kecil`, dan `test_judul_selisih_besar_terpisah_setelah_ringkasan` di `tests/test_pool_flow_app.py` diubah ke label expander. `SummaryDisplayTest` dihapus.

## LAGI TRENDING: selisih minimal +0,5 (2026-12-31, permintaan user)

- Permintaan: rubah selisih minimal LAGI TRENDING menjadi +0.5.
- `pool_flow.TREND_MIN_EXCESS` 0,25 → 0,5, inklusif (`>=`). Berlaku di ketiga timeframe 30 menit, 1 jam, 4 jam (AND).
- Tidak berubah: Fee/TVL 24 jam minimal 10 % (`TREND_MIN_FEE_TVL`), urutan Fee/TVL terbesar dulu, dan FEE PRINTER / SELISIH BESAR.
- Teks caption dan pesan kosong di `pool_flow_ui.py` diperbarui. Tes `tests/test_pool_flow_trending.py` menyesuaikan nilai contoh dan batas tepat 0,5.

## FEE PRINTER: Fee/TVL minimal 5 % dan tabel terbuka (2026-12-31, permintaan user)

- Permintaan: tampilkan tabel FEE PRINTER di app juga (dibuka secara default), dan ubah minimal Fee/TVL menjadi 5 %.
- `pool_flow.FLOW_MIN_FEE_TVL` 3 → 5 (inklusif). Ini syarat lokal FEE PRINTER, dipakai juga di alert Telegram dan riwayat RINGKASAN. Filter server tetap `fee_tvl_ratio>=1`.
- LAGI TRENDING tidak berubah: tetap Fee/TVL 24 jam minimal 10 % (`TREND_MIN_FEE_TVL`).
- Expander FEE PRINTER di `pool_flow_ui.py` sekarang `expanded=True` (sebelumnya tertutup, aturan 2026-12-13 dan 2026-12-24).
- Teks caption dan judul tabel FEE PRINTER memakai `pf.FLOW_MIN_FEE_TVL`, tidak lagi tertulis tetap 3 %.
- Pool dengan Fee/TVL 3–5 % keluar dari RINGKASAN dan tercatat di riwayat dengan alasan `Fee/TVL 24 jam … di bawah 5 %`.
- Tes yang disesuaikan: `FeeTvlMinimumRuleTest`, `AppMainTest.test_caption_dan_aturan_24h`, tes riwayat alasan keluar.

## LAGI TRENDING: filter Fee/TVL minimal 10 % (2026-12-31, permintaan user)

- Permintaan: tambahkan filter untuk lagi trending, minimal Fee/TVL 10 %.
- `pool_flow.TREND_MIN_FEE_TVL = 10.0`, inklusif. Dibaca dari Fee/TVL 24 jam pool (kolom Fee/TVL di tabel), dicek di `attach_trending` sebelum data 30m/1h/4h diambil, jadi tidak menambah permintaan API untuk pool yang gugur.
- Berlaku hanya untuk LAGI TRENDING (tabel halaman dan tampilan di RINGKASAN). FEE PRINTER, SELISIH BESAR, dan alert tidak berubah.
- Pool dengan Fee/TVL kosong ikut gugur. Pool yang gugur di sini tidak dihitung sebagai data tidak lengkap.
- Tes: `TrendingFeeTvlTest` di `tests/test_pool_flow_trending.py`. Urutan tes `Fee/TVL` diubah karena pool B (Fee/TVL 5 %) kini gugur.

## LAGI TRENDING tampil di RINGKASAN halaman (2026-12-31, permintaan user)

- Permintaan: hasil LAGI TRENDING ditampilkan juga di RINGKASAN, dengan label LAGI TRENDING.
- `pool_flow.summary_display_rows`: FEE PRINTER dulu, lalu LAGI TRENDING (urut Fee/TVL). Tanpa duplikat. Dipakai `_render_summary`.
- Badge LAGI TRENDING oranye (`_SUMMARY_BADGE`). Caption RINGKASAN menyebut LAGI TRENDING.
- Tidak berubah: alert Telegram (`summary_rows`) dan riwayat RINGKASAN (`summary_table_rows`) tetap FEE PRINTER saja. Alasannya: LAGI TRENDING hanya dihitung saat SCAN ALL manual. Kalau ikut riwayat, pool bisa tercatat keluar secara keliru saat alert terjadwal berjalan.
- Pertanyaan terbuka: apakah alert Telegram juga perlu memuat LAGI TRENDING? Belum dikonfirmasi user.
- Tes: `SummaryDisplayTest` di `tests/test_pool_flow_trending.py`.

## Tabel LAGI TRENDING di timeframe kecil (2026-12-31, permintaan user)

- Permintaan: tabel baru "lagi trending" di bawah SELISIH BESAR, untuk timeframe kecil: 30 menit, 1 jam, dan 4 jam. Selisih fee/volume harus positif dan lebih dari 0,1.
- Kandidat = pool di SELISIH BESAR (`excess_rows`). Tiap kandidat dicek ulang lewat `fetch_pool_row(pool, timeframe)` dengan `timeframe=30m`, `1h`, dan `4h`. Fee dan volume dihitung dari jendela masing-masing, lalu selisih = fee/volume − tarif dasar.
- Pool masuk bila selisihnya di ketiga timeframe minimal +0,5 (ketiganya wajib, batas tanpa batas atas). Ambang awalnya +0,1 (ketat); diubah ke +0,25 inklusif atas permintaan user (2026-12-31). Syarat lain sama dengan SELISIH BESAR (TVL, fee/TVL, keamanan, filter server).
- Asumsi yang belum dikonfirmasi user: "dalam keadaan +" = selisih positif; ketiga timeframe wajib (AND); selisih per jendela.
- Pool yang data 30m/1h/4h-nya kosong atau gagal diambil tidak ditampilkan dan dihitung di catatan peringatan. Tabel ini tidak masuk alert Telegram. (Sempat tampil di RINGKASAN halaman 2026-12-31, lalu dibatalkan hari itu juga; lihat entri paling atas.)
- `pool_flow.py`: `TREND_TIMEFRAMES`, `TREND_MIN_EXCESS`, `timeframe_excess`, `attach_trending`. `pool_flow_ui.py`: `_trending_table_html`, `_render_trending`. `manual_scan()` memanggil `attach_trending`.
- Tes: `tests/test_pool_flow_trending.py` (offline).
- Urutan tabel: Fee/TVL 24 jam terbesar dulu (`fee_tvl_desc_key`), permintaan user 2026-12-31. Sebelumnya urut selisih terkecil di antara ketiga timeframe.

## Fee/TVL minimal 1 % di filter server (2026-12-31, permintaan user)

- Permintaan: "kita tambahkan fee/tvl minimal 1% untuk scan dari server".
- `pool_flow.FLOW_SERVER_MIN_FEE_TVL` = 1, ditambahkan sebagai `&&fee_tvl_ratio>=1` di `flow_server_filter`. Berlaku untuk listing 24 jam dan 12 jam.
- Syarat lokal tidak berubah: FEE PRINTER tetap fee/TVL 24 jam ≥ 3 % (`FLOW_MIN_FEE_TVL`). Pool dengan fee/TVL 1–3 % sekarang sampai ke kode dan gugur di sana, dengan alasan `Fee/TVL 24 jam … di bawah 3 %`.
- Tes `CURL_USER_FILTER` dan tes listing diperbarui. Pytest 811 lolos.

## Filter server baru dari curl user, alasan keluar dicek ulang (2026-12-31, permintaan user)

- Curl baru (2026-12-31) menjadi filter server: `base_token_has_critical_warnings=false`, `quote_token_has_critical_warnings=false`, konsentrasi supply dan kepemilikan tunggal `false`, `pool_type=dlmm`, `base_token_created_at<=NOW`, `base_token_holders>=1500`, `fee_pct>=0.5`. Urut `sort_by=fee_active_tvl_ratio:desc`, `category=all`, `timeframe=24h`.
- Dihapus dari filter server: `fee_tvl_ratio>=3`, `base_token_market_cap>=20000`, `pool_created_at<=NOW-24h`. Fee/TVL 3 % dan TVL $5.000 tetap dicek di kode.
- Alasan pool keluar dari RINGKASAN sekarang dicek ulang dengan data pool itu (`pool_flow.fetch_pool_check`, `filter_by=pool_address=…`). Alasan yang dicatat adalah angka yang gagal, contoh: `Fee/TVL 24 jam 2,72 % di bawah 3 %` (SOLC, angka dari curl user). Kata "kemungkinan" dan alasan tebakan dihapus (`REASON_NOT_LISTED`).
- Bila cek ulang gagal karena jaringan, pool tetap di snapshot dan dicek pada scan berikutnya.
- Catatan: riwayat lama di `pool_flow_history.jsonl` tidak diubah. Entri lama masih memakai teks "kemungkinan" dan alasan lama.
- Tes: `tests/test_pool_flow_history.py` (kelas `ExitReasonTest`, `FetchPoolCheckTest`, `ShortRuleReasonTest`) dan `tests/test_pool_flow.py` (`ServerFilterTest`).

## Tanpa min TVL di filter server (2026-12-30, permintaan user)

- Permintaan: "untuk scan dari server gak usah pakai min TVL".
- Klausa `active_tvl>=10000` dihapus dari filter server, dan `FLOW_SERVER_MIN_ACTIVE_TVL` dihapus. Tidak ada lagi batas TVL di filter server.
- Penyebab: TWO-SOL (`7sq5…`) keluar 2026-12-30 karena active TVL $9.708 di bawah 10.000, padahal TVL totalnya $10.732.
- Filter `CURL_USER_FILTER` di tes disesuaikan. Filter sekarang sudah tidak identik dengan curl user, sama seperti sejak `tvl>=` dihapus.

## TVL minimal $5.000, di bawahnya disembunyikan (2026-12-30, permintaan user)

- Permintaan: "Kita rubah lagi, minimal tvl 5k. Dibawah itu sembunyikan". Ini membalik aturan "TVL hanya info" dari entri di bawah.
- `pool_flow.FLOW_MIN_TVL` = 5.000 (inklusif). Pool di bawahnya gugur dengan alasan `TVL di bawah $5.000` di `evaluate_pool`. Pool tidak tampil di tabel, alert, atau riwayat RINGKASAN sebagai pool aktif. Tetap tercatat di catatan scan.
- Bukan filter server. Filter server tetap tanpa klausa TVL, sesuai permintaan "untuk scan dari server gak usah pakai min TVL".
- Peringatan merah di bawah $1.000 dan fungsi `_tvl_cell_html` dihapus. Dengan minimum $5.000, peringatan itu tidak pernah tampil.
- Caption filter menyebut "TVL ≥ $5.000". Tes: `tests/test_pool_flow_min_tvl.py` (menggantikan `test_pool_flow_tvl_info.py`).

## TVL jadi info saja, peringatan merah di bawah $1.000 (2026-12-30, permintaan user)

- Klausa `tvl>=` dihapus dari filter server. TVL tidak lagi menyaring pool (dulu $30.000, lalu $10.000 di entri di bawah).
- TVL di bawah $1.000 (`FLOW_TVL_WARN_BELOW`) ditampilkan merah dengan ⚠ di semua tabel (RINGKASAN, FEE PRINTER, SELISIH BESAR, catatan scan). Fungsi `_tvl_cell_html`.
- Active TVL ≥ $10.000 tetap menjadi filter server.
- Caption filter diubah sesuai.

## TVL minimal filter server $10.000 (2026-12-30, permintaan user)

- `pool_flow.FLOW_SERVER_MIN_TVL` 30.000 → 10.000, sehingga filter server menjadi `tvl>=10000`. Penyebab: Snape-SOL keluar dari listing 2026-12-30 13:22 UTC karena TVL turun ke $27.537 (di bawah 30.000), padahal syarat lain masih terpenuhi.
- Caption filter di `pool_flow_ui._filter_caption` dan `docs/pool_flow_scan.md` ikut diubah. Tes `test_pool_flow.py` memakai string filter baru.
- Tidak mengubah syarat lokal FEE PRINTER, keamanan, atau active TVL (tetap ≥ $10.000).

## Pengaman data kosong dari server (2026-12-29, permintaan user)

- Kalau data wajib pool tidak bisa diambil dari server (kolom kosong), pool itu tidak ditampilkan. Berlaku untuk RINGKASAN, FEE PRINTER, SELISIH BESAR, dan alert. Alasannya tercatat sebagai `data kosong dari server: …`.
- Data wajib: `REQUIRED_DATA_LABELS` di `pool_flow.py`. Isinya symbol, TVL, tarif fee, fee/TVL, net deposit, avg volume, avg fee, fee 24 jam, dan volume 24 jam. Peringatan keamanan tidak wajib.
- Kolom tabel tidak disembunyikan. Permintaan awal ternyata untuk baris, bukan kolom. Perubahan kolom sudah dibatalkan.
- Kolom 12 jam (`Fee/TVL 12 jam`, `Selisih fee/vol 12 jam`) mengikuti saklar `FLOW_SHORT_RULE_ENABLED`. Sebelumnya tampil walau saklar mati, padahal permintaan 2026-12-24 meminta kolomnya dihapus sementara.

## Scan ALL: catatan setiap scan manual (pool_flow_scan_log.jsonl)

Permintaan user (2026-12-29): scan manual juga dicatat, supaya kejadian masuk atau keluar bisa dicek ulang.

- `pool_flow_scan_log.py`: `scan_log_entry` dan `append_scan_log`. Satu baris JSON per scan di `pool_flow_scan_log.jsonl` (maksimal `SCAN_LOG_CAP` = 2000 baris). Isinya waktu, sumber, ringkasan listing (termasuk error dan terpotong), daftar FEE PRINTER, dan nilai tiap pool: Fee/TVL, selisih, TVL, active TVL, holders, market cap, net, `passes` (lolos keamanan), `rule_24h` (lolos syarat 24 jam), dan alasan gugur.
- `pool_flow_ui.py`: tombol SCAN ALL memanggil `manual_scan()`, yang menulis catatan dengan `source="manual"`.
- `.gitignore`: `pool_flow_scan_log.jsonl` tidak di-commit (berubah tiap scan).
- Tampilan (2026-12-29, permintaan user): bagian **RIWAYAT SCAN MANUAL** di bawah RINGKASAN, tabel terpisah. Satu baris per scan (50 terakhir, terbaru dulu): waktu, timeframe, baris listing, pool dievaluasi, FEE PRINTER, halaman gagal, terpotong. Pilihan scan membuka tabel nilai tiap pool (Fee/TVL 24 jam, selisih, TVL, holders, net, lolos keamanan, syarat 24 jam, FEE PRINTER, alasan gugur). Tidak mengubah RINGKASAN dan tidak dikirim ke Telegram. `pfl.read_scan_log` dan `pool_flow_ui._render_manual_log`.
- Scan otomatis (GitHub Actions, `scripts/pool_flow_alert.py`) belum ditulis. Runner tidak menyimpan berkas di repo, dan menambahkannya ke commit tiap 15 menit akan membanjiri riwayat. Perlu keputusan user.
- Tes: `tests/test_pool_flow_scan_log.py`. `AppMainTest` sekarang mengalihkan catatan ke folder sementara supaya tes tidak menulis ke berkas asli.
- Pytest penuh 777 lolos. pyflakes bersih.

## FEE PRINTER: syarat 12 jam dimatikan sementara, cek 24 jam saja

Permintaan user (2026-12-29): pengecekan FEE PRINTER 24 jam saja, syarat 12 jam dihapus sementara.

- Alasan: SOLC-SOL lolos 24 jam (Fee/TVL 5,67 %, selisih +0,033) tetapi selisih 12 jam +0,126 di luar ±0,1, jadi tidak tampil di FEE PRINTER maupun SELISIH BESAR (SELISIH BESAR hanya memakai selisih 24 jam).
- `pool_flow.py`: saklar `FLOW_SHORT_RULE_ENABLED = False`. `fee_printer_rows` hanya memakai `fee_printer_ok` (24 jam) saat saklar mati.
- `pool_flow_history.py`: alasan keluar tidak mengecek 12 jam saat saklar mati.
- `pool_flow_ui.py`: caption FEE PRINTER dan RINGKASAN menyebut 24 jam saja saat saklar mati. Kolom detail 12 jam tetap tampil sebagai data.
- Untuk mengaktifkan lagi: ubah `FLOW_SHORT_RULE_ENABLED = True`.
- Tes: kelas 12 jam (`FeePrinter12hTest`, `ShortReasonTest`) menyalakan saklar saat setup. Ditambah tes saklar mati (`test_saklar_12j_mati_selisih_12j_di_luar_band_tetap_fee_printer`).
- Pytest penuh 772 lolos. pyflakes bersih.

## FEE PRINTER dan RINGKASAN: band selisih dipersempit ke ±0,1; sisanya masuk SELISIH BESAR

Permintaan user: band selisih fee/volume − tarif dasar untuk FEE PRINTER dan RINGKASAN menjadi −0,1 % sampai +0,1 %. Pool yang tidak masuk band itu masuk SELISIH BESAR.

- `pool_flow.py`: `FLOW_MAX_FEE_VOLUME_EXCESS = 0.1`, `FLOW_MIN_FEE_VOLUME_EXCESS = -0.1`. Berlaku untuk syarat 24 jam dan 12 jam (`fee_printer_ok`, `short_fee_printer_ok`), juga untuk `excess_rows` (SELISIH BESAR, sekarang di atas +0,1) dan alasan keluar riwayat.
- `pool_flow.py` `fee_volume_excess`: hasil dibulatkan 9 desimal agar batas inklusif ±0,1 tidak meleset karena galat floating point.
- `pool_flow_ui.py`: teks caption dan aturan FEE PRINTER, RINGKASAN, dan SELISIH BESAR memakai ±0,1.
- Tes: angka batas di `FeePrinterRuleTest`, `FeeVolumeExcessRuleTest`, `ExcessTableTest`, `FeePrinter12hTest`, `AppMainTest`, dan `RecordSummaryTest` diperbarui. Ditambah uji batas inklusif ±0,1 dan gugur di 0,11.
- Pertanyaan terbuka: SELISIH BESAR tetap hanya selisih positif (aturan 2026-12-20). Pool dengan selisih di bawah −0,1 tidak tampil di tabel mana pun. Belum dikonfirmasi user.
- Pytest penuh 771 lolos. pyflakes bersih.

## RINGKASAN dan FEE PRINTER: kolom Fee/volume 12 jam dihapus

Permintaan user: `Fee/volume 12 jam` tidak ditampilkan. Tersisa `Fee/TVL 12 jam` dan `Selisih fee/vol 12 jam`.

- `pool_flow_ui.py`: `SHORT_DETAIL_HEADERS` dan `_short_detail_cells` dipangkas ke dua kolom.
- `pool_flow.py`: `short_fee_volume_pct` dihapus (tidak dipakai lagi).
- Tes: `SummaryTableColumnsTest`, `FeePrinter12hTableUiTest` diperbarui.

## RINGKASAN dan FEE PRINTER: kolom Volume 12 jam dan Fee 12 jam dihapus

Permintaan user: kolom `Volume 12 jam` dan `Fee 12 jam` tidak perlu ditampilkan. Tersisa `Fee/TVL 12 jam`, `Fee/volume 12 jam`, dan `Selisih fee/vol 12 jam`.

- `pool_flow_ui.py`: `SHORT_DETAIL_HEADERS` dan `_short_detail_cells` dipangkas ke tiga kolom. Tabel FEE PRINTER dan RINGKASAN ikut berubah.
- `pool_flow.py`: `short_activity` dihapus (tidak dipakai lagi).
- Tes: `SummaryTableColumnsTest`, `FeePrinter12hTableUiTest` diperbarui.

## RINGKASAN: rincian 12 jam; tabel FEE PRINTER kembali tertutup

Permintaan user: tabel FEE PRINTER disembunyikan lagi (dropdown tertutup). Detail 12 jam ditampilkan di RINGKASAN.

- `pool_flow_ui.py`: `expanded=False` untuk expander FEE PRINTER (kembali seperti 2026-12-13). RINGKASAN menambah lima kolom 12 jam setelah Fee/TVL: `SHORT_DETAIL_HEADERS` dan `_short_detail_cells` (sumber sama dengan tabel FEE PRINTER). Net deposit dan TVL tetap bersebelahan.
- Tes: `SummaryTableColumnsTest.test_ringkasan_memuat_rincian_12_jam`. Pytest 771 lolos, pyflakes bersih.

## FEE PRINTER: tabel tampil terbuka

Permintaan user: tabel FEE PRINTER tampil lagi dan tidak disembunyikan. Dropdown tetap ada, tetapi terbuka saat halaman dibuka (`expanded=True`, sebelumnya tertutup sejak 2026-12-13).

- `pool_flow_ui.py`: `st.expander` FEE PRINTER `expanded=True`.

## FEE PRINTER: kolom rincian 12 jam di tabel

Permintaan user: detail kolom untuk 12 jam juga ditambahkan.

- `pool_flow_ui.py`: tabel FEE PRINTER menambah `Fee/volume 12 jam`, `Volume 12 jam`, dan `Fee 12 jam`, melengkapi `Fee/TVL 12 jam` dan `Selisih fee/vol 12 jam`. Total 17 kolom.
- `pool_flow.py`: `short_fee_volume_pct`, `short_activity` (nilai aktivitas 12 jam dari listing 12 jam).
- Tes: `FeePrinter12hTableUiTest`. Pytest 770 lolos, pyflakes bersih.

## FEE PRINTER: syarat tambahan listing 12 jam

Permintaan user: Fee/TVL 12 jam minimal 1,5 %, dan selisih fee/volume 12 jam tetap dalam band ±0,25. Syarat 24 jam tetap berlaku (keduanya harus lolos).

- `pool_flow.py`: `FLOW_SHORT_TIMEFRAME` (12h), `FLOW_SHORT_MIN_FEE_TVL` (1,5), `short_fee_printer_ok`. `scan_pools` mengambil listing 12 jam kedua dengan filter server Fee/TVL ≥ 1,5. Pool dicocokkan per alamat. Kegagalan listing 12 jam ikut ditandai tidak lengkap.
- `pool_flow_ui.py`: tabel FEE PRINTER punya kolom `Fee/TVL 12 jam` dan `Selisih fee/vol 12 jam` di sebelah Fee/TVL. Keterangan diperbarui.
- `pool_flow_history.py`: alasan keluar untuk Fee/TVL 12 jam, selisih 12 jam, dan pool yang tidak ada di listing 12 jam.
- Tes: `FeePrinter12hTest`, `FeePrinter12hTableUiTest`, `ShortReasonTest`. `mirror_short` untuk listing 12 jam tiruan. Pytest 769 lolos, pyflakes bersih.
- Scan lewat kode masih gagal TLS EOF di sandbox, jadi hasil nyata belum diverifikasi dari kode.

## 2026-12-20 — Catatan hasil scan untuk riset: selisih fee/volume − base fee

Permintaan user: catat posisi hasil scan dan selisihnya untuk bahan riset berikutnya. Maksud "selisih" adalah **fee/volume − base fee** (tarif dasar pool), bukan selisih fee/TVL terhadap ambang.

Sumber: listing Meteora 24H dengan filter server yang berlaku (fee/TVL ≥ 3 %), total 7 pool, sekitar 2026-12-20 22:52 UTC (dari timestamp filter). Angka dihitung manual dari field listing. Scan lewat kode (`scan_pools`) gagal TLS EOF dan tidak dipakai.

- **Posisi listing**: urutan yang dikembalikan Meteora (bukan urutan app).
- **Selisih** = fee/volume − base fee (`fee_tier`). Band FEE PRINTER ±0,25 poin.
- **Fee/TVL** dicatat sebagai data pendukung, bukan sebagai selisih.

| Posisi | Pool | Base fee | Fee/volume | Selisih (fee/volume − base fee) | Fee/TVL | Net deposit | Top holders | Hasil |
|---|---|---|---|---|---|---|---|---|
| 1 | LAMPORT-SOL (`74Vj7m…`) | 2,0 % | 2,727 % | +0,727 | 36,53 % | $171.741 | 35,19 % | gugur keamanan (top > 30 %) |
| 2 | INSTAR-SOL (`AAdZBN…`) | 3,0 % | 3,351 % | +0,351 | 44,49 % | $34.019 | 22,90 % | SELISIH BESAR |
| 3 | ETCHY-SOL (`DCQw8r…`) | 0,8 % | 1,141 % | +0,341 | 5,08 % | $312.015 | 47,39 % | gugur keamanan (top > 30 %) |
| 4 | ETCHY-SOL (`3AVWFg…`) | 1,0 % | 1,738 % | +0,738 | 3,62 % | $52.382 | 47,39 % | gugur keamanan (top > 30 %) |
| 5 | SAKURA-SOL (`3ryiun…`) | 2,0 % | 2,433 % | +0,433 | 9,24 % | $26.720 | 29,93 % | SELISIH BESAR |
| 6 | SKYNET-SOL (`EWhJZa…`) | 2,0 % | 2,034 % | +0,034 | 3,80 % | $86.106 | 29,95 % | FEE PRINTER |
| 7 | TWO-SOL (`7sq5ej…`) | 1,0 % | 1,035 % | +0,035 | 3,26 % | $59.252 | 17,82 % | FEE PRINTER |

Posisi di tiap tabel app:
- **FEE PRINTER** (urut Fee/TVL terbesar): 1. SKYNET-SOL (3,80 %), 2. TWO-SOL (3,26 %).
- **SELISIH BESAR** (urut selisih terbesar, hanya positif, tanpa pool gugur keamanan): 1. SAKURA-SOL (+0,433), 2. INSTAR-SOL (+0,351).

Catatan:
- SKYNET-SOL punya peringatan transfer fee 1 % (critical). Ini hanya label, tidak menggugurkan pool.
- Dua pool ETCHY-SOL memakai token yang sama (`GM8EysY…`), beda pool.
- INSTAR-SOL punya Fee/TVL tertinggi (44,49 %) tetapi selisih fee/volume besar, sehingga tidak masuk FEE PRINTER.

## 2026-12-13 — SELISIH BESAR: hanya selisih positif, fungsi keamanan berlaku

Permintaan user: SELISIH BESAR hanya untuk selisih positif. Fungsi keamanan juga diterapkan.

- `pool_flow.py` `excess_rows`: hanya pool `passing` (lolos blokir mint/freeze dan top holders ≤ 30 %) dengan fee/volume − tarif dasar di atas +0,25. Selisih negatif tidak tampil. Urut selisih terbesar dulu.
- `pool_flow_ui.py`: teks keterangan dan pesan kosong diperbarui.
- Tes: `ExcessTableTest` (selisih negatif, blokir, top holders > 30 %, urutan) dan `ExcessTableUiTest`. Pytest penuh 752 lolos.
- Dokumen: `docs/pool_flow_scan.md` (bagian 6), `AGENTS.md` (CURRENT RULES).

## 2026-12-13 — SELISIH BESAR kembali sebagai tabel terpisah

Permintaan user: tambahkan SELISIH BESAR lagi ke halaman, tapi di tabel yang terpisah (bukan di RINGKASAN).

- `pool_flow.py`: `EXCESS_LABEL` dan `excess_rows(result)`. Isinya pool dengan fee/volume − tarif dasar di luar −0,25 s/d +0,25. Tanpa filter lain. Pool kena blokir keamanan tetap tampil dengan alasannya. Urut selisih mutlak terbesar dulu.
- `pool_flow_ui.py`: `EXCESS_HEADERS`, `_excess_table_html`, `_render_excess`. Tabel ditampilkan di bawah RINGKASAN, sebelum daftar scan.
- RINGKASAN dan alert Telegram tidak berubah: tetap hanya FEE PRINTER.
- Tes: `ExcessTableTest` (pool_flow), `ExcessTableUiTest` dan judul di `AppMainTest`. Tes tombol CA ikut menghitung baris SELISIH BESAR. Pytest penuh 751 lolos.
- Dokumen: `docs/pool_flow_scan.md` (bagian 6) dan `AGENTS.md` (CURRENT RULES).

## 2026-12-13 — Fee/TVL minimal 3 %; selisih fee/volume dua arah ±0,25

Permintaan user:
- Ubah minimal fee/TVL menjadi 3 %.
- Selisih fee/volume − base fee dibuat di antara −0,25 % dan 0,25 % (sebelumnya hanya batas atas +0,25).

Perubahan:
- `pool_flow.py`: `FLOW_MIN_FEE_TVL = 3` (juga dipakai filter server `fee_tvl_ratio>=3`). Baru: `FLOW_MIN_FEE_VOLUME_EXCESS = -0.25`. `fee_printer_ok` mengecek `-0.25 <= selisih <= 0.25`.
- `pool_flow_history.py`: alasan keluar memakai batas Fee/TVL dan band ±0,25 (termasuk selisih di bawah −0,25).
- `pool_flow_ui.py`: caption, teks aturan, dan judul tabel FEE PRINTER.
- Tes: `FeePrinterRuleTest`, `FeeVolumeExcessRuleTest`, `FeeTvlMinimumRuleTest`, filter server, app, dan riwayat diperbarui. Ditambah tes batas bawah −0,25 (inklusif) dan −0,26 (gugur).
- Dokumen: `docs/pool_flow_scan.md`, `AGENTS.md` (bullet CURRENT RULES).

Interpretasi: "base fee" = tarif dasar pool (`fee_tier`, field `fee_pct`), sama dengan yang dipakai sejak 2026-11-25. Angka 3 % dipakai juga untuk filter server (sama seperti 5 % sebelumnya).

## 2026-12-13 — RINGKASAN: kolom TVL; tabel FEE PRINTER dilipat

Permintaan user:
- Tambahkan TVL di RINGKASAN, tepat di kanan kolom Net deposit.
- Tabel FEE PRINTER dibuat dropdown (tersembunyi), agar tampilan lebih simpel.

Perubahan:
- `pool_flow_ui.py`: `SUMMARY_HEADERS` dan `_summary_table_html` menambah kolom TVL setelah Net deposit. Tabel FEE PRINTER dibungkus `st.expander` (tertutup saat dibuka). Isi dan urutan tabel tidak berubah.
- Tes: `SummaryTvlColumnTest` di `tests/test_pool_flow_app.py`. Pytest penuh 738 lolos.
- Dokumen: `docs/pool_flow_scan.md` (daftar kolom RINGKASAN).

## 2026-12-13 — Hapus SELISIH BESAR, Fee/TVL minimal 5 %, net deposit bukan filter

Permintaan user (tiga poin):
- Hapus filter SELISIH BESAR seluruhnya. RINGKASAN hanya memuat FEE PRINTER.
- Ganti filter Fee/TVL menjadi minimal 5 %.
- Net deposit tidak lagi menjadi filter (FEE PRINTER dan RINGKASAN). Cukup data. Kolom net tetap tampil.

Perubahan:
- `pool_flow.py`: `FLOW_MIN_FEE_TVL = 5` (syarat lokal FEE PRINTER dan filter server `fee_tvl_ratio>=5`, menggantikan `FLOW_SERVER_MIN_FEE_TVL = 1`). `fee_printer_ok` mengecek Fee/TVL ≥ 5 % dan fee/volume − tarif ≤ 0,25, tanpa net. `excess_rows`, `SUMMARY_LABEL_EXCESS` dihapus. `summary_table_rows` = FEE PRINTER saja.
- `pool_flow_ui.py`: badge dan tabel SELISIH BESAR dihapus. Caption dan teks aturan diperbarui. Tabel riwayat tidak lagi memuat grup pindah.
- `pool_flow_history.py`: kejadian `pindah grup` dihapus. Alasan keluar: Fee/TVL di bawah 5 %, selisih di atas 0,25, blokir keamanan, atau tidak lagi di listing. Entri snapshot SELISIH BESAR lama diabaikan.
- Tes: blok `ExcessRowsTest` diganti `FeeTvlFivePercentRuleTest`. Tes FEE PRINTER, filter server, app, dan riwayat diperbarui. Pytest penuh 737 lolos. Pyflakes bersih.
- Dokumen: `docs/pool_flow_scan.md`, `AGENTS.md` (bullet CURRENT RULES), dan entri ini.

Interpretasi: "minimal 5 %" dipakai sebagai syarat Fee/TVL lokal FEE PRINTER dan juga sebagai filter server. Keduanya memakai nilai yang sama. Belum dikonfirmasi user.

## 2026-12-12 — Riwayat RINGKASAN: pool masuk, keluar, pindah grup

Permintaan user: tahu kenapa pool hilang dari RINGKASAN. Pilihan user: file riwayat terpisah dan tampilan di app.

- Snapshot RINGKASAN (nilai terakhir tiap pool) disimpan di state `summary_snapshot`. Scan terjadwal membandingkannya dan mencatat masuk, keluar (dengan alasan dan nilai terakhir), atau pindah grup.
- Kejadian ditulis ke `pool_flow_history.jsonl` (maksimal 1000 baris). Workflow ikut meng-commit file ini bila ada perubahan.
- Listing tidak lengkap tidak mencatat keluar. Riwayat tidak ditulis bila kirim Telegram gagal.
- Halaman app: bagian RIWAYAT RINGKASAN (50 kejadian terakhir). Tidak ada pesan Telegram tambahan.
- Tes: `tests/test_pool_flow_history.py` (19 tes riwayat, tabel, dan alur `main`).

## 2026-11-30 — RINGKASAN: tiap grup urut Fee/TVL terbesar dulu

Permintaan user: tabel RINGKASAN juga diurutkan Fee/TVL terbesar dulu. Pilihan user: per grup (FEE PRINTER di atas, lalu SELISIH BESAR, masing-masing Fee/TVL terbesar dulu).

- `fee_tvl_desc_key` dipakai oleh `fee_printer_rows` dan `excess_rows`. Fee/TVL kosong di bawah.
- Urutan SELISIH BESAR sebelumnya (selisih terbesar dulu) diganti Fee/TVL.
- Alert Telegram tetap FEE PRINTER saja dan ikut urutan FEE PRINTER yang baru.
- Tes: `ExcessRowsTest` (urut Fee/TVL, kosong di bawah, per grup di RINGKASAN).

## 2026-11-30 — Urutan FEE PRINTER: Fee/TVL terbesar dulu

Permintaan user: urutkan FEE PRINTER berdasarkan Fee/TVL terbesar, dan tampilkan Fee/TVL di tabel RINGKASAN.

- `fee_printer_rows` urut `fee_tvl` (fee_tvl_ratio) menurun. Kosong di bawah. Seri: urutan listing.
- Tabel FEE PRINTER dan bagian FEE PRINTER di RINGKASAN ikut urutan ini. Alert Telegram juga memakai urutan yang sama.
- RINGKASAN: kolom Fee/TVL ditambahkan sebelum Peringatan keamanan.
- Bagian SELISIH BESAR di RINGKASAN belum diubah (tetap selisih terbesar dulu).
- Tes: `FeePrinterOrderTest.test_urut_fee_tvl_terbesar_dulu`, `SummaryTableColumnsTest`.

## 2026-11-30 — FEE PRINTER hanya fee/volume (dan tampilan disederhanakan)

Permintaan user: aturan dan tampilan fokus ke fee/volume saja. Keamanan dan filter server tetap.

- Syarat FEE PRINTER: `fee/volume − tarif dasar ≤ 0,25` dan net deposit tidak negatif. Volatility dan fee/active TVL tidak lagi dipakai. Konstanta `FLOW_FEE_ACTIVE_TVL_MULT`, `FLOW_MIN_NET_DEPOSITS`, `FLOW_VOLATILITY_MEASURABLE_MIN`, dan fungsi `fee_active_per_volatility` dihapus.
- Urutan tabel FEE PRINTER: selisih terkecil dulu (sebelumnya fee/active ÷ volatility).
- Tabel FEE PRINTER dan RINGKASAN: kolom volatility dan fee/active dihapus. Kolom Selisih ditambahkan ke tabel FEE PRINTER. Kolom net deposit tetap.
- Alert Telegram: baris fee/active dan volatility diganti fee/volume dan selisih.
- Pool dengan net negatif tetap tidak tampil di RINGKASAN (aturan 2026-11-25 tidak dibatalkan).
- Tes: `tests/test_pool_flow.py` (FeePrinterRuleTest, FeePrinterOrderTest), `tests/test_pool_flow_app.py`.

## 2026-11-30 — FEE PRINTER: aturan baru (fee/active ≥ 1×, tanpa batas volatility, net > 0)

Permintaan user: fee/active TVL cukup 1 × volatility, batas atas volatility 3 % dihapus, dan net deposit cukup positif (bukan ≥ $10.000).

- `FLOW_FEE_ACTIVE_TVL_MULT` 2,0 → 1,0. `FLOW_MAX_VOLATILITY` dihapus. `FLOW_MIN_NET_DEPOSITS` 10.000 → 0 dengan syarat `net > 0`.
- Batas bawah volatility 0,01 % tetap (di bawah itu tidak terukur). Tanpa batas ini, pool dengan volatility 0 lolos trivial.
- Selisih fee/volume ≤ 0,25, blokir keamanan, dan urutan fee/active ÷ volatility tidak berubah.
- Hasil pada snapshot 20 pool (30 Nov): hanya SIDOOR-SOL yang lolos. Tabel FEE PRINTER dan caption UI ikut berubah.
- Tes: `tests/test_pool_flow.py` (FeePrinterRuleTest), `tests/test_pool_flow_app.py` (AppMainTest, FeePrinterTableTest). Pool-flow 98 lolos.

## 2026-11-25 — RINGKASAN: sembunyikan net deposit minus

Permintaan user: pool dengan net deposit negatif tidak ditampilkan. Berlaku untuk pool SELISIH BESAR di RINGKASAN. FEE PRINTER sudah mensyaratkan net ≥ $10.000.

- `pool_flow.excess_rows` melewati pool dengan `net_deposits` < 0. Net kosong tidak dihitung negatif.
- Tes: `tests/test_pool_flow.py` (ExcessRowsTest).

## 2026-11-25 — RINGKASAN: label SELISIH BESAR

Permintaan user: pool dengan selisih fee/volume − tarif dasar > 0,25 ikut tampil di tabel RINGKASAN, tanpa filter lain, dengan label **SELISIH BESAR** (merah).

- `pool_flow.excess_rows` (urut selisih terbesar), `summary_table_rows` (FEE PRINTER dulu, lalu SELISIH BESAR).
- Kolom Peringatan keamanan di RINGKASAN juga memuat blokir keamanan (mis. top holders > 30 %).
- Alert Telegram tetap FEE PRINTER saja (`summary_rows`).
- Tes: `tests/test_pool_flow.py` (ExcessRowsTest), `tests/test_pool_flow_app.py` (SummarySelisihBesarTest).

## 2026-11-25 — Selisih fee/volume di tabel RINGKASAN

Permintaan user: selisih fee/volume − tarif dasar ditampilkan di tabel RINGKASAN.

- Kolom "Selisih fee/volume − tarif" ditambahkan setelah Fee/volume. Nilainya `fee_volume_excess` dengan format persen 2 desimal.
- Tes: `tests/test_pool_flow_app.py` (SummarySelisihTest).

## 2026-11-25 — Selisih fee/volume jadi syarat FEE PRINTER

Permintaan user: ambang selisih fee/volume − tarif dasar 0,25 poin dijadikan syarat FEE PRINTER. Pool di atas ambang tidak tampil di tabel, RINGKASAN, maupun alert.

- `pool_flow.FLOW_MAX_FEE_VOLUME_EXCESS = 0.25` (inklusif), `fee_volume_excess` = `fee_volume_pct − fee_tier`.
- Hasil scan 25 Nov: Huss-SOL (0,086) dan BTC-SOL (0,221) lolos. mihao-SOL (0,386) gugur.
- Tes: `tests/test_pool_flow.py` (FeeVolumeExcessRuleTest). Teks filter di tabel dan caption diperbarui.

## 2026-11-25 — RINGKASAN: peringatan keamanan

- Tabel RINGKASAN menampilkan kolom "Peringatan keamanan" di akhir, sama seperti tabel FEE PRINTER.
- Tes: `tests/test_pool_flow_app.py` (SummaryWarningTest).

## 2026-11-25 — Tabel RINGKASAN: tambah Fee tier, Fee/volume, dan Net deposit

Permintaan user: tampilkan Net deposit, Fee tier, dan Fee/volume di tabel ringkasan.

- Tabel RINGKASAN (`pool_flow_ui._summary_table_html`) sekarang berisi: Token/pool, Asal tabel, Fee tier, Fee/volume, Net deposit, Fee/active TVL, Volatility, Fee/active TVL ÷ volatility.
- Teks alert Telegram belum diubah.
- Tes: `tests/test_pool_flow_app.py` (SummaryTableColumnsTest).

## 2026-11-25 — Kolom Fee/volume di tabel FEE PRINTER

Permintaan user: tambahkan Fee/volume ke tabel dan pastikan data tabel lengkap.

- Kolom baru "Fee/volume" = fee 24H ÷ volume 24H × 100, diletakkan setelah "Fee tier" (`pool_flow.fee_volume_pct`).
- Tidak ada perubahan filter, urutan, atau blokir keamanan.
- Tes: `tests/test_pool_flow.py` (FeeVolumeTest) dan `tests/test_pool_flow_app.py` (header). pool-flow 84 lolos, suite penuh 704 lolos, 1 gagal pre-existing.

## 2026-11-24 — Filter FEE PRINTER baru (listing 24H)

Permintaan user: ubah filter Scan ALL dan hapus total filter FEE PRINTER lama.

- Listing: `timeframe=24h`, `category=top`, tanpa `sort_by`. Filter server sama dengan curl user. Dua batas waktu (token dibuat ≤ sekarang, pool dibuat ≤ sekarang − 24 jam) dihitung ulang tiap scan, karena nilai tetap di curl akan membuat pool baru tidak pernah masuk.
- FEE PRINTER: volatility 0,01–3 % (inklusif), fee/active TVL ≥ 2 × volatility, net deposit ≥ $10.000.
- Urut `fee_active_tvl_ratio ÷ volatility` terbesar dulu (diubah dari × atas permintaan user, sesuai saran asisten). Baris kuning tetap memakai avg volume ÷ TVL.
- Dihapus total: band 12H/4H (1–3 ×), listing 4H, pemisahan SPOT, umur pool 12 jam, TVL ≥ $20K, volume/TVL ≥ 100 %, fee/TVL ≥ 5 %, kolom Fee/TVL ÷ volatility dan selisih.
- Alert 15 menit: RINGKASAN bila ada pool, heartbeat bila tidak. State ditulis hanya saat ada alert baru.
- Tes: `tests/test_pool_flow.py` (63) dan `tests/test_pool_flow_app.py` ditulis ulang untuk aturan baru.
- Keputusan user: urutan memakai `fee/active TVL ÷ volatility`. "Max volatility 3%" dibaca `volatility ≤ 3`.
- Daftar listing 24H dari curl user: user menegaskan itu sudah seluruh pool (filter sudah di Meteora).

## 2026-10-14 — Analisis wallet COCK 1 Okt 2026 (sampel parsial)

Permintaan: cari wallet yang melakukan pump, churn, atau berperan dalam sweep
COCK 1 Okt 2026, sekitar 20:00–23:00 WIB. Token `H4KUxsEgCp2yDpFvyDuGM5k6XevSKKrrKUxZ3Zr6nyJc`.

**Sumber:**
- GeckoTerminal `/trades` hanya menyimpan ±300 trade terakhir. Tidak menjangkau 1 Okt.
- GMGN `vas/api/v1/token_trades/sol/{ca}` dengan parameter `from` dan `to` (unix detik)
  mengembalikan trade historis per wallet. Paging memakai `cursor` (nilai `next`).
  Satu halaman berisi maksimal 100 trade dan dikirim dalam 7 chunk.
- GMGN `api/v1/tokens/top_buyers/sol/{ca}`: 70 holder awal (sniper). Saat ini 69 sudah
  jual penuh, 1 jual sebagian, 0 hold.

**Cakupan yang sudah dibaca (WIB):**
- 22.40.00–22.41.30: sepi, ±6 trade kecil (±$0,05). Harga ±0,00023.
- 22.41.31–22.42.56: halaman terakhir terbaca, 100 trade dalam ±2 detik. Harga naik dari
  ±0,00023 ke ±0,00082–0,00084.
- 22.42.58–22.44.00: halaman pertama terbaca.
- 22.44.59–22.45.00: halaman pertama terbaca.
- 22.45.00–23.00: belum dibaca.

Perkiraan awal bahwa 3–5 halaman cukup untuk jendela pump **keliru**. Trade pada
22.42–22.45 sangat padat (±50 trade/detik saat puncak). Cakupan penuh membutuhkan
ratusan panggilan `fetch_page`. Hasil di bawah adalah sampel, bukan daftar lengkap.

**Wallet dari sampel (bukan kesimpulan final):**

Batch 22.42.56 (harga 0,00082–0,00084):
- `AYZryL5JYFhAJ7PtA9uvebDqcFrifcPTucvDyjbd7xzN`: jual 595.571 token ($510). Tag axiom, padre. Realized $3.463.
- `GGc5VqHic9ieUXbmWa2PWWNenGALbFHPWGChgsZNk3K7`: beli 310.963 token ($271). Tag gmgn, axiom, launchpad_smart, bundler.
- `2NXXPvBR6LVBrE2d3HVDenc6xXvMP6UF23Wz3FhKfVm4`: beli 271.765 token ($235). Tag axiom, padre, bundler.
- `HmVaXWrATTGQmKzbDHuwcdMgvwBoFCjJRX9mTvCHYEvf`: beli 98.607 token ($85). Tag axiom, paper_hands, bundler. 74 trade, realized $1.665.
- `25ZcRco9VbttzHwwuZ13198zkXmBshtRYmaQzba1Efgv`: jual 387.121 token ($318). Tag smart_degen, axiom. Realized $294.
- `67AtLpewju66U9vAmUE46SDib35v6fQeB2aTcbcxSpVv`: beli 135.141 token ($113). Tag fresh_wallet, axiom, bundler.
- `mango2yYw5iHjW2zBoiKLGicQDKj8JTAAqsEceq6b6o`: jual 287.222 token ($237). Tag axiom, padre.
- `5bnmvJXGFNPY3HYvUcsKaMhW7iRPoMYP1BJhqKbr9BWx`: jual 581.907 token ($487). Tag axiom, padre.

Batch 22.44.00 (harga ±0,0011):
- `6gRofZ46MG1WagtRLUr8S9LkP9HFYo894KrMwkLkzjLj`: beli 1.020.459 token ($1.127). Tag gmgn, paper_hands, axiom, gmgn_go, bundler. Pembeli terbesar yang terlihat.
- `EraSoBvgn8jmhesKbrsjkLrJ5QZvH5gmZuHe6pqBEc9a`: jual 302.904 token ($326). Tag padre, bundler. 87 trade, realized $5.302.
- `4emG3Uud1nYFjTHFx3xymxwDtrjjPgHaCcZjNX2odR9z`: beli 206.320 token ($225). Tag gmgn, gmgn_go, padre, axiom, bundler.
- `a9Cct2wpjn4vWSR4rsytxm1URyk6vTXo4RTqXFpjyvD`: dua beli ±30–31k token ($34 tiap transaksi) dalam detik yang sama. Tag axiom.
- `8eLeSuhPcHNVMhXPxM4cVGMDxQXtAuuutvJqRv9phkT5`: beli 30.064 token ($34). Tag axiom, bundler. Jumlah SOL identik dengan `a9Cct2` (6.235,928764). Pola bundle.
- `DoBEQpfrZ3xed65wHSKeAHcuqeGtKTA1UtXECzyJXt5f`: beli 7.234 token ($8). Tag gmgn_go, padre, fomo, axiom.

Batch 22.45.00 (sampel dari halaman pertama):
- `AyqWZUPkP9J6oRXwJ3upfizXCsAN1Hr3KfTqQEhykWJr`, `AHw86gCwPmWsofoocEwguKJbQCykXR3NEhxUKx6wv4SD`, `5M79F1cMpoNc5mFzx39EpycfzM2ixETVLYnZkh2CH4wk`: tag axiom, padre, bundler. Jual ±$100–115 tiap transaksi. Riwayat hampir identik: 31 trade, beli 5,01–5,11 juta token, realized $621–652. Kemungkinan satu operator.
- `8oSD5a9EG933qyuL8YdnSy6YPF7peNiXm7PAx19R1phB`: tanpa tag. 328 trade, beli 25,0 juta, jual 24,8 juta, realized $1.007. Pola churn.
- `FnnW7bZdCG7Jd6mqqAxMx1Wd6fT8N5nkC6SdSZBxhccn`: beli 321k token ($511). Tag gmgn, axiom, paper_hands.
- `4AgdaCf3XvAydGJiqC3QTDrsQVeCPB1mZXSrFsm4euUd`: jual 181.631 token ($282). Tag axiom. Realized $15.
- `MeskxyRYaBhYERcNP2zLVTqFVR43TMX4MihyH7AU4XN`: jual 129.591 token ($179). Tag axiom.

Wallet sandwich bot (bukan pelaku pump besar): `78Bo7xxGWBEvqbh3VMKvkFG4Z63cXKSJ2LCEXAanhN7a` dan `8pY1AukbuPgUE3EetyLa59rFLMimJGT94ZzbMEZcQF4w`.

**Belum terjawab:** siapa yang memulai pump di 22.41–22.42, dan kontribusi penuh 22.45–23.00. Keduanya membutuhkan paging penuh atau `cvd.py` di mesin lokal.

---

## 2026-10-13 — Sweep: urut menurut skor, kolom Kohort dilebarkan, refresh per token

- **Urutan tabel** sekarang menurut skor `lolos/punya data` tertinggi (permintaan
  user). Kohort PLUS tetap paling bawah; mint tanpa snapshot tampil sebagai
  `MENUNGGU SNAPSHOT` di atasnya.
- **Kolom Kohort** dilebarkan (320 px) supaya status seperti `TUNGGU — kohort belum minus 50%` terbaca.
- **Refresh per token:** setiap mint punya tombol `🔄 Refresh <mint>` di detailnya
  (dan di baris menunggu snapshot). Tombol ini memindai satu mint saja dan langsung
  menyimpan snapshot.
- Diverifikasi dengan `AppTest`: placeholder tampil, refresh per token mengisi
  snapshot tanpa exception; 138 test sweep lolos.

## 2026-10-13 — Sweep: snapshot terakhir saat dibuka, kohort PLUS di bawah, ambang kohort minus 50%, hapus dari tabel

Permintaan user: *halaman dibuka langsung menampilkan snapshot terakhir, diurutkan
dari yang paling mendekati kelayakan; kohort PLUS di paling bawah; ambang kohort
diturunkan ke minus 50%; refresh manual tetap ada; hapus mint dari tabel.*

- **Ambang kohort** `COHORT_MINUS_THRESHOLD` −0,70 → **−0,50** (`sweep_screen.py`).
  Label gate memakai ambang ini (`TUNGGU — kohort belum minus 50%`). AGENTS.md
  dan `docs/sweep.md` ikut diperbarui.
- **View snapshot:** setiap snapshot terbaru menyimpan `view` (metrik + vonis +
  konteks sweep, daftar field eksplisit). Hanya satu view per mint yang disimpan,
  jadi `sweep_state.json` tidak membengkak. Halaman dibuka membaca view ini tanpa
  scan jaringan; mint tanpa view dipindai sekali.
- **Urutan tabel:** `display_sort_key` — vonis, lalu jumlah kriteria lolos, lalu
  jarak kohort ke −50% untuk kelompok TUNGGU. Kohort PLUS selalu paling bawah.
- **Tombol** `🔄 Refresh & ambil snapshot` (sebelumnya "Scan sekarang") memindai
  live semua mint watchlist dan menyimpan snapshot. Auto-refresh tetap ada.
- **Hapus dari tabel:** kolom *Hapus* (checkbox) + tombol; memperbarui
  `sweep_watchlist.json` dan di-commit ke GitHub. Snapshot/sinyal mint tetap
  tersimpan di state.
- Verifikasi: 138 test sweep lolos; halaman diuji dengan `AppTest` (jaringan
  di-stub, berkas state dialihkan ke folder sementara). Klik centang di data editor
  tidak bisa disimulasikan oleh AppTest, jadi logika pemilihan diuji sebagai fungsi
  murni (`_flagged_mints`).

## 2026-10-12 — Batas holder per-wallet jadi setelan, default 3% → 5%

Permintaan verifikasi data riil: *"batas holder per-wallet harus jadi setelan, bukan angka mati 3%"*.

Berdasarkan data nyata Team Human (diverifikasi lewat AppTest dengan jaringan di-stub):
- Token dengan top-10 18,97% (sehat) tapi satu holder 3,94% → kandidat yang
  strukturnya paling mendekati pola dicari malah gugur di batas 3%.
- Dengan batas 5%: LAYAK SWEEP 4/4.
- Dengan batas 3% (lama): KANDIDAT 3/4 (kriteria 3 gagal).

**Perubahan:**

1. **`sweep_screen.py`:**
   - `HOLDER_MAX_PCT = 3.0` → `5.0` (default baru)
   - `SETTINGS_DEFAULTS` tambah `holder_max_pct`
   - `SETTINGS_MIN_HOLDER_PCT = 1.0`, `SETTINGS_MAX_HOLDER_PCT = 20.0`
   - `normalize_settings()` menangani `holder_max_pct` (dijepit 1%–20%)
   - `criterion_float_spread(..., max_holder_pct=None)` pakai setelan, detail
     selalu menyebut batas yang dipakai

2. **`sweep_ui.py`:** slider kedua "batas holder per-wallet (%)" 1–20 di halaman

3. **`scripts/scan_sweep.py`:** `--holder-max-pct` di cron (tidak mengembalikan
   liq_mc_max ke default)

4. **Test:** 373 → 377 OK; data nyata Team Human dikunci

5. **Dokumentasi:** `docs/sweep.md`, `KEGIATAN.md`

---

## 2026-10-12 — Perbaikan biaya sweep: ukur ke PUNCAK candle, bukan close

Permintaan verifikasi data riil: *"biaya dorong sweep harus diukur ke PUNCAK candle, bukan ke harga close, dan pembilang leverage harus memakai kenaikan MC, bukan MC di close"*.

Berdasarkan rekonstruksi reserve COCKROACH 1 Okt 2026:
- reserve quote naik **$30.232 → $89.010** (rasio 2,9442), dan ``akar(8,669) = 2,9442``.
- Artinya uang yang masuk ke pool dipakai membeli **seluruh ekskursi sampai puncak**, bukan berhenti di harga close.

**Perubahan:**

1. **`sweep_screen.py` — `sweep_context()`:**
   - `peak_mult = peak / base_price` (fallback ke `price_mult` kalau peak tidak ada)
   - `est_cost_usd` pakai `peak_mult` → $58.778 (bukan $24.067 dari close)
   - `est_cost_close_usd` baru: biaya ke close = $24.067 (untuk dokumentasi perbandingan)
   - `paper_gain_usd = supply × (peak − base_price)` → $1.790.194 (bukan paper_mcap di close)
   - `leverage` pakai `peak_mult` → 30,5× (bukan ≤21× dari close)
   - `leverage_net = paper_gain ÷ net_inflow` (bukan paper_mcap ÷ net_inflow)
   - `churn_x = vol ÷ est_cost` (sudah benar, tetap 21,1×)
   - Konstanta `REF_NET_COST_MULT`: **2,44 → 1,0** (inflow $58.778 ≈ biaya ke puncak $58.774)

2. **`sweep_alert.py` — `format_sweep()`:**
   - Baris baru: `Biaya dorong ke puncak (akar m − 1) × liq: $58,778 = 25.2% dari MC`
   - `Biaya dorong ke close (akar price_mult − 1) × liq: $24,067` (angka lama yang sebelah)
   - `MC kertas yang naik: $1,790,194 → leverage 30.5x`
   - `Paper MC di close (besaran lain, bukan pembilang leverage): $752,939`
   - `Inflow nyata (Δ likuiditas): $58,778 → 1.0x biaya dorong ke puncak`
   - Catatan "ada pembeli luar" **hanya jika** `churn_net_x < churn_x × 0,9`
   - Kalau belum terukur: `Perkiraan inflow (belum ada snapshot pembanding) … acuan kalibrasi 1 event`

3. **`sweep_scan.py`:** tambah `peak_mult`, `est_cost_close_usd`, `paper_gain_usd`, `leverage_net` ke sinyal `kind == "sweep"`.

4. **`sweep_ui.py`:**
   - Banner: `harga $0.00023768 → puncak $0.00206033 (8.7x), tutup di $0.00076674`
   - `Biaya dorong ke puncak $58,778 = 25.2% dari MC`
   - `ΔMC kertas $1,790,194 → leverage 30.5x`
   - Tabel statistik tambah kolom: `Puncak`, `Peak mult`, `Biaya ke puncak`, `Biaya ke close`, `ΔMC kertas`, `Leverage`

5. **Test:** kunci semua angka dengan basis supply `982_000_000`:
   - `est_cost_usd ≈ 58.778` dan = `(akar(peak_mult) − 1) × 30.232`
   - `est_cost_close_usd ≈ 24.067` dan beda > 2×
   - `est_cost_frac ≈ 0,252`
   - `paper_gain_usd ≈ 1.790.194` dan `paper_mcap_usd ≈ 752.600` (dua besaran berbeda)
   - `leverage ≈ 30,5` di tiga jalur
   - `churn_x ≈ churn_net_x ≈ 21,1` saat inflow 58.778
   - candle tanpa `peak` tidak menghasilkan `None`

6. **Dokumentasi:** `docs/sweep.md` tabel angka diganti versi puncak.

**Alasan (jangan diubah):** Sweep COCKROACH 1 Okt 2026 membuktikan bahwa inflow $58.778 ≈ biaya ke puncak $58.774 (selisih <$4, dalam boltjang). Menggunakan close sebagai referensi menghasilkan biaya $24.067 yang sebelah 2,44× dan leverage yang underestimate.

---

## 2026-10-12 — Ambang liq/MC page 🌊 Sweep jadi setelan, bukan angka mati

Pertanyaan user: *"minimum Liquidity/MC ini 15% memang harus apa bisa diperlonggar?"*

- **15% bukan batas alam.** Yang menentukan biaya sweep adalah
  `biaya/MC = (akar(m) − 1) × (liq/MC)`, jadi "mahal/murah" selalu relatif
  terhadap target kelipatan harga. Batas fisiknya: naik 10x melewati 100% MC di
  liq/MC **46,2%**, naik 5x di **80,9%**.
- Ambang dipindah dari konstanta menjadi **setelan user**: slider 5%–60%
  (default 15%) di halaman, opsi `--liq-mc-max` di runner cron, disimpan di
  `sweep_state.json` (`settings.liq_mc_max`) supaya halaman dan cron memakai
  angka yang sama, dan ikut masuk `store.fingerprint()` agar perubahannya
  ter-commit.
- Rentangnya dijepit: di bawah 5% likuiditas terlalu tipis untuk masuk/keluar
  posisi, di atas 60% kriterianya kehilangan arti (naik 2x pun perlu 21% MC).
- Di bawah slider ada tabel biaya untuk ambang yang sedang dipakai
  (`naik 2x = 6% MC`, `naik 3x = 11% MC`, dst) supaya longgar-sempitnya bisa
  dinilai langsung, bukan ditebak.
- Detail kriteria 1 sekarang selalu menyebut ambang yang berlaku **dan** biaya
  naik 3x, jadi alert lama tetap bisa diaudit: batas mana yang dipakai saat itu
  tersimpan di `result.settings` dan di riwayat sinyal.
- Menggeser slider **tidak** memanggil jaringan lagi — baris yang sudah ada
  dinilai ulang dari data di memori (`sweep_scan.rescore_rows`), jadi mencoba
  beberapa ambang tidak menambah beban API.
- Diperbaiki: `save_settings` sempat menyalin dict sehingga state pemanggil
  tidak ikut berubah (setelan tidak pernah tersimpan dari `run_scan`).


## 2026-10-12 — Page baru 🌊 Sweep: skrining kelayakan sweep + alert Telegram

Permintaan user: *"bisa kamu buatkan di wallet-depth? bisa memasukkan daftar mint manual ke dalam sistem, jadi ada telegram alert ke saya, dan juga di streamlit. alert ketika ada token di watchlist saya yang potensial akan terjadi sweep, dan alert ketika sweep mulai terjadi. detailnya semua bisa masuk ke tabel statistik yang bisa saya lihat"* dan *"jangan taruh di main app, tapi buat page baru"*.

- **Halaman terpisah** `pages/8_🌊_Sweep.py` (multipage Streamlit). `app.py`
  tidak disentuh sama sekali — Best Pool tetap satu-satunya isi halaman utama.
- **Watchlist manual**: user menempel mint (satu per baris; koma/spasi/komentar
  `#` juga diterima). Tidak ada pengisian otomatis dari scanner mana pun.
- **Enam kriteria kelayakan** dari analisis COCKROACH 1 Okt 2026 menjadi skor
  bertiga-status (lulus / gagal / belum ada data):
  1. `liq/MC < 15%` — murah digerakkan;
  2. LP terkunci ≥ 85% + authority dicabut — ambang 85% (bukan 90%) karena
     token acuan sendiri hanya 89,8%;
  3. float tersebar: top-10 < 25% dan tiap holder < 3% (akun pool dikecualikan);
  4. akumulasi **proxy** (net beli > 0, harga sideways) — bukan CVD level
     wallet, itu butuh Helius;
  5. volume dari titik tersepi lalu ekspansi ≥ 3x, harga belum lari < 3x;
  6. shakeout ≥ 30% dengan higher low.
  Vonis `LAYAK SWEEP` = trio struktural (1+2+3) lulus **dan** minimal
  `min(4, jumlah kriteria yang sudah ada datanya)` lulus. Ambangnya
  menyesuaikan karena di deploy baru hanya trio struktural yang bisa dinilai —
  menuntut 4 dari 3 akan membuat halaman tidak pernah memberi alert kelayakan.
  Begitu riwayat akumulasi/volume/shakeout terkumpul, syaratnya otomatis naik
  menjadi "struktural + minimal satu bukti".
- **Alert Telegram, hanya saat transisi status** (bukan tiap scan): kelayakan
  muncul/menghilang (cooldown 6 jam) dan sweep mulai terjadi (cooldown 30
  menit). Kredensial dibaca berlapis: `st.secrets` → environment →
  `config.json`; nama variabelnya sama dengan `handsoff/prepump_cron_detector.py`
  (`TELEGRAM_BOT_TOKEN` + `TELEGRAM_CHAT_ID`). Ada tombol **Kirim test alert**.
- **Deteksi sweep**: volume candle 5-menit ≥ 20x median 24 candle sebelumnya
  **dan** harga ≥ 1,5x. Barisnya memuat `vol_x`, `price_mult`, `bars_ago`, dan
  `liq/MC`.
- **Angka teoretis dipisah dari angka terukur** — ini yang paling mudah salah:
  - `est_cost_usd` = `(akar(m) − 1) × liq` = **biaya dorong minimum**
    (COCKROACH 1 Okt: $24.067);
  - `net_inflow_usd` = selisih likuiditas antar snapshot = **inflow nyata**
    (COCKROACH: $58.778 = 2,44x biaya dorong);
  - `churn_x` = volume ÷ biaya teoretis (51,6x) dan `churn_net_x` = volume ÷
    inflow nyata (21,1x, angka yang dipakai di analisis awal).
    Kalau belum ada snapshot pembanding, acuan 2,44x dipakai **dan diberi
    label "acuan 1 event"** — tidak pernah ditampilkan sebagai pengukuran.
  - `paper_mcap_usd` diperbaiki menjadi MC di **close** candle (`m × MC`),
    sebelumnya memakai `(m − 1) × MC` sehingga MC-nya kurang satu satuan.
- **Tabel statistik**: tiap alert meninggalkan baris sinyal berisi harga
  entry, `max_up_pct` / `max_down_pct` (dilacak 72 jam), `from_base_up_pct`,
  churn, dan status. Ringkasannya: jumlah sinyal, hit ≥100% / ≥300%, median
  naik/turun, plus break-even hit rate 13,0% (menang +200% / kalah −30%).
- **Dua runtime**: cron GitHub Actions `*/5 * * * *`
  (`.github/workflows/sweep-scan.yml`) dan auto-refresh halaman tiap 5 menit
  selama tab terbuka. Commit cron dibatasi `store.fingerprint()` sehingga
  hanya snapshot jam baru / sinyal baru yang di-commit — tanpa itu cron 5
  menitan akan membuat ~288 commit/hari.
- **Penyimpanan** `sweep_watchlist.json` + `sweep_state.json` (di-commit lewat
  GitHub Contents API supaya selamat dari restart Streamlit Cloud);
  `sweep_cache.json` masuk `.gitignore`. Kalau token GitHub belum ada, UI
  memberi tahu bahwa daftarnya baru tersimpan lokal **dan** menulis cadangan
  ke `config.json` (`sweep_watchlist`).
- `AGENTS.md` dan `DEPLOY.md` diperbarui: alert Telegram kembali **sah khusus
  untuk page 🌊 Sweep** (keputusan produk eksplisit user), sementara mesin
  alert era Holder tetap tidak dihidupkan kembali.

## 2026-10-09 — Bundler+Phishing tidak lagi menyaring pool

Permintaan user: *"filter untuk bundler dan phising hapus saja, jadi tetap lolos meskipun bundler dan phising besar"*.

- Menghapus Bundler+Phishing GMGN dari seluruh keputusan kelolosan. Persentase
  tinggi, data tidak valid, maupun report GMGN yang gagal dibaca tidak lagi
  mengeluarkan kandidat dari tabel utama.
- Mempertahankan kolom Bundler+Phishing sebagai informasi; nilai tinggi hanya
  diberi penanda risiko merah statis, bukan status gagal atau animasi berkedip.
- Memastikan baris yang dulu tersimpan di `pool dilewati` hanya karena gate
  Bundler+Phishing kembali ke tabel utama dari cache, selama memenuhi filter
  pool lainnya.
- RugCheck dan tax/dividend tetap berjalan untuk semua baris yang memenuhi
  filter pool, tanpa bergantung pada hasil Bundler+Phishing.

## 2026-09-28 — Bundler+Phishing menjadi gate final dengan batas 40%

Permintaan user: *"kita perbesar batas bundler + phising menjadi 40% maksimal"* dan *"filter terakhir kelolosan adalah di f/v dan di bundler"*.

- Mengubah batas gabungan Bundler+Phishing GMGN menjadi **40% maksimal**;
  tepat 40% lolos, sedangkan di atas 40% tidak masuk tabel utama.
- Mengembalikan Bundler+Phishing sebagai filter final setelah F/V. Laporan
  yang tidak terbaca juga fail-closed agar tidak dianggap aman tanpa data.
- Pool yang gagal gate final tetap masuk **pool dilewati** untuk transparansi,
  dan kolom Bundler+Phishing-nya menjadi **bold merah menyala berkedip**.
- Cache laporan lama yang masih memakai batas 25% diinvalidasi otomatis.

## 2026-09-28 — Bundler+Phishing untuk pool dilewati dan lantai F/V 5×

Permintaan user: *"Bundler+Phishing yang ada di pool disembunyikan juga harus di fetch datanya"* dan *"syarat pool yang masuk kriteria ... minimal 5x F/V"*.

- Tabel utama tetap mensyaratkan **F/V ≥ 10×**.
- Pool dengan **F/V 5× sampai <10×** tetap masuk listing **pool dilewati** dan sekarang ikut mengambil data **Bundler+Phishing GMGN**.
- Pool dengan **F/V < 5×** dibuang total dari card (tidak masuk tabel utama maupun pool dilewati) agar hanya kandidat minimal yang diperkaya data pihak ketiga.
- Fetch Bundler+Phishing dibatch untuk baris utama + baris dilewati supaya mint duplikat tetap satu request.

## 2026-09-28 — F/V minimal 10× dan batas Token:SOL dihapus total

Permintaan user: *"filter batasan perbandingan token : sol hilangkan lagi"* dan
*"ganti minimal f/v ke 10x minimal"*.

- Menaikkan ambang F/V Best Pool dari **2× menjadi 10×** (inklusif) untuk
  tabel utama. Catatan: lanjutan pada hari yang sama menetapkan lantai kandidat
  **5×**, sehingga F/V 5× sampai <10× masuk listing "pool dilewati".
- Menghapus seluruh sisa batas perbandingan Token:SOL: konstanta
  `BEST_SOL_TOKEN_MAX_RATIO`, `BEST_TOKEN_SOL_MIN_RATIO`,
  `BEST_TOKEN_SOL_RATIO_LIMIT_LABEL`, isi `row_liquidity_distribution_gap`
  (kini stub yang selalu kosong), dan kategori alasan gugur token:SOL.
- Kolom **Token:SOL** tetap ada sebagai informasi (label + tooltip presisi
  penuh), tanpa ambang apa pun.
- Tooltip/caption UI diselaraskan ke angka 10×.

## 2026-09-27 — F/V 3× dan gate Bundler+Phishing

- Menurunkan minimum F/V Best Pool dari **5× menjadi 3×** (inklusif).
- Menghapus Token:SOL sebagai filter; kolom dan nilai USD resminya tetap
  ditampilkan sebagai informasi pada pool lolos maupun pool dilewati.
- Mengganti filter terakhir menjadi statistik GMGN **Bundler +
  Phishing/Entrapment ≤ 25%**. Tepat 25% lolos; di atas 25% atau data wajib
  tidak terbaca masuk tabel pool dilewati.
- RugCheck dan tax/dividend hanya dijalankan setelah gate risiko GMGN lolos.

## 2026-09-27 — Token:SOL pada pool dilewati

- Baris yang masih tersedia lewat tombol **pool dilewati** sekarang ikut
  mengambil detail resmi Meteora dan menampilkan nilai **Token:SOL**.
- Fetch tambahan hanya untuk baris dilewati yang belum memiliki laporan
  distribusi; hasilnya murni informasi dan tidak menjadi jalur lolos alternatif.
- Jika detail gagal, sel tetap `—` dan pool tetap berada di tabel dilewati.

## 2026-09-27 — deteksi bundler token

Permintaan user: *"bisakah kamu deteksi bundler untuk token yang kita scan?"*

- Menambahkan kolom **Bundler** untuk pool yang lolos scan.
- Sumbernya statistik per-token GMGN
  `top_bundler_trader_percentage` (porsi supply yang diperdagangkan wallet
  yang diklasifikasikan GMGN sebagai bundler), dilengkapi konteks dev dan
  sniper bila tersedia.
- Klasifikasi informasi: `< 5%` rendah, `5%–<15%` waspada, dan `≥ 15%`
  berisiko. Data gagal/hilang ditulis `—`, tidak ditebak dan tidak menyaring
  pool.
- Request berjalan paralel dan memakai cache 15 menit; tabel utama kini 16
  kolom dan tetap dapat digeser horizontal di ponsel.

## 2026-09-27 — klarifikasi batas distribusi SOL

Permintaan user: *"maksimal SOL-nya adalah 2× token."*

- Membalik gate distribusi akhir menjadi **nilai USD SOL ≤ 2× nilai USD token**.
- Batas **token:SOL 1:2** tetap inklusif; **1:1.5** dan saldo yang lebih
  token-heavy lolos, sedangkan **1:6.52** gagal karena sisi SOL melebihi 2×.
- Menyelaraskan tooltip, teks tabel, ringkasan hasil, checklist, README, dan
  regression test dengan arti batas maksimum tersebut.

## 2026-09-26 — perapihan kolom tabel Best Pool

Permintaan user:

1. *"hapus saja tombol copy hawkfi link dari kolom"*
2. *"hapus juga kolom strategy dan logika deteksi strategy apa yang dipakai"*
3. *"Token:SOL kolom ini taruh dikanan LPs, lalu pakai 1 angka aja dibelakang koma"*

Yang dikerjakan:

- Menghapus tombol 📋 **copy link HawkFi** dari kolom Pool (`links.hawkfi_copy_html`
  beserta seluruh JS clipboard-nya dan CSS `.hawkfi-copy-btn`). Kolom Pool kini
  hanya berisi tautan 🌊Meteora, 🦅HawkFi, dan 🫧 Bubble Map.
- Menghapus kolom **STRATEGY** dan seluruh logika deteksinya:
  `gmgn_liquidity.row_strategy`, `strategy_for_liquidity`,
  `row_total_liquidity_usd`, konstanta `STRATEGY_LIQ_HIGH` / `STRATEGY_LIQ_LOW` /
  `STRATEGY_DIVIDEND`, sel `best_pool_ui._strategy_cell(_html)`, dan CSS
  `.bp-strategy-range`. Ambang $500K kembali hanya mengatur warna angka
  likuiditas kolom RugCheck. Kolom **TAX/DIVIDEND** tetap ada (informasi) dan
  kini menjadi kolom paling kanan tabel utama.
- Memindahkan kolom **Token:SOL** ke kanan **LPs** (indeks 6) dan membulatkan
  labelnya menjadi **1 angka di belakang koma** (`1:6.5`; nol di ekor dipangkas
  sehingga rasio bulat tetap `1:2`). Teks alasan gugur dan tooltip sel memakai
  `liquidity_distribution_label(row, decimals=4)` agar rasio dekat boundary
  (`1:1.9996`) tidak terbaca kontradiktif.
- Jumlah kolom: tabel utama **15**, tabel "▶ N pool dilewati" **14**
  (tanpa TAX/DIVIDEND). Lebar `nth-child` CSS disesuaikan; tabel tetap satu
  tabel utuh yang digeser horizontal di ponsel.

## 2026-09-26 — penyederhanaan aplikasi

- Menghapus seluruh wallet-depth Holder subsystem:
  - halaman dan UI scan
  - analisis, history, chronology, status, dan store JSON
  - scanner terjadwal, workflow, dan cron artifacts
  - Telegram/alert settings/context
  - tautan dan routing internal Holder
  - enrichment Holder dari Best Pool
- Menghapus halaman TEMP beserta Watchlist Meteora dan Scan Holder UI.
- Menghapus modul lama yang bergantung pada store Holder/TEMP, termasuk LP watchlist detail dan pre-pump/accumulation surfaces.
- Mempertahankan `watchlist.py`, Helius request infrastructure, dan CVD tooling yang masih independen dari Holder.
- Mengubah Best Pool menjadi pipeline pool/market saja: cheap gates → official Meteora distribution gate → optional GMGN/RugCheck/tax.
- Menghapus dust-derived sorting/output dan progress Holder dari Best Pool.
- Memperbaiki tampilan ponsel: semua 15 kolom dan header Best Pool tetap ada dalam baris ringkas yang dapat digeser horizontal; tidak ada card wrapping atau kolom tersembunyi.

## Best Pool distribution rule

- Active TVL minimum: **$100K**.
- LP minimum: **100**.
- Tidak ada POOL BARU atau jalur lolos alternatif.
- Gate distribusi adalah filter terakhir setelah semua cheap checks.
- Aturan batas rasio ini **dihapus total pada 2026-09-28**: token:SOL kini
  murni informasi, berapa pun rasionya tidak pernah menggugurkan pool.
- Nilai berasal dari official Meteora pool details: amount × USD price.

## 2026-11-11 — Scan Best Pool: filter 12H baru, watchlist dan Cek LP Keluar dihapus

- Watchlist (termasuk tambah manual dari CA), riwayat net deposit, alert watchlist (`pool-flow-watch.yml`), halaman dan tool 🚪 Cek LP Keluar dihapus atas permintaan user.
- Filter Scan Best Pool diganti total (timeframe 12H): fee tier ≥ 2%, open positions ≥ 50, TVL ≥ $5.000, volatility ≥ 5%, Fee/Active TVL ≥ 20%, in-range ≥ 50% dari open positions. Urut in-range terbesar.
- Alert best (tiap 30 menit) memakai filter yang sama dan tetap memberi nomor/tanda pool yang sudah pernah muncul.
- Verifikasi: 12 pool dari respons Meteora 12H (fixture di `tests/test_pool_flow.py`) — hanya `BxyK` (Dacity-SOL, in-range 62,9%) dan `HcyY` (PUSSY-SOL, in-range 56,2%) yang lolos.

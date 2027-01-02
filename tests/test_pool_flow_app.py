# -*- coding: utf-8 -*-
"""Tes main app 🏆 Scan ALL (AppTest) dan tabel FEE PRINTER (24H) serta struktur workflow. Offline."""
import sys
import unittest
from pathlib import Path
from unittest import mock

import yaml
from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import pool_flow as pf  # noqa: E402
import pool_flow_scan_log as pfl  # noqa: E402
from tests.test_pool_flow import _fp, mirror_short  # noqa: E402

FEE_A = _fp("A" * 44, fa=8.0, vol=2.0, net=25_000.0, symbol="ALPHA", mint="A" * 44)  # selisih 0,00
FEE_B = _fp("B" * 44, fa=6.0, vol=3.0, net=10_000.0, symbol="BETA", mint="B" * 44)   # selisih 0,00
# Selisih +0,50 (di atas 0,1) dan net negatif: tidak masuk FEE PRINTER, dan RINGKASAN menyembunyikannya.
OUT_OF_RULE = _fp("O" * 44, fa=5.0, vol=6.0, net=-50_000.0, symbol="OUTX", mint="O" * 44)
OUT_OF_RULE["fee"] = OUT_OF_RULE["volume"] * 2.5 / 100.0
LISTING = [FEE_A, FEE_B, OUT_OF_RULE]


def _scan_result(rows=LISTING):
    return pf.scan_pools(listing=(rows, [], False), listing_short=mirror_short(rows))


class FeePrinterTableTest(unittest.TestCase):
    def test_tabel_memuat_kolom_fee_printer_baru(self):
        import pool_flow_ui as ui
        html = ui._fee_printer_table_html(pf.fee_printer_rows(_scan_result()["passing"]))
        header = html.split("<thead>", 1)[1].split("</thead>", 1)[0]
        for title in ("Fee/volume", "Selisih fee/volume − tarif", "Net deposit", "Volume 24H (pool)"):
            self.assertIn(title, header)
        for title in ("Volatility", "Fee/active TVL", "Fee/active TVL ÷ volatility"):
            self.assertNotIn(title, header)
        for title in ("Volume 12H", "Fee/TVL ÷ volatility", "Selisih fee/TVL", "Volatility 4H",
                      "Fee/TVL 4H", "Keseimbangan"):
            self.assertNotIn(title, header)

    def test_nilai_tampil_dengan_format_koma_dan_ringkas(self):
        import pool_flow_ui as ui
        html = ui._fee_printer_table_html(pf.fee_printer_rows(_scan_result()["passing"]))
        self.assertIn(">0,00%</td>", html)        # selisih ALPHA
        self.assertIn(">$25K</td>", html)         # net deposit ALPHA
        self.assertIn(">$10K</td>", html)         # net deposit BETA

    def test_urut_listing_saat_selisih_sama(self):
        import pool_flow_ui as ui
        html = ui._fee_printer_table_html(pf.fee_printer_rows(_scan_result()["passing"]))
        self.assertLess(html.index("ALPHA"), html.index("BETA"))  # selisih sama (0,00): urutan listing

    def test_pool_teratas_diberi_warna_kuning_tanpa_emoji(self):
        import pool_flow_ui as ui
        rows = pf.fee_printer_rows(_scan_result()["passing"])
        html = ui._fee_printer_table_html(rows, FEE_A["pool_address"])
        body = html.split("<tbody>", 1)[1].split("</tbody>", 1)[0].split("</tr>")
        alpha = next(r for r in body if FEE_A["pool_address"] in r)
        beta = next(r for r in body if FEE_B["pool_address"] in r)
        self.assertIn(ui.TOP_ROW_SOLID, alpha)
        self.assertNotIn(ui.TOP_ROW_SOLID, beta)
        self.assertNotIn("🔥", html)

    def test_tabel_hanya_memuat_baris_yang_diberikan(self):
        import pool_flow_ui as ui
        rows = [r for r in pf.fee_printer_rows(_scan_result()["passing"]) if r["symbol"] == "ALPHA"]
        html = ui._fee_printer_table_html(rows)
        self.assertIn("ALPHA", html)
        self.assertNotIn("BETA", html)

    def test_pool_di_luar_aturan_tidak_ada_di_tabel(self):
        import pool_flow_ui as ui
        html = ui._fee_printer_table_html(pf.fee_printer_rows(_scan_result()["passing"]))
        self.assertNotIn("OUTX", html)


class AppMainTest(unittest.TestCase):
    def setUp(self):
        import tempfile
        self._tmp = tempfile.TemporaryDirectory()
        self.state_path = Path(self._tmp.name) / "pool_flow_state.json"
        self._patches = [
            mock.patch.object(pf, "STATE_PATH", self.state_path),
            # tombol SCAN ALL di tes jangan menulis catatan ke berkas asli (pool_flow_scan_log.jsonl)
            mock.patch.object(pfl, "SCAN_LOG_PATH", Path(self._tmp.name) / "pool_flow_scan_log.jsonl"),
            mock.patch.object(pf, "fetch_listing",
                              side_effect=lambda *a, **k: (LISTING, [], False)),
        ]
        for p in self._patches:
            p.start()

    def tearDown(self):
        for p in self._patches:
            p.stop()
        self._tmp.cleanup()

    def _app(self):
        at = AppTest.from_file(str(ROOT / "app.py"), default_timeout=60)
        at.run()
        return at

    def _scan(self):
        at = self._app()
        next(b for b in at.button if b.label == "SCAN ALL").click().run()
        self.assertFalse(at.exception)
        return at

    def _body(self, at):
        parts = [str(node.value) for node in at.markdown]
        parts += [str(node.proto.srcdoc) for node in at.get("iframe")]
        return "\n".join(parts)

    def test_halaman_utama_hanya_scan_all(self):
        at = self._app()
        self.assertFalse(at.exception)
        self.assertIn("SCAN ALL", [b.label for b in at.button])
        body = self._body(at)
        self.assertNotIn("Watchlist", body)
        self.assertNotIn("Cek LP Keluar", body)

    def test_ringkasan_di_atas_tabel_dan_hanya_fee_printer(self):
        at = self._scan()
        summary = next(str(n.proto.srcdoc) for n in at.get("iframe")
                       if "Asal tabel" in str(n.proto.srcdoc))
        self.assertIn(">FEE PRINTER</span>", summary)
        self.assertIn(FEE_A["pool_address"], summary)
        self.assertIn(FEE_B["pool_address"], summary)
        self.assertNotIn(OUT_OF_RULE["pool_address"], summary)
        order = [str(m.value) for m in at.markdown]
        title = 'class="fee-printer-title">FEE PRINTER'
        idx = {key: next(i for i, v in enumerate(order) if key in v) for key in ("RINGKASAN", title)}
        self.assertLess(idx["RINGKASAN"], idx[title])

    def test_semua_tabel_tertutup_saat_dimuat(self):
        """Permintaan user (2026-12-31): semua tabel di halaman auto-close, kecuali RINGKASAN (tetap terbuka)."""
        at = self._scan()
        labels = [e.label for e in at.expander]
        for key in ("SELISIH BESAR 24H", "LAGI TRENDING Timeframe Kecil", "FEE PRINTER", "RIWAYAT RINGKASAN", "RIWAYAT SCAN MANUAL"):
            self.assertTrue(any(v.startswith(key) for v in labels), key)
        self.assertFalse(any(v.startswith("RINGKASAN") for v in labels), labels)
        self.assertTrue(all(not e.proto.expanded for e in at.expander), labels)
        self.assertIn("RINGKASAN", " ".join(str(m.value) for m in at.markdown))

    def test_lagi_trending_judul_timeframe_kecil(self):
        at = self._scan()
        labels = [e.label for e in at.expander]
        self.assertFalse(any(v.startswith("LAGI TRENDING") and "Timeframe Kecil" not in v for v in labels))

    def test_caption_dan_aturan_24h(self):
        at = self._scan()
        captions = " ".join(str(c.value) for c in at.caption)
        self.assertIn("Timeframe 24H", captions)
        self.assertNotIn("12H", captions)
        markdown = " ".join(str(m.value) for m in at.markdown)
        self.assertIn("fee/TVL ≥ 5 %", markdown)
        self.assertIn("fee/volume − tarif dasar ≤ +0,1", markdown)
        self.assertNotIn("net deposit tidak negatif", markdown)

    def test_judul_selisih_besar_terpisah_setelah_ringkasan(self):
        at = self._scan()
        labels = [e.label for e in at.expander]
        self.assertTrue(any(v.startswith("SELISIH BESAR 24H") for v in labels), labels)
        markdown = " ".join(str(m.value) for m in at.markdown)
        self.assertIn("RINGKASAN", markdown)

    def test_tombol_copy_ca_tepat_di_samping_hawkfi(self):
        at = self._scan()
        result = _scan_result()
        rows = pf.fee_printer_rows(result["passing"])
        excess = pf.excess_rows(result)
        doc = self._body(at)
        # satu tombol CA per baris tabel FEE PRINTER + satu per baris RINGKASAN + satu per baris SELISIH BESAR
        self.assertEqual(doc.count('class="copy-ca"'), 2 * len(rows) + len(excess))
        for row in rows:
            self.assertIn(f'data-ca="{row["mint"]}"', doc)
        self.assertRegex(doc, r'🦅HawkFi</a><button type="button" class="copy-ca" '
                              r'data-ca="[^"]+" onclick="copyCa\(this\)">📋 CA</button>')
        self.assertIn("navigator.clipboard.writeText", doc)
        self.assertNotIn("<script", str(at.markdown))

    def test_hasil_scan_berupa_tabel_html_dengan_scroll_horizontal(self):
        at = self._scan()
        body = self._body(at)
        self.assertIn("overflow-x:auto", body)
        self.assertIn("<table", body)
        self.assertIn("min-width:1100px", body)
        self.assertIn("Volume 24H (pool)", body)
        self.assertIn("Geser tabel ke kanan", " ".join(str(c.value) for c in at.caption))

    def test_keterangan_hasil_scan_di_paling_bawah(self):
        # Caption listing dan keterangan keamanan ada di bawah tabel FEE PRINTER (permintaan user, 2026-12-31).
        at = self._scan()
        order = []

        def walk(node):
            for child in getattr(node, "children", {}).values():
                if child.type in ("markdown", "caption"):
                    order.append((child.type, str(child.value)))
                walk(child)

        walk(at.main)
        listing = next(i for i, (t, v) in enumerate(order) if t == "caption" and v.startswith("Listing "))
        fee_printer = next(i for i, (t, v) in enumerate(order) if "urut Fee/TVL 24 jam" in v)
        geser = next(i for i, (t, v) in enumerate(order) if "Geser tabel" in v)
        self.assertGreater(listing, fee_printer)
        self.assertGreater(geser, fee_printer)
        self.assertLess(listing, len(order) - 1)

    def test_toggle_filter_12_jam_default_nyala(self):
        at = self._app()
        toggle = next(t for t in at.toggle if t.label == "Filter 12 jam")
        self.assertTrue(toggle.value)

    def test_toggle_mati_scan_hanya_24_jam(self):
        at = self._app()
        next(t for t in at.toggle if t.label == "Filter 12 jam").set_value(False).run()
        with mock.patch.object(pf, "fetch_listing", side_effect=lambda *a, **k: (LISTING, [], False)) as m:
            next(b for b in at.button if b.label == "SCAN ALL").click().run()
        self.assertFalse(at.exception)
        self.assertNotIn("12h", [c.kwargs.get("timeframe") for c in m.call_args_list])
        body = self._body(at)
        self.assertIn("Filter 12 jam mati", body)
        self.assertNotIn("lalu 12 jam", body)
        summary = next(str(n.proto.srcdoc) for n in at.get("iframe")
                       if "Asal tabel" in str(n.proto.srcdoc))
        self.assertNotIn("Fee/TVL 12 jam", summary.split("<thead>", 1)[1].split("</thead>", 1)[0])
        self.assertIn(FEE_A["pool_address"], summary)  # pool yang lolos 24 jam tetap tampil

    def test_satu_pool_per_koin_fee_tvl_tertinggi(self):
        low = _fp("P" * 44, fa=8.0, vol=2.0, symbol="COIN", mint="M" * 44)
        low["fee_tvl_ratio"] = 6.0
        high = _fp("Q" * 44, fa=8.0, vol=2.0, symbol="COIN", mint="M" * 44)
        high["fee_tvl_ratio"] = 9.0
        with mock.patch.object(pf, "fetch_listing", side_effect=lambda *a, **k: ([low, high], [], False)):
            at = self._app()
            next(b for b in at.button if b.label == "SCAN ALL").click().run()
        self.assertFalse(at.exception)
        # Tabel hasil saja (RINGKASAN dan FEE PRINTER). Riwayat scan manual tetap mencatat semua pool.
        log_markers = ("Waktu (UTC)", "Alasan gugur")  # tabel riwayat scan manual
        tables = [str(n.proto.srcdoc) for n in at.get("iframe")
                  if not any(marker in str(n.proto.srcdoc) for marker in log_markers)]
        body = "\n".join(tables)
        self.assertIn("Q" * 44, body)     # Fee/TVL 9 %: tampil
        self.assertNotIn("P" * 44, body)  # Fee/TVL 6 %: koin yang sama, disembunyikan

    def test_peringatan_listing_terpotong_muncul_hanya_bila_terpotong(self):
        at = self._app()
        with mock.patch.object(pf, "fetch_listing", side_effect=lambda *a, **k: (LISTING, [], True)):
            next(b for b in at.button if b.label == "SCAN ALL").click().run()
        self.assertTrue(any("Listing belum lengkap" in str(w.value) for w in at.warning))

    def test_tanpa_terpotong_tidak_ada_peringatan(self):
        at = self._scan()
        self.assertFalse(any("Listing belum lengkap" in str(w.value) for w in at.warning))

    def test_scan_tidak_menulis_state(self):
        self._scan()
        self.assertFalse(self.state_path.exists())

    def test_judul_hijau_dan_tanpa_tabel_lama(self):
        at = self._scan()
        markdown = " ".join(str(m.value) for m in at.markdown)
        self.assertIn('<span class="fee-printer-title">FEE PRINTER</span>', markdown)
        for gone in ("HIGH RISK", "VERY HIGH", "SPOT", "SLOW FEE PRINTER", "DETEKSI 4H",
                     "Log Aktivitas", "BEST POOL"):
            self.assertNotIn(gone, markdown + self._body(at), gone)

    def test_app_utama_tidak_mengimpor_watchlist_atau_lp_keluar(self):
        body = (ROOT / "app.py").read_text(encoding="utf-8").lower()
        for forbidden in ("sweep", "early", "lp_entry", "lp_exit", "best_pool_ui", "watchlist"):
            self.assertNotIn(forbidden, body, forbidden)


class WorkflowAndPagesTest(unittest.TestCase):
    def _load(self, rel):
        return yaml.safe_load((ROOT / rel).read_text(encoding="utf-8"))

    def test_alert_ringkasan_terjadwal_tiap_15_menit_tanpa_mode(self):
        best = self._load(".github/workflows/pool-flow-best.yml")
        self.assertEqual(best[True]["schedule"][0]["cron"], "7,22,37,52 * * * *")  # tiap 15 menit
        text = (ROOT / ".github/workflows/pool-flow-best.yml").read_text(encoding="utf-8")
        self.assertIn("scripts/pool_flow_alert.py", text)
        self.assertNotIn("--mode", text)
        self.assertIn("workflow_dispatch:", text)  # pemicu eksternal (cron luar) lewat API

    def test_workflow_watchlist_sudah_dihapus(self):
        self.assertFalse((ROOT / ".github/workflows/pool-flow-watch.yml").exists())

    def test_halaman_lp_keluar_dan_modulnya_sudah_dihapus(self):
        self.assertFalse((ROOT / "lp_exit_ui.py").exists())
        self.assertFalse((ROOT / "tools" / "lp_exit_check").exists())
        self.assertFalse(any("Cek_LP_Keluar" in p.name for p in (ROOT / "pages_archived").iterdir()))




class SummaryTableColumnsTest(unittest.TestCase):
    def test_ringkasan_memuat_fee_tier_fee_volume_dan_net_deposit(self):
        import pool_flow_ui as ui
        rows = pf.summary_rows(_scan_result())
        html = ui._summary_table_html(rows)
        header = html.split("<thead>", 1)[1].split("</thead>", 1)[0]
        for title in ("Fee tier", "Fee/volume", "Selisih fee/volume − tarif", "Net deposit", "Peringatan keamanan"):
            self.assertIn(title, header)
        self.assertNotIn("Fee/active TVL ÷ volatility", header)
        self.assertIn("Fee/TVL", header)
        self.assertIn(">2%</td>", html)        # fee tier ALPHA
        self.assertIn(">2,00%</td>", html)     # fee/volume ALPHA (fee_pct 2 → 2,00 %)
        self.assertIn(">$25K</td>", html)      # net deposit ALPHA

    def test_ringkasan_memuat_rincian_12_jam(self):
        import pool_flow_ui as ui
        rows = pf.summary_rows(_scan_result())
        # Kolom 12 jam hanya tampil bila saklar 12 jam menyala (dimatikan 2026-12-24).
        with mock.patch.object(pf, "FLOW_SHORT_RULE_ENABLED", True):
            html = ui._summary_table_html(rows)
        header = html.split("<thead>", 1)[1].split("</thead>", 1)[0]
        for title in ("Fee/TVL 12 jam", "Selisih fee/vol 12 jam"):
            self.assertIn(title, header)
        self.assertLess(header.index(">Fee/TVL</th>"), header.index(">Fee/TVL 12 jam</th>"))

    def test_ringkasan_tanpa_kolom_12_jam_saat_saklar_mati(self):
        import pool_flow_ui as ui
        with mock.patch.object(pf, "FLOW_SHORT_RULE_ENABLED", False):
            html = ui._summary_table_html(pf.summary_rows(_scan_result()))
        self.assertNotIn("12 jam", html.split("<thead>", 1)[1].split("</thead>", 1)[0])


class SummaryWarningTest(unittest.TestCase):
    def test_ringkasan_menampilkan_peringatan_keamanan(self):
        import pool_flow_ui as ui
        row = pf.evaluate_pool(_fp("K" * 44, fa=8.0, vol=2.0, symbol="KEEP"))
        row["warnings"] = ["top holders 25,00%"]
        html = ui._summary_table_html([(row, pf.SUMMARY_LABEL)])
        self.assertIn("top holders 25,00%", html)
        clean = pf.evaluate_pool(_fp("L" * 44, fa=8.0, vol=2.0, symbol="LEAN"))
        clean["warnings"] = []
        self.assertIn(">—</td>", ui._summary_table_html([(clean, pf.SUMMARY_LABEL)]))


class SummarySelisihTest(unittest.TestCase):
    def test_ringkasan_menampilkan_selisih_fee_volume(self):
        import pool_flow_ui as ui
        raw = _fp("S" * 44, fa=8.0, vol=2.0, symbol="SELI")
        raw["fee"] = raw["volume"] * 2.39 / 100.0  # fee/volume 2,39 %, tarif dasar 2,0 %
        row = pf.evaluate_pool(raw)
        html = ui._summary_table_html([(row, pf.SUMMARY_LABEL)])
        self.assertIn("0,39%", html)


class SummarySelisihBesarDihapusTest(unittest.TestCase):
    """Sejak 2026-12-12 SELISIH BESAR dihapus dari RINGKASAN (permintaan user). Peringatan blokir tetap."""

    def test_ringkasan_tanpa_selisih_besar_dan_peringatan_blokir_tetap(self):
        import pool_flow_ui as ui
        from tests.test_pool_flow import _row, _scan
        big = _row("H" * 44, "ANSEM", fee=2.0, vol=2.0, fa=10.0, net=20_000.0)
        big["fee"] = big["volume"] * 2.79 / 100.0
        big["fee_tvl_ratio"] = 9.0
        big["token_x"]["top_holders_pct"] = 57.8
        result = _scan([big])
        rows = pf.summary_table_rows(result)
        self.assertEqual(rows, [])
        self.assertNotIn("SELISIH BESAR", ui._summary_table_html(rows))
        blocked = pf.evaluate_pool(big)
        html = ui._summary_table_html([(blocked, pf.SUMMARY_LABEL)])
        self.assertIn("top holders &gt; 30%", html)


class SummaryTvlColumnTest(unittest.TestCase):
    """RINGKASAN: kolom TVL tepat di kanan Net deposit, sebelum Fee/TVL (permintaan user, 2026-12-13)."""

    def test_tvl_di_kanan_net_deposit(self):
        import pool_flow_ui as ui
        row = pf.evaluate_pool(_fp("T" * 44, fa=8.0, vol=2.0, symbol="TVLX"))
        headers = ui._summary_headers()
        self.assertEqual(headers[headers.index("Net deposit") + 1], "TVL")
        self.assertEqual(headers[headers.index("TVL") + 1], "Fee/TVL")
        html = ui._summary_table_html([(row, pf.SUMMARY_LABEL)])
        self.assertIn(pf.fmt_usd(row["tvl"]), html)
        self.assertLess(html.index(pf.fmt_usd(row["net_deposits"])), html.index(pf.fmt_usd(row["tvl"])))


class ExcessTableUiTest(unittest.TestCase):
    """SELISIH BESAR di halaman: tabel terpisah dengan kolom dan alasan keamanan (permintaan user, 2026-12-13)."""

    def test_tabel_terpisah_dengan_kolom_dan_peringatan(self):
        import pool_flow_ui as ui
        from tests.test_pool_flow import _fp as row_fp, _scan as scan
        ok = row_fp("K" * 44, fa=8.0, vol=2.0, symbol="BIGOK", mint="K" * 44)
        ok["fee"] = ok["volume"] * 2.5 / 100.0
        ok["token_x"]["top_holders_pct"] = 20.0  # peringatan saja, tidak diblokir
        html = ui._excess_table_html(pf.excess_rows(scan([ok])))
        for header in ("Selisih fee/volume − tarif", "Peringatan keamanan", "Net deposit"):
            self.assertIn(header, html)
        self.assertIn("BIGOK", html)
        self.assertIn("top holders " + pf.fmt_pct(20.0), html)


class FeePrinter12hTableUiTest(unittest.TestCase):
    """Kolom 12 jam hanya ada bila saklar 12 jam menyala (dimatikan 2026-12-24)."""

    def setUp(self):
        patcher = mock.patch.object(pf, "FLOW_SHORT_RULE_ENABLED", True)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_tabel_fee_printer_memuat_kolom_12_jam(self):
        import pool_flow_ui as ui
        html = ui._fee_printer_table_html(pf.fee_printer_rows(_scan_result()["passing"]))
        header = html.split("<thead>", 1)[1].split("</thead>", 1)[0]
        self.assertIn("Fee/TVL 12 jam", header)
        self.assertIn("Selisih fee/vol 12 jam", header)
        self.assertLess(header.index(">Fee/TVL</th>"), header.index(">Fee/TVL 12 jam</th>"))
        self.assertIn("Selisih fee/vol 12 jam", header)
        self.assertNotIn("Fee/volume 12 jam", header)
        self.assertNotIn("Volume 12 jam", header)
        self.assertNotIn("Fee 12 jam", header)

    def test_nilai_12_jam_tampil_di_tabel(self):
        import pool_flow_ui as ui
        html = ui._fee_printer_table_html(pf.fee_printer_rows(_scan_result()["passing"]))
        body = html.split("<tbody>", 1)[1]
        item = pf.fee_printer_rows(_scan_result()["passing"])[0]
        self.assertIn(">" + pf.fmt_pct2(pf.short_fee_tvl(item)) + "</td>", body)


class FeePrinterShortInfoTest(unittest.TestCase):
    """Permintaan user (2026-12-31): tabel FEE PRINTER memuat kolom Fee/TVL 12 jam dan selisih fee/volume 12 jam
    sebagai info, tanpa saklar 12 jam menyala. Kolom ini tidak menyaring pool."""

    def test_header_12_jam_tampil_tanpa_saklar(self):
        import pool_flow_ui as ui
        with mock.patch.object(pf, "FLOW_SHORT_RULE_ENABLED", False):
            html = ui._fee_printer_table_html(pf.fee_printer_rows(_scan_result()["passing"]))
        header = html.split("<thead>", 1)[1].split("</thead>", 1)[0]
        self.assertIn("Fee/TVL 12 jam", header)
        self.assertIn("Selisih fee/vol 12 jam", header)
        self.assertLess(header.index(">Fee/TVL</th>"), header.index(">Fee/TVL 12 jam</th>"))

    def test_ringkasan_tetap_tanpa_kolom_12_jam_saat_saklar_mati(self):
        import pool_flow_ui as ui
        with mock.patch.object(pf, "FLOW_SHORT_RULE_ENABLED", False):
            html = ui._summary_table_html(pf.summary_rows(_scan_result()))
        self.assertNotIn("12 jam", html.split("<thead>", 1)[1].split("</thead>", 1)[0])

    def test_pool_tanpa_listing_12_jam_tampil_strip(self):
        import pool_flow_ui as ui
        rows = pf.fee_printer_rows(_scan_result()["passing"])
        row = dict(rows[0])
        row["short"] = None
        cells = ui._fp_short_cells(row)
        self.assertEqual(cells, ["—", "—"])


if __name__ == "__main__":
    unittest.main()

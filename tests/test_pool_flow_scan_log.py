import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import pool_flow as pf  # noqa: E402
import pool_flow_scan_log as pfl  # noqa: E402
import pool_flow_ui as ui  # noqa: E402
from tests.test_pool_flow import _fp, mirror_short  # noqa: E402

ALPHA = _fp("A" * 44, fa=8.0, vol=2.0, net=25_000.0, symbol="ALPHA", mint="A" * 44)
OUTX = _fp("O" * 44, fa=5.0, vol=6.0, net=-50_000.0, symbol="OUTX", mint="O" * 44)
OUTX["fee"] = OUTX["volume"] * 2.5 / 100.0  # selisih di luar band (24 jam)


def _result(rows=(ALPHA, OUTX)):
    # Syarat 12 jam dimatikan sementara (2026-12-29); tes ini tidak menguji 12 jam.
    with mock.patch.object(pf, "FLOW_SHORT_RULE_ENABLED", False):
        return pf.scan_pools(listing=(list(rows), [], False), listing_short=mirror_short(list(rows)))


class ScanLogEntryTest(unittest.TestCase):
    def test_entry_memuat_ringkasan_dan_nilai_pool(self):
        with mock.patch.object(pf, "FLOW_SHORT_RULE_ENABLED", False):
            entry = pfl.scan_log_entry(_result(), source="manual")
        self.assertEqual(entry["source"], "manual")
        self.assertEqual(entry["fee_printer"], ["ALPHA"])
        self.assertEqual(entry["candidates"], 2)
        self.assertIn("scanned_at", _result())
        by_symbol = {p["symbol"]: p for p in entry["pools"]}
        self.assertTrue(by_symbol["ALPHA"]["fee_printer"])
        self.assertTrue(by_symbol["ALPHA"]["passes"])
        self.assertIsNotNone(by_symbol["ALPHA"]["excess"])
        self.assertFalse(by_symbol["OUTX"]["fee_printer"])
        self.assertTrue(by_symbol["OUTX"]["passes"])  # keamanan lolos, yang gugur syarat 24 jam
        self.assertTrue(by_symbol["ALPHA"]["rule_24h"])
        self.assertFalse(by_symbol["OUTX"]["rule_24h"])

    def test_entry_bisa_dijadikan_json(self):
        with mock.patch.object(pf, "FLOW_SHORT_RULE_ENABLED", False):
            entry = pfl.scan_log_entry(_result(), source="manual")
        json.dumps(entry, ensure_ascii=False, default=str)  # tidak boleh error


class AppendScanLogTest(unittest.TestCase):
    def test_tambah_baris_dan_batas_jumlah(self):
        with tempfile.TemporaryDirectory() as tmp, \
                mock.patch.object(pfl, "SCAN_LOG_CAP", 3), \
                mock.patch.object(pf, "FLOW_SHORT_RULE_ENABLED", False):
            path = Path(tmp) / "log.jsonl"
            for _ in range(5):
                self.assertTrue(pfl.append_scan_log(_result(), source="manual", path=path))
            lines = path.read_text(encoding="utf-8").splitlines()
            self.assertEqual(len(lines), 3)
            self.assertEqual(json.loads(lines[-1])["source"], "manual")

    def test_gagal_tulis_tidak_menghentikan_scan(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch("builtins.print"):
            # path berupa folder: penulisan gagal (OSError), tetapi fungsi tidak melempar error
            self.assertFalse(pfl.append_scan_log(_result(), source="manual", path=Path(tmp)))


class ManualScanTest(unittest.TestCase):
    def test_scan_manual_dicatat_dengan_sumber_manual(self):
        with tempfile.TemporaryDirectory() as tmp, \
                mock.patch.object(pfl, "SCAN_LOG_PATH", Path(tmp) / "log.jsonl"), \
                mock.patch.object(pf, "scan_pools", return_value=_result()), \
                mock.patch.object(pf, "FLOW_SHORT_RULE_ENABLED", False):
            result = ui.manual_scan()
            self.assertEqual(result["candidates"], 2)
            entries = [json.loads(line) for line in (Path(tmp) / "log.jsonl").read_text(encoding="utf-8").splitlines()]
            self.assertEqual([e["source"] for e in entries], ["manual"])


if __name__ == "__main__":
    unittest.main()


class ReadScanLogTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.path = Path(self._tmp.name) / "pool_flow_scan_log.jsonl"

    def tearDown(self):
        self._tmp.cleanup()

    def test_berkas_belum_ada_daftar_kosong(self):
        self.assertEqual(pfl.read_scan_log(self.path), [])

    def test_terbaru_dulu_dan_baris_rusak_dilewati(self):
        self.path.write_text('{"at": "1"}\nbukan json\n\n{"at": "2"}\n', encoding="utf-8")
        self.assertEqual([e["at"] for e in pfl.read_scan_log(self.path)], ["2", "1"])

    def test_batas_jumlah(self):
        self.path.write_text("".join(json.dumps({"at": str(i)}) + "\n" for i in range(10)), encoding="utf-8")
        entries = pfl.read_scan_log(self.path, limit=3)
        self.assertEqual([e["at"] for e in entries], ["9", "8", "7"])

    def test_tabel_scan_dan_pool_tampil_dan_di_escape(self):
        entry = pfl.scan_log_entry(_result(), source="manual")
        entry["pools"][0]["symbol"] = "<b>X</b>"
        scans = ui._scan_log_table_html([entry], selected=0)
        self.assertIn(entry["at"], scans)
        self.assertNotIn("<b>X</b>", ui._scan_log_pool_table_html(entry))
        self.assertIn("&lt;b&gt;X&lt;/b&gt;", ui._scan_log_pool_table_html(entry))
        self.assertIn("Syarat 24 jam", ui._scan_log_pool_table_html(entry))


class ShortReasonLogTest(unittest.TestCase):
    """Alasan syarat 12 jam ikut tercatat di riwayat scan manual (permintaan user, 2026-12-31)."""

    def _scan(self, short_rows, short_errors=()):
        with mock.patch.object(pf, "FLOW_SHORT_RULE_ENABLED", True):
            return pf.scan_pools(listing=([ALPHA], [], False),
                                 listing_short=(list(short_rows), list(short_errors), False))

    def _pool(self, result, symbol="ALPHA"):
        with mock.patch.object(pf, "FLOW_SHORT_RULE_ENABLED", True):
            entry = pfl.scan_log_entry(result, source="manual")
        return next(p for p in entry["pools"] if p["symbol"] == symbol)

    def test_pool_tanpa_listing_12_jam_tercatat_alasannya(self):
        pool = self._pool(self._scan([]))
        self.assertFalse(pool["short_listed"])
        self.assertEqual(pool["short_reasons"], ["tidak ada di listing 12 jam"])
        self.assertTrue(pool["passes"])  # alasan 12 jam tidak mengubah keamanan/passes
        self.assertEqual(pool["reasons"], [])

    def test_fee_tvl_12_jam_rendah_tercatat(self):
        short = mirror_short([ALPHA])[0]
        short[0]["fee_tvl_ratio"] = 1.0  # di bawah 1,5 %
        pool = self._pool(self._scan(short))
        self.assertTrue(pool["short_listed"])
        self.assertEqual(pool["short_reasons"], ["Fee/TVL 12 jam 1,00 % di bawah 1,5 %"])
        self.assertAlmostEqual(pool["short_fee_tvl"], 1.0)

    def test_pool_lolos_12_jam_tanpa_alasan(self):
        pool = self._pool(self._scan(mirror_short([ALPHA])[0]))
        self.assertTrue(pool["short_listed"])
        self.assertEqual(pool["short_reasons"], [])

    def test_listing_12_jam_tidak_lengkap_bukan_pool_tidak_ada(self):
        pool = self._pool(self._scan([], short_errors=["gagal"]))
        self.assertEqual(pool["short_reasons"], ["listing 12 jam belum lengkap, tidak bisa dicek"])

    def test_saklar_mati_tidak_mencatat_alasan_12_jam(self):
        # Tombol Filter 12 jam mati: scan hanya 24 jam, tidak ada alasan 12 jam.
        result = pf.scan_pools(listing=([ALPHA], [], False), short_rule=False)
        entry = pfl.scan_log_entry(result, source="manual")
        self.assertFalse(entry["short_rule"])
        self.assertEqual(entry["pools"][0]["short_reasons"], [])
        self.assertEqual(entry["pools"][0]["short_fee_tvl"], None)

    def test_tabel_riwayat_menampilkan_kolom_dan_alasan_12_jam(self):
        html = ui._scan_log_pool_table_html({"pools": [self._pool(self._scan([]))]})
        self.assertIn("Fee/TVL 12 jam", html)
        self.assertIn("Selisih fee/volume 12 jam", html)
        self.assertIn("tidak ada di listing 12 jam", html)


class AlasanGugurTest(unittest.TestCase):
    """Setiap pool yang tidak masuk FEE PRINTER punya alasan gugur yang jelas (permintaan user, 2026-12-31)."""

    def _entry(self, rows, short_rows, rule_12h=True):
        with mock.patch.object(pf, "FLOW_SHORT_RULE_ENABLED", rule_12h):
            result = pf.scan_pools(listing=(list(rows), [], False),
                                   listing_short=(list(short_rows), [], False))
            return pfl.scan_log_entry(result, source="manual")

    def _by_symbol(self, entry):
        return {p["symbol"]: p for p in entry["pools"]}

    def _gugur(self, pool):
        return [*pool["reasons"], *pool["short_reasons"]]

    def test_selisih_24_jam_di_atas_batas_tercatat(self):
        hi = _fp("H" * 44, fa=8.0, vol=2.0, symbol="HIEXC")
        hi["fee"] = hi["volume"] * (2.0 + 0.5) / 100.0  # selisih +0,5
        entry = self._entry([hi], mirror_short([hi])[0])
        pool = self._by_symbol(entry)["HIEXC"]
        self.assertFalse(pool["fee_printer"])
        self.assertIn("selisih fee/volume − tarif +0,50 di atas batas +0,10", self._gugur(pool))

    def test_fee_tvl_24_jam_rendah_tercatat(self):
        low = _fp("L" * 44, fa=8.0, vol=2.0, symbol="LOWFTVL")
        low["fee_tvl_ratio"] = 3.0  # di bawah 5 %
        entry = self._entry([low], mirror_short([low])[0])
        pool = self._by_symbol(entry)["LOWFTVL"]
        self.assertFalse(pool["fee_printer"])
        self.assertIn("Fee/TVL 24 jam 3,00 % di bawah 5 %", self._gugur(pool))

    def test_volume_nol_tercatat(self):
        zero = _fp("Z" * 44, fa=0.0, vol=0.0, symbol="ZEROVOL")
        zero["volume"] = 0.0  # volume 24 jam nol: fee/volume tidak bisa dihitung
        zero["fee"] = 0.0
        entry = self._entry([zero], mirror_short([zero])[0])
        pool = self._by_symbol(entry)["ZEROVOL"]
        self.assertFalse(pool["fee_printer"])
        self.assertIn("volume 24 jam 0, fee/volume tidak bisa dihitung", self._gugur(pool))

    def test_selisih_12_jam_kosong_tercatat(self):
        ok = _fp("K" * 44, fa=8.0, vol=2.0, symbol="NOFEE12")
        short = mirror_short([ok])[0]
        short[0]["fee_pct"] = None  # tarif dasar 12 jam hilang
        entry = self._entry([ok], short)
        pool = self._by_symbol(entry)["NOFEE12"]
        self.assertFalse(pool["fee_printer"])
        self.assertIn("fee/volume 12 jam atau tarif dasar 12 jam kosong", self._gugur(pool))

    def test_setiap_pool_gugur_punya_alasan(self):
        hi = _fp("H" * 44, fa=8.0, vol=2.0, symbol="HIEXC")
        hi["fee"] = hi["volume"] * (2.0 + 0.5) / 100.0
        low = _fp("L" * 44, fa=8.0, vol=2.0, symbol="LOWFTVL")
        low["fee_tvl_ratio"] = 3.0
        zero = _fp("Z" * 44, fa=0.0, vol=0.0, symbol="ZEROVOL")
        ok = _fp("O" * 44, fa=8.0, vol=2.0, symbol="OK")
        rows = [hi, low, zero, ok]
        short_rows = [r for r in mirror_short(rows)[0] if r["pool_address"] != "O" * 44]  # OK tidak di listing 12 jam
        for rule_12h in (True, False):
            with self.subTest(rule_12h=rule_12h):
                entry = self._entry(rows, short_rows if rule_12h else [], rule_12h)
                for pool in entry["pools"]:
                    if not pool["fee_printer"]:
                        self.assertTrue(self._gugur(pool), f"{pool['symbol']} gugur tanpa alasan")


class RiwayatSatuPoolPerKoinTest(unittest.TestCase):
    """Riwayat scan manual hanya menampilkan satu pool per koin, Fee/TVL 24 jam tertinggi (permintaan user, 2026-01-02).

    Hanya tampilan: catatan tersimpan tetap lengkap.
    """

    def _entry(self, rows):
        with mock.patch.object(pf, "FLOW_SHORT_RULE_ENABLED", False):
            result = pf.scan_pools(listing=(list(rows), [], False), short_rule=False)
        return pfl.scan_log_entry(result, source="manual")

    def _pool(self, pool, fee_tvl, mint):
        row = _fp(pool, fa=8.0, vol=2.0, net=25_000.0, symbol="COIN", mint=mint)
        row["fee_tvl_ratio"] = fee_tvl
        return row

    def test_catatan_menyimpan_mint_pool(self):
        entry = self._entry([ALPHA])
        self.assertEqual(entry["pools"][0]["mint"], "A" * 44)

    def test_tabel_pool_menyembunyikan_koin_sama_yang_fee_tvl_lebih_rendah(self):
        entry = self._entry([self._pool("P" * 44, 6.0, "M" * 44), self._pool("Q" * 44, 9.0, "M" * 44)])
        html = ui._scan_log_pool_table_html(entry)
        self.assertIn("Q" * 44, html)
        self.assertNotIn("P" * 44, html)
        self.assertEqual(len(entry["pools"]), 2)  # data tersimpan tetap dua

    def test_kolom_fee_printer_satu_nama_per_koin(self):
        entry = self._entry([self._pool("P" * 44, 6.0, "M" * 44), self._pool("Q" * 44, 9.0, "M" * 44)])
        self.assertEqual(entry["fee_printer"], ["COIN", "COIN"])  # catatan asli tidak diubah
        self.assertEqual(ui._scan_log_fee_printer_names(entry), ["COIN"])
        self.assertIn(">COIN<", ui._scan_log_table_html([entry], selected=0))

    def test_catatan_lama_tanpa_mint_tidak_disaring(self):
        entry = self._entry([self._pool("P" * 44, 6.0, "M" * 44), self._pool("Q" * 44, 9.0, "M" * 44)])
        for pool in entry["pools"]:
            pool.pop("mint")
        self.assertEqual(len(ui._scan_log_fee_printer_names(entry)), 2)
        self.assertEqual(ui._scan_log_pool_table_html(entry).count("<tr"), 3)  # header + 2 baris

    def test_catatan_lama_tanpa_pools_memakai_daftar_tersimpan(self):
        self.assertEqual(ui._scan_log_fee_printer_names({"fee_printer": ["X", "", "Y"]}), ["X", "Y"])

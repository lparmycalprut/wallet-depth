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
        short[0]["fee_tvl_ratio"] = 2.0  # di bawah 2,5 %
        pool = self._pool(self._scan(short))
        self.assertTrue(pool["short_listed"])
        self.assertEqual(pool["short_reasons"], ["Fee/TVL 12 jam 2,00 % di bawah 2,5 %"])
        self.assertAlmostEqual(pool["short_fee_tvl"], 2.0)

    def test_pool_lolos_12_jam_tanpa_alasan(self):
        pool = self._pool(self._scan(mirror_short([ALPHA])[0]))
        self.assertTrue(pool["short_listed"])
        self.assertEqual(pool["short_reasons"], [])

    def test_listing_12_jam_tidak_lengkap_bukan_pool_tidak_ada(self):
        pool = self._pool(self._scan([], short_errors=["gagal"]))
        self.assertEqual(pool["short_reasons"], ["listing 12 jam belum lengkap, tidak bisa dicek"])

    def test_saklar_mati_tidak_mencatat_alasan_12_jam(self):
        with mock.patch.object(pf, "FLOW_SHORT_RULE_ENABLED", False):
            entry = pfl.scan_log_entry(self._scan([]), source="manual")
        self.assertEqual(entry["pools"][0]["short_reasons"], [])

    def test_tabel_riwayat_menampilkan_kolom_dan_alasan_12_jam(self):
        html = ui._scan_log_pool_table_html({"pools": [self._pool(self._scan([]))]})
        self.assertIn("Fee/TVL 12 jam", html)
        self.assertIn("Selisih fee/volume 12 jam", html)
        self.assertIn("tidak ada di listing 12 jam", html)

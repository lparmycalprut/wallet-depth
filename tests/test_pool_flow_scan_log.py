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

# -*- coding: utf-8 -*-
"""TVL minimal $5.000 sebagai syarat lokal (permintaan user, 2026-12-30). Bukan filter server."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import pool_flow as pf  # noqa: E402
import pool_flow_ui as ui  # noqa: E402
from tests.test_pool_flow import _fp, mirror_short  # noqa: E402


def _scan(rows):
    return pf.scan_pools(listing=(rows, [], False), listing_short=mirror_short(rows))


def _with_tvl(pool, symbol, tvl):
    row = _fp(pool, fa=8.0, vol=2.0, symbol=symbol, mint=pool)
    row["tvl"] = tvl
    return row


class ServerFilterTest(unittest.TestCase):
    def test_filter_server_tanpa_batas_tvl(self):
        text = pf.flow_server_filter()
        self.assertNotIn("&&tvl>=", text)
        self.assertNotIn("active_tvl", text)


class MinTvlRuleTest(unittest.TestCase):
    def test_konstanta_5000(self):
        self.assertEqual(pf.FLOW_MIN_TVL, 5_000)

    def test_di_bawah_5000_disembunyikan_dengan_alasan(self):
        item = pf.evaluate_pool(_with_tvl("A" * 44, "KECIL", 4_999.0))
        self.assertFalse(item["passes"])
        self.assertIn("TVL di bawah $5.000", item["reasons"])

    def test_tepat_5000_lolos(self):
        item = pf.evaluate_pool(_with_tvl("B" * 44, "PAS", 5_000.0))
        self.assertTrue(item["passes"])
        self.assertNotIn("TVL di bawah $5.000", item["reasons"])

    def test_pool_kecil_tidak_tampil_di_tabel_mana_pun(self):
        small = _with_tvl("C" * 44, "KECIL2", 800.0)
        big = _with_tvl("D" * 44, "BESAR", 60_000.0)
        result = _scan([small, big])
        self.assertEqual([r["symbol"] for r in result["passing"]], ["BESAR"])
        self.assertNotIn("KECIL2", [r["symbol"] for r in pf.fee_printer_rows(result["passing"])])
        self.assertNotIn("KECIL2", [r[0]["symbol"] for r in pf.summary_rows(result)])
        self.assertNotIn("KECIL2", [r["symbol"] for r in pf.excess_rows(result)])

    def test_pool_kecil_tetap_tercatat_di_hasil_scan(self):
        result = _scan([_with_tvl("E" * 44, "CATAT", 1_200.0)])
        item = next(r for r in result["results"] if r["symbol"] == "CATAT")
        self.assertFalse(item["passes"])

    def test_tvl_kosong_tetap_gugur_sebagai_data_kosong(self):
        row = _with_tvl("F" * 44, "KOSONG", None)
        item = pf.evaluate_pool(row)
        self.assertFalse(item["passes"])
        self.assertIn("TVL", " ".join(item["reasons"]))

    def test_caption_menyebut_tvl_minimal(self):
        self.assertIn("TVL ≥ $5.000", ui._filter_caption())


if __name__ == "__main__":
    unittest.main()

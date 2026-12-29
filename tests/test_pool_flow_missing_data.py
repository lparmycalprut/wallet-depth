# -*- coding: utf-8 -*-
"""Pengaman: pool dengan data wajib yang kosong dari server tidak ditampilkan (permintaan user, 2026-12-29)."""
import copy
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import pool_flow as pf  # noqa: E402
from tests.test_pool_flow import _fp, mirror_short  # noqa: E402

GOOD = _fp("G" * 44, fa=8.0, vol=2.0, symbol="GOODX", mint="G" * 44)


def _broken(field_path, value=None):
    row = copy.deepcopy(_fp("B" * 44, fa=8.0, vol=2.0, symbol="BROKN", mint="B" * 44))
    target = row
    *parents, last = field_path
    for key in parents:
        target = target[key]
    if value is None and last in target:
        target[last] = None
    else:
        target.pop(last, None)
    return row


def _scan(rows):
    return pf.scan_pools(listing=(rows, [], False), listing_short=mirror_short(rows))


class MissingDataRuleTest(unittest.TestCase):
    def test_pool_lengkap_lolos(self):
        self.assertEqual(pf.missing_required_data(pf.evaluate_pool(GOOD)), [])
        self.assertTrue(pf.evaluate_pool(GOOD)["passes"])

    def test_data_kosong_gugur_dengan_alasan(self):
        cases = [
            (("avg_fee",), "avg fee"),
            (("tvl",), "TVL"),
            (("net_deposits",), "net deposit"),
            (("avg_volume",), "avg volume"),
            (("fee_tvl_ratio",), "fee/TVL"),
            (("fee_pct",), "tarif fee"),
            (("volume",), "volume 24 jam"),
            (("fee",), "fee 24 jam"),
        ]
        for field, label in cases:
            with self.subTest(field=field):
                item = pf.evaluate_pool(_broken(field, value=None))
                self.assertFalse(item["passes"])
                self.assertIn(label, " ".join(item["reasons"]))
                self.assertIn("data kosong dari server", " ".join(item["reasons"]))

    def test_simbol_kosong_gugur(self):
        row = _fp("S" * 44, fa=8.0, vol=2.0, symbol="", mint="S" * 44)
        row["token_x"]["symbol"] = None
        item = pf.evaluate_pool(row)
        self.assertFalse(item["passes"])
        self.assertIn("symbol token", " ".join(item["reasons"]))

    def test_peringatan_opsional_kosong_tetap_lolos(self):
        row = copy.deepcopy(GOOD)
        row["token_x"].pop("top_holders_pct", None)
        row["token_x"].pop("dev_balance_pct", None)
        item = pf.evaluate_pool(row)
        self.assertTrue(item["passes"])
        self.assertEqual(item["warnings"], [])

    def test_scan_hanya_menampilkan_pool_lengkap(self):
        broken = _broken(("avg_fee",), value=None)
        result = _scan([GOOD, broken])
        symbols = [r["symbol"] for r in result["passing"]]
        self.assertEqual(symbols, ["GOODX"])
        self.assertNotIn("BROKN", [r["symbol"] for r in pf.fee_printer_rows(result["passing"])])
        self.assertNotIn("BROKN", [r[0]["symbol"] for r in pf.summary_rows(result)])
        self.assertNotIn("BROKN", [r["symbol"] for r in pf.excess_rows(result)])
        # tetap tercatat di results (untuk catatan scan), dengan alasan gugurnya
        broken_item = next(r for r in result["results"] if r["symbol"] == "BROKN")
        self.assertFalse(broken_item["passes"])


if __name__ == "__main__":
    unittest.main()

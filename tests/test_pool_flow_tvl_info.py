# -*- coding: utf-8 -*-
"""TVL hanya info (permintaan user, 2026-12-30): bukan filter, peringatan merah di bawah $1.000."""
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


class TvlNotFilterTest(unittest.TestCase):
    def test_filter_server_tanpa_klausa_tvl(self):
        self.assertNotIn("&&tvl>=", pf.flow_server_filter())
        self.assertNotIn("active_tvl", pf.flow_server_filter())  # tanpa batas TVL aktif (2026-12-30)

    def test_tvl_rendah_tetap_lolos_dan_tampil(self):
        row = _fp("L" * 44, fa=8.0, vol=2.0, symbol="LOWT", mint="L" * 44)
        row["tvl"] = 500.0
        result = _scan([row])
        self.assertEqual([r["symbol"] for r in result["passing"]], ["LOWT"])
        self.assertEqual([r["symbol"] for r in pf.fee_printer_rows(result["passing"])], ["LOWT"])


class TvlWarningTest(unittest.TestCase):
    def test_ambang_peringatan(self):
        self.assertTrue(pf.tvl_below_warning(999.99))
        self.assertTrue(pf.tvl_below_warning(0))
        self.assertFalse(pf.tvl_below_warning(1000.0))
        self.assertFalse(pf.tvl_below_warning(None))

    def test_sel_tvl_merah_di_bawah_1k(self):
        html = ui._tvl_cell_html(500.0)
        self.assertIn("color:#dc2626", html)
        self.assertIn("⚠", html)
        self.assertIn(pf.fmt_usd(500.0), html)

    def test_sel_tvl_normal_tanpa_merah(self):
        html = ui._tvl_cell_html(50_000.0)
        self.assertNotIn("color:#dc2626", html)
        self.assertNotIn("⚠", html)
        self.assertEqual(html, pf.fmt_usd(50_000.0))

    def test_tabel_fee_printer_dan_ringkasan_menandai_tvl_rendah(self):
        row = _fp("M" * 44, fa=8.0, vol=2.0, symbol="MERAH", mint="M" * 44)
        row["tvl"] = 800.0
        result = _scan([row])
        fee_html = ui._fee_printer_table_html(pf.fee_printer_rows(result["passing"]))
        self.assertIn("color:#dc2626", fee_html)
        summary_html = ui._summary_table_html(pf.summary_rows(result))
        self.assertIn("color:#dc2626", summary_html)

    def test_tabel_normal_tanpa_merah(self):
        row = _fp("N" * 44, fa=8.0, vol=2.0, symbol="NORMAL", mint="N" * 44)
        result = _scan([row])
        self.assertNotIn("color:#dc2626", ui._fee_printer_table_html(pf.fee_printer_rows(result["passing"])))


if __name__ == "__main__":
    unittest.main()

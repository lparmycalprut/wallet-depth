# -*- coding: utf-8 -*-
"""Kolom yang kosong di semua baris tidak ditampilkan (permintaan user, 2026-12-29)."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import pool_flow_ui as ui  # noqa: E402


class DropEmptyColumnsTest(unittest.TestCase):
    def test_kolom_kosong_semua_baris_dibuang(self):
        headers = ["Token", "TVL", "Holders", "Net"]
        body = [(["A", "$1", "—", "<span>—</span>"], False), (["B", "$2", "—", "&nbsp;"], True)]
        html = ui._table_html(headers, body, "red")
        self.assertIn(">TVL<", html)
        self.assertNotIn("Holders", html)
        self.assertNotIn(">Net<", html)

    def test_kolom_dengan_satu_nilai_tetap_tampil(self):
        headers = ["Token", "Holders"]
        body = [(["A", "—"], False), (["B", "1.500"], False)]
        self.assertIn("Holders", ui._table_html(headers, body, "red"))

    def test_kolom_token_selalu_tampil(self):
        html = ui._table_html(["Token", "X"], [(["", "—"], False)], "red")
        self.assertIn(">Token<", html)
        self.assertNotIn(">X<", html)

    def test_align_ikut_kolom_yang_tersisa(self):
        headers = ["Token", "Kosong", "Nilai"]
        body = [(["A", "—", "1"], False)]
        html = ui._table_html(headers, body, "red", align=["left", "right", "right"])
        self.assertNotIn("Kosong", html)
        self.assertIn("text-align:right;", html)

    def test_tabel_fee_printer_tanpa_data_rata_rata_tidak_tampil(self):
        row = {"symbol": "PILLY", "pool": "P" * 44, "pool_name": "PILLY-SOL", "mint": "M" * 44,
               "fee_tier": 1.0, "tvl": 50_000.0, "fee_tvl": 3.5, "net_deposits": None,
               "avg_volume": None, "activity": {"volume": None}, "warnings": [], "fee_volume": None}
        html = ui._fee_printer_table_html([row], None, "red")
        self.assertIn("PILLY", html)
        self.assertNotIn("Avg volume/menit (pool)", html)
        self.assertNotIn("Volume 24H (pool)", html)
        self.assertNotIn("Peringatan keamanan", html)


if __name__ == "__main__":
    unittest.main()

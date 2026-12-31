# -*- coding: utf-8 -*-
"""Tabel LAGI TRENDING (permintaan user, 2026-12-31): kandidat SELISIH BESAR dengan selisih minimal +0,25
di 30 menit, 1 jam, dan 4 jam (ketiganya wajib). Offline: data timeframe lewat fungsi tiruan."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import pool_flow as pf  # noqa: E402
from tests.test_pool_flow import _row, _scan  # noqa: E402

A = "A" * 44
B = "B" * 44
C = "C" * 44


def _pool(pool, symbol, excess, *, volume=1_000.0, mint_authority=None, fee_tvl=10.0):
    """Baris 24 jam dengan selisih fee/volume − tarif dasar (2 %) sebesar ``excess`` dan Fee/TVL ``fee_tvl`` %."""
    row = _row(pool, symbol, fee=2.0, vol=2.0, fa=8.0, net=20_000.0, volume=volume, ftvl=fee_tvl)
    row["fee"] = volume * (2.0 + excess) / 100.0
    if mint_authority is not None:
        row["token_x"]["has_mint_authority"] = mint_authority
    return row


def _tf(pool, excess, *, volume=1_000.0):
    """Baris satu timeframe (30m/1h/4h) dengan selisih ``excess``."""
    row = _row(pool, "TF", fee=2.0, volume=volume)
    row["fee"] = volume * (2.0 + excess) / 100.0
    return row


def _result(rows):
    return _scan(rows)


def _fetcher(table, calls=None, fail=()):
    """Fungsi tiruan ``fetch_pool_row(pool, timeframe)``. ``table[(pool, tf)]`` = baris atau None (kosong).
    ``fail`` = pasangan (pool, tf) yang melempar error jaringan."""
    def fetch(pool, timeframe):
        if calls is not None:
            calls.append((pool, timeframe))
        if (pool, timeframe) in fail:
            raise OSError("jaringan putus")
        return table.get((pool, timeframe))
    return fetch


def _all_tf(pool, excess_30m, excess_1h, excess_4h):
    return {(pool, "30m"): _tf(pool, excess_30m), (pool, "1h"): _tf(pool, excess_1h),
            (pool, "4h"): _tf(pool, excess_4h)}


class TimeframeExcessTest(unittest.TestCase):
    def test_selisih_fee_volume_dikurangi_tarif(self):
        self.assertAlmostEqual(pf.timeframe_excess(_tf(A, 0.3)), 0.3)

    def test_volume_nol_tidak_bisa_dihitung(self):
        self.assertIsNone(pf.timeframe_excess(_tf(A, 0.3, volume=0.0)))


class TrendingRuleTest(unittest.TestCase):
    def test_tiga_timeframe_minimal_0_25_masuk(self):
        result = _result([_pool(A, "AAA", 0.5)])
        table = _all_tf(A, 0.3, 0.3, 0.4)
        pf.attach_trending(result, _fetcher(table))
        self.assertEqual([r["symbol"] for r in result["trending"]], ["AAA"])
        self.assertEqual(result["trending"][0]["trend"], {"30m": 0.3, "1h": 0.3, "4h": 0.4})
        self.assertEqual(result["trending_incomplete"], 0)

    def test_tepat_0_25_masuk_inklusif(self):
        result = _result([_pool(A, "AAA", 0.5)])
        pf.attach_trending(result, _fetcher(_all_tf(A, 0.3, 0.3, 0.25)))  # 4 jam tepat +0,25: masuk
        self.assertEqual([r["symbol"] for r in result["trending"]], ["AAA"])

    def test_di_bawah_0_25_gugur(self):
        result = _result([_pool(A, "AAA", 0.5)])
        pf.attach_trending(result, _fetcher(_all_tf(A, 0.3, 0.3, 0.24)))  # 4 jam +0,24: gugur
        self.assertEqual(result["trending"], [])

    def test_satu_timeframe_di_bawah_ambang_gugur(self):
        result = _result([_pool(A, "AAA", 0.5)])
        pf.attach_trending(result, _fetcher(_all_tf(A, 0.3, 0.05, 0.4)))  # 1 jam +0,05
        self.assertEqual(result["trending"], [])

    def test_satu_timeframe_negatif_gugur(self):
        result = _result([_pool(A, "AAA", 0.5)])
        pf.attach_trending(result, _fetcher(_all_tf(A, -0.19, 0.2, 0.4)))  # 30 menit negatif
        self.assertEqual(result["trending"], [])

    def test_data_timeframe_kosong_dihitung_tidak_lengkap(self):
        result = _result([_pool(A, "AAA", 0.5)])
        table = _all_tf(A, 0.3, 0.3, 0.4)
        del table[(A, "30m")]  # server tidak punya data 30 menit
        pf.attach_trending(result, _fetcher(table))
        self.assertEqual(result["trending"], [])
        self.assertEqual(result["trending_incomplete"], 1)

    def test_error_ambil_data_dihitung_tidak_lengkap_dan_pool_lain_tetap_tampil(self):
        result = _result([_pool(A, "AAA", 0.5), _pool(B, "BBB", 0.5)])
        table = {**_all_tf(B, 0.3, 0.3, 0.4)}  # A tidak ada datanya
        pf.attach_trending(result, _fetcher(table, fail={(A, "1h")}))
        self.assertEqual([r["symbol"] for r in result["trending"]], ["BBB"])
        self.assertEqual(result["trending_incomplete"], 1)


class TrendingCandidateTest(unittest.TestCase):
    def test_kandidat_hanya_selisih_besar_24_jam(self):
        """Pool dengan selisih 24 jam di bawah +0,25 tidak masuk kandidat, jadi tidak diambil datanya."""
        result = _result([_pool(A, "AAA", 0.05), _pool(B, "BBB", 0.5)])
        calls = []
        pf.attach_trending(result, _fetcher(_all_tf(B, 0.3, 0.3, 0.4), calls=calls))
        self.assertEqual({pool for pool, _ in calls}, {B})
        self.assertEqual(sorted(tf for _, tf in calls[:3]), ["1h", "30m", "4h"])
        self.assertEqual([r["symbol"] for r in result["trending"]], ["BBB"])

    def test_pool_diblokir_keamanan_tidak_dicek(self):
        result = _result([_pool(A, "AAA", 0.5, mint_authority=True), _pool(B, "BBB", 0.5)])
        calls = []
        pf.attach_trending(result, _fetcher(_all_tf(B, 0.3, 0.3, 0.4), calls=calls))
        self.assertEqual({pool for pool, _ in calls}, {B})

    def test_timeframe_diambil_persis_30m_1h_4h(self):
        result = _result([_pool(A, "AAA", 0.5)])
        calls = []
        pf.attach_trending(result, _fetcher(_all_tf(A, 0.3, 0.3, 0.4), calls=calls))
        self.assertEqual(calls, [(A, "30m"), (A, "1h"), (A, "4h")])
        self.assertEqual(pf.TREND_TIMEFRAMES, ("30m", "1h", "4h"))


class TrendingOrderTest(unittest.TestCase):
    def test_urut_selisih_terkecil_dari_ketiga_timeframe(self):
        result = _result([_pool(A, "AAA", 0.5, fee_tvl=12.0), _pool(B, "BBB", 0.9, fee_tvl=15.0),
                          _pool(C, "CCC", 0.6, fee_tvl=11.0)])
        table = {**_all_tf(A, 0.3, 0.3, 0.4), **_all_tf(B, 0.9, 0.8, 0.7), **_all_tf(C, 0.5, 0.6, 0.25)}
        pf.attach_trending(result, _fetcher(table))
        # Urut Fee/TVL 24 jam terbesar dulu (bukan selisih): B = 15 %, A = 12 %, C = 11 %
        self.assertEqual([r["symbol"] for r in result["trending"]], ["BBB", "AAA", "CCC"])


class TrendingTableTest(unittest.TestCase):
    def test_tabel_memuat_kolom_tiga_timeframe(self):
        import pool_flow_ui as ui
        result = _result([_pool(A, "AAA", 0.5)])
        pf.attach_trending(result, _fetcher(_all_tf(A, 0.3, 0.3, 0.4)))
        html = ui._trending_table_html(result["trending"])
        header = html.split("<thead>", 1)[1].split("</thead>", 1)[0]
        for title in ("Selisih 30 menit", "Selisih 1 jam", "Selisih 4 jam", "Selisih 24 jam"):
            self.assertIn(title, header)
        self.assertIn("AAA", html)

    def test_tabel_terpisah_dari_ringkasan_dan_alert(self):
        """LAGI TRENDING tidak mengubah ringkasan FEE PRINTER dan tidak masuk alert."""
        result = _result([_pool(A, "AAA", 0.5)])
        before = [r["symbol"] for r in pf.summary_rows(result)]
        pf.attach_trending(result, _fetcher(_all_tf(A, 0.3, 0.3, 0.4)))
        self.assertEqual([r["symbol"] for r in pf.summary_rows(result)], before)


class TrendingFeeTvlTest(unittest.TestCase):
    """Filter lokal LAGI TRENDING: Fee/TVL 24 jam minimal 10 % (inklusif), permintaan user 2026-12-31."""

    def test_fee_tvl_di_bawah_10_gugur_tanpa_ambil_data(self):
        result = _result([_pool(A, "AAA", 0.5, fee_tvl=9.9)])
        calls = []
        pf.attach_trending(result, _fetcher(_all_tf(A, 0.3, 0.3, 0.4), calls=calls))
        self.assertEqual(result["trending"], [])
        self.assertEqual(calls, [])  # tidak memakan permintaan API untuk timeframe
        self.assertEqual(result["trending_incomplete"], 0)

    def test_fee_tvl_tepat_10_masuk_inklusif(self):
        result = _result([_pool(A, "AAA", 0.5, fee_tvl=10.0)])
        pf.attach_trending(result, _fetcher(_all_tf(A, 0.3, 0.3, 0.4)))
        self.assertEqual([r["symbol"] for r in result["trending"]], ["AAA"])

    def test_fee_tvl_kosong_gugur(self):
        row = _pool(A, "AAA", 0.5)
        row["fee_tvl_ratio"] = None
        result = _result([row])
        pf.attach_trending(result, _fetcher(_all_tf(A, 0.3, 0.3, 0.4)))
        self.assertEqual(result["trending"], [])


class SummaryDisplayTest(unittest.TestCase):
    """LAGI TRENDING tampil di tabel RINGKASAN halaman (permintaan user, 2026-12-31), dengan label sendiri.
    Alert Telegram dan riwayat RINGKASAN tidak berubah."""

    D = "D" * 44  # pool FEE PRINTER: selisih 0,0 (di dalam band ±0,1)

    def _scan_with_trend(self):
        result = _result([_pool(self.D, "DDD", 0.0), _pool(A, "AAA", 0.5, fee_tvl=12.0),
                          _pool(B, "BBB", 0.5, fee_tvl=15.0)])
        table = {**_all_tf(A, 0.3, 0.3, 0.4), **_all_tf(B, 0.1, 0.3, 0.4)}  # B gugur di 30 menit
        pf.attach_trending(result, _fetcher(table))
        return result

    def test_fee_printer_dulu_lalu_lagi_trending_dengan_label(self):
        rows = pf.summary_display_rows(self._scan_with_trend())
        self.assertEqual([(r["symbol"], label) for r, label in rows],
                         [("DDD", "FEE PRINTER"), ("AAA", "LAGI TRENDING")])

    def test_telegram_dan_riwayat_tidak_memuat_lagi_trending(self):
        result = self._scan_with_trend()
        self.assertEqual([r["symbol"] for r, _ in pf.summary_rows(result)], ["DDD"])
        self.assertEqual([r["symbol"] for r, _ in pf.summary_table_rows(result)], ["DDD"])

    def test_tanpa_scan_manual_tidak_ada_lagi_trending(self):
        result = _result([_pool(self.D, "DDD", 0.0)])
        self.assertEqual([label for _, label in pf.summary_display_rows(result)], ["FEE PRINTER"])

    def test_pool_ganda_hanya_tampil_sekali(self):
        result = self._scan_with_trend()
        result["trending"].append(dict(result["trending"][0]))
        self.assertEqual(len(pf.summary_display_rows(result)), 2)

    def test_badge_lagi_trending_di_html_ringkasan(self):
        import pool_flow_ui as ui
        html = ui._summary_table_html(pf.summary_display_rows(self._scan_with_trend()))
        self.assertIn("LAGI TRENDING", html)
        self.assertIn("FEE PRINTER", html)


if __name__ == "__main__":
    unittest.main()

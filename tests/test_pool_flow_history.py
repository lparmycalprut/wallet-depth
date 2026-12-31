# -*- coding: utf-8 -*-
"""Riwayat RINGKASAN (permintaan user, 2026-12-12): pool masuk atau keluar dicatat. Offline.

Alasan keluar (permintaan user, 2026-12-31): pool yang keluar dicek ulang lewat data satu pool,
dan alasannya dibaca dari angka pool itu (bukan tebakan dari listing).
"""
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import pool_flow as pf  # noqa: E402
import pool_flow_history as pfh  # noqa: E402
from tests.test_pool_flow import _row, mirror_short  # noqa: E402

OK_A = "A" * 44
OK_B = "B" * 44
X = "X" * 44


def _fp_row(pool, symbol, *, ftvl=5.0, excess=0.0, net=20_000.0, holders=None):
    row = _row(pool, symbol, fee=2.0, vol=2.0, fa=8.0, net=net)
    row["fee"] = row["volume"] * (2.0 + excess) / 100.0  # tarif dasar 2 %
    row["fee_tvl_ratio"] = ftvl
    if holders is not None:
        row["token_x"]["top_holders_pct"] = holders
    return row


def _result(rows, *, truncated=False, errors=0):
    return pf.scan_pools(listing=(rows, [None] * errors, truncated), listing_short=mirror_short(rows))


def _keys(events):
    return [(e["event"], e["symbol"]) for e in events]


def _recheck(rows=(), short_rows=()):
    """Cek ulang tiruan (``pf.fetch_pool_check``). Pool yang tidak ada di ``rows`` dianggap tidak ditemukan."""
    by = {r["pool_address"]: r for r in rows}
    short = {r["pool_address"]: r for r in short_rows}

    def check(pool):
        if pool not in by:
            return None
        return {"row": by[pool], "short": short.get(pool)}
    return check


def _failing_recheck(pool):
    raise OSError("jaringan putus")


class RecordSummaryTest(unittest.TestCase):
    def setUp(self):
        # Tes ini tentang syarat 24 jam; saklar 12 jam dimatikan supaya tidak butuh data listing 12 jam.
        patcher = mock.patch.object(pf, "FLOW_SHORT_RULE_ENABLED", False)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_baseline_pertama_tanpa_kejadian(self):
        state = pf.empty_state()
        events = pfh.record_summary(state, _result([_fp_row(OK_A, "ALPHA")]), at="T1")
        self.assertEqual(events, [])
        self.assertIn(OK_A, state["summary_snapshot"])

    def test_ringkasan_kosong_tidak_menulis_baseline(self):
        state = pf.empty_state()
        self.assertEqual(pfh.record_summary(state, _result([])), [])
        self.assertIsNone(state["summary_snapshot"])

    def test_pool_baru_tercatat_masuk(self):
        state = pf.empty_state()
        pfh.record_summary(state, _result([_fp_row(OK_A, "ALPHA")]))
        events = pfh.record_summary(state, _result([_fp_row(OK_A, "ALPHA"), _fp_row(OK_B, "BETA")]), at="T2")
        self.assertEqual(_keys(events), [(pfh.EVENT_NEW, "BETA")])
        self.assertEqual(events[0]["at"], "T2")
        self.assertEqual(events[0]["label"], pf.SUMMARY_LABEL)

    def test_pool_hilang_dari_listing_keluar_dengan_nilai_terakhir(self):
        state = pf.empty_state()
        pfh.record_summary(state, _result([_fp_row(X, "XRAY", ftvl=6.4)]))
        events = pfh.record_summary(state, _result([]), at="T3", recheck=_recheck())
        self.assertEqual(_keys(events), [(pfh.EVENT_OUT, "XRAY")])
        self.assertEqual(events[0]["reason"], pfh.REASON_NOT_FOUND)
        self.assertEqual(events[0]["fee_tvl"], 6.4)  # nilai terakhir, bukan kosong
        self.assertEqual(state["summary_snapshot"], {})

    def test_net_negatif_tetap_di_ringkasan_tanpa_kejadian(self):
        """Sejak 2026-12-12 net deposit bukan filter: pool net negatif tetap dihitung di RINGKASAN."""
        state = pf.empty_state()
        pfh.record_summary(state, _result([_fp_row(X, "XRAY", net=20_000.0)]))
        self.assertEqual(pfh.record_summary(state, _result([_fp_row(X, "XRAY", net=-5_000.0)])), [])
        self.assertIn(X, state["summary_snapshot"])

    def test_fee_tvl_di_bawah_3_keluar_dengan_alasan_pasti(self):
        state = pf.empty_state()
        pfh.record_summary(state, _result([_fp_row(X, "XRAY", ftvl=6.0)]))
        events = pfh.record_summary(state, _result([_fp_row(X, "XRAY", ftvl=2.5)]),
                                    recheck=_recheck([_fp_row(X, "XRAY", ftvl=2.5)]))
        self.assertEqual(_keys(events), [(pfh.EVENT_OUT, "XRAY")])
        self.assertEqual(events[0]["reason"], "Fee/TVL 24 jam 2,50 % di bawah 5 %")

    def test_keamanan_keluar_dengan_alasan(self):
        state = pf.empty_state()
        pfh.record_summary(state, _result([_fp_row(X, "XRAY")]))
        bad = _fp_row(X, "XRAY", holders=40.0)
        events = pfh.record_summary(state, _result([bad]), recheck=_recheck([bad]))
        self.assertEqual(_keys(events), [(pfh.EVENT_OUT, "XRAY")])
        self.assertEqual(events[0]["reason"], "keamanan: top holders > 30%")

    def test_selisih_naik_di_atas_ambang_keluar_dengan_alasan(self):
        state = pf.empty_state()
        pfh.record_summary(state, _result([_fp_row(X, "XRAY", excess=0.05)]))  # FEE PRINTER
        bad = _fp_row(X, "XRAY", excess=0.5)  # selisih > 0,1
        events = pfh.record_summary(state, _result([bad]), recheck=_recheck([bad]))
        self.assertEqual(_keys(events), [(pfh.EVENT_OUT, "XRAY")])
        self.assertEqual(events[0]["reason"], "selisih fee/volume − tarif +0,50 di atas batas +0,10")

    def test_selisih_turun_di_bawah_minus_0_1_keluar_dengan_alasan(self):
        state = pf.empty_state()
        pfh.record_summary(state, _result([_fp_row(X, "XRAY", excess=0.05)]))  # FEE PRINTER
        bad = _fp_row(X, "XRAY", excess=-0.5)
        events = pfh.record_summary(state, _result([bad]), recheck=_recheck([bad]))
        self.assertEqual(_keys(events), [(pfh.EVENT_OUT, "XRAY")])
        self.assertEqual(events[0]["reason"], "selisih fee/volume − tarif -0,50 di bawah batas -0,10")

    def test_pool_lolos_saat_dicek_ulang_tanpa_penyebab_tidak_ditebak(self):
        state = pf.empty_state()
        pfh.record_summary(state, _result([_fp_row(X, "XRAY", ftvl=6.0)]))
        ok = _fp_row(X, "XRAY", ftvl=6.0)  # data terbaru masih memenuhi semua syarat yang bisa dicek
        events = pfh.record_summary(state, _result([]), recheck=_recheck([ok]))
        self.assertEqual(events[0]["reason"], pfh.REASON_NO_FAILED_RULE)

    def test_cek_ulang_gagal_pool_tetap_dicoba_lagi_tanpa_kejadian(self):
        state = pf.empty_state()
        pfh.record_summary(state, _result([_fp_row(X, "XRAY", ftvl=6.0)]))
        self.assertEqual(pfh.record_summary(state, _result([]), recheck=_failing_recheck), [])
        self.assertIn(X, state["summary_snapshot"])  # belum dianggap keluar
        events = pfh.record_summary(state, _result([]), recheck=_recheck())
        self.assertEqual(_keys(events), [(pfh.EVENT_OUT, "XRAY")])
        self.assertEqual(events[0]["reason"], pfh.REASON_NOT_FOUND)

    def test_tanpa_cek_ulang_alasan_jelas_bukan_tebakan(self):
        state = pf.empty_state()
        pfh.record_summary(state, _result([_fp_row(X, "XRAY", ftvl=6.0)]))
        events = pfh.record_summary(state, _result([]))
        self.assertEqual(events[0]["reason"], pfh.REASON_NO_RECHECK)

    def test_perubahan_angka_tanpa_pindah_tidak_dicatat(self):
        state = pf.empty_state()
        pfh.record_summary(state, _result([_fp_row(X, "XRAY", ftvl=6.0)]))
        self.assertEqual(pfh.record_summary(state, _result([_fp_row(X, "XRAY", ftvl=7.0)])), [])
        self.assertEqual(state["summary_snapshot"][X]["fee_tvl"], 7.0)

    def test_listing_tidak_lengkap_tidak_mencatat_keluar(self):
        state = pf.empty_state()
        pfh.record_summary(state, _result([_fp_row(X, "XRAY")]))
        before = dict(state["summary_snapshot"])
        self.assertEqual(pfh.record_summary(state, _result([], truncated=True)), [])
        self.assertEqual(pfh.record_summary(state, _result([], errors=1)), [])
        self.assertEqual(state["summary_snapshot"], before)

    def test_snapshot_bertahan_di_state_tersimpan(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "pool_flow_state.json"
            state = pf.empty_state()
            pfh.record_summary(state, _result([_fp_row(X, "XRAY", ftvl=6.2)]))
            pf.save_state(state, path)
            loaded = pf.load_state(path)
            self.assertEqual(loaded["summary_snapshot"][X]["fee_tvl"], 6.2)


class ExitReasonTest(unittest.TestCase):
    """``pf.exit_reasons``: alasan pasti dari data satu pool."""

    def setUp(self):
        # Tes ini tentang syarat 24 jam; saklar 12 jam dimatikan supaya tidak butuh data listing 12 jam.
        patcher = mock.patch.object(pf, "FLOW_SHORT_RULE_ENABLED", False)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_solc_keluar_karena_fee_tvl_di_bawah_3(self):
        """Contoh user: SOLC keluar karena fee/TVL 24 jam di bawah 3 %. Angka dari curl user (2026-12-31)."""
        row = _row("S" * 44, "SOLC", fee=2.0, tvl=58_354.27, holders=9_838, ftvl=2.720483479361151,
                   volume=80_848.78)
        row["fee"] = 1_587.5184008025476
        row["token_x"].update({"has_mint_authority": False, "has_freeze_authority": False,
                               "top_holders_pct": 24.40911033674453, "dev_balance_pct": 0.3200694489148792})
        self.assertEqual(pf.exit_reasons(row), ["Fee/TVL 24 jam 2,72 % di bawah 5 %"])

    def test_tvl_di_bawah_5000(self):
        row = _fp_row(X, "XRAY", ftvl=6.0)
        row["tvl"] = 4_200.0
        self.assertEqual(pf.exit_reasons(row), ["TVL $4.200 di bawah $5.000"])

    def test_holder_di_bawah_1500(self):
        row = _row(X, "XRAY", holders=1_000)
        row["fee_tvl_ratio"] = 6.0
        self.assertEqual(pf.exit_reasons(row), ["holder token 1.000 di bawah 1.500"])

    def test_tarif_fee_di_bawah_0_5(self):
        row = _row(X, "XRAY", fee=0.25, ftvl=6.0)
        self.assertEqual(pf.exit_reasons(row), ["tarif fee 0,25 % di bawah 0,5 %"])

    def test_tipe_pool_selain_dlmm(self):
        row = _fp_row(X, "XRAY", ftvl=6.0)
        row["pool_type"] = "damm_v2"
        self.assertEqual(pf.exit_reasons(row), ["tipe pool damm_v2, bukan dlmm"])

    def test_peringatan_kritis_token(self):
        row = _fp_row(X, "XRAY", ftvl=6.0)
        row["token_x"]["warnings"] = [{"type": "TRANSFER_FEE_CONFIGURED", "severity": "critical"},
                                      {"type": "NOT_VERIFIED", "severity": "info"}]
        self.assertEqual(pf.exit_reasons(row), ["peringatan kritis XRAY: TRANSFER_FEE_CONFIGURED"])

    def test_beberapa_penyebab_digabung_urut_tetap(self):
        row = _fp_row(X, "XRAY", ftvl=2.0)
        row["tvl"] = 4_000.0
        self.assertEqual(pf.exit_reasons(row), ["TVL $4.000 di bawah $5.000", "Fee/TVL 24 jam 2,00 % di bawah 5 %"])

    def test_pool_tanpa_syarat_gagal(self):
        self.assertEqual(pf.exit_reasons(_fp_row(X, "XRAY", ftvl=6.0)), [])

    def test_volume_nol_disebut(self):
        row = _fp_row(X, "XRAY", ftvl=6.0)
        row["volume"] = 0.0
        self.assertEqual(pf.exit_reasons(row), ["volume 24 jam 0, fee/volume tidak bisa dihitung"])


class ShortRuleReasonTest(unittest.TestCase):
    """Syarat 12 jam (saklar) dinyalakan lagi untuk kelas ini; alasan keluarnya juga harus pasti."""

    def setUp(self):
        patcher = mock.patch.object(pf, "FLOW_SHORT_RULE_ENABLED", True)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_fee_tvl_12j_di_bawah_2_5_keluar_dengan_angka(self):
        row = _fp_row(X, "XRAY", ftvl=6.0)
        short = _fp_row(X, "XRAY", ftvl=1.0)
        self.assertEqual(pf.exit_reasons(row, short), ["Fee/TVL 12 jam 1,00 % di bawah 2,5 %"])

    def test_tidak_ada_di_listing_12j(self):
        self.assertEqual(pf.exit_reasons(_fp_row(X, "XRAY", ftvl=6.0), None), ["tidak ada di listing 12 jam"])

    def test_selisih_12j_di_luar_ambang(self):
        row = _fp_row(X, "XRAY", ftvl=6.0)
        short = _fp_row(X, "XRAY", ftvl=6.0, excess=0.3)
        self.assertEqual(pf.exit_reasons(row, short),
                         ["selisih fee/volume 12 jam − tarif +0,30 di atas batas +0,10"])

    def test_riwayat_memakai_data_12j_dari_cek_ulang(self):
        state = pf.empty_state()
        pfh.record_summary(state, _result([_fp_row(X, "XRAY", ftvl=6.0)]))
        recheck = _recheck([_fp_row(X, "XRAY", ftvl=6.0)], [_fp_row(X, "XRAY", ftvl=1.0)])
        events = pfh.record_summary(state, _result([]), recheck=recheck)
        self.assertEqual(events[0]["reason"], "Fee/TVL 12 jam 1,00 % di bawah 2,5 %")


class FetchPoolCheckTest(unittest.TestCase):
    def test_cek_satu_pool_tanpa_filter_server(self):
        calls = []

        def fake(params, **kwargs):
            calls.append(dict(params))
            return {"data": [_fp_row(X, "XRAY", ftvl=2.0)], "has_more": False}

        with mock.patch.object(pf, "_get_payload", side_effect=fake), \
                mock.patch.object(pf, "FLOW_SHORT_RULE_ENABLED", False):
            found = pf.fetch_pool_check(X)
        self.assertEqual(found["row"]["pool_address"], X)
        self.assertIsNone(found["short"])
        self.assertEqual(len(calls), 1)
        self.assertEqual(calls[0]["filter_by"], f"pool_address={X}")
        self.assertEqual(calls[0]["timeframe"], "24h")
        self.assertEqual(calls[0]["category"], "all")
        self.assertNotIn("sort_by", calls[0])

    def test_pool_tidak_dikembalikan_api_berarti_none(self):
        with mock.patch.object(pf, "_get_payload", return_value={"data": [], "has_more": False}):
            self.assertIsNone(pf.fetch_pool_check(X))


class HistoryFileTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.path = Path(self._tmp.name) / "pool_flow_history.jsonl"

    def tearDown(self):
        self._tmp.cleanup()

    def test_tambah_dan_baca_terbaru_dulu(self):
        events = [{"event": "masuk", "symbol": "A"}, {"event": "keluar", "symbol": "B"}]
        self.assertTrue(pfh.append_events(events, self.path))
        self.assertTrue(pfh.append_events([{"event": "keluar", "symbol": "C"}], self.path))
        read = pfh.read_events(self.path, limit=10)
        self.assertEqual([e["symbol"] for e in read], ["C", "B", "A"])

    def test_kosong_tidak_menulis(self):
        self.assertFalse(pfh.append_events([], self.path))
        self.assertFalse(self.path.exists())

    def test_batas_jumlah_dan_limit_baca(self):
        with mock.patch.object(pfh, "HISTORY_CAP", 3):
            pfh.append_events([{"symbol": str(i)} for i in range(5)], self.path)
        lines = self.path.read_text(encoding="utf-8").splitlines()
        self.assertEqual(len(lines), 3)
        self.assertEqual([e["symbol"] for e in pfh.read_events(self.path, limit=2)], ["4", "3"])

    def test_baris_rusak_dilewati(self):
        self.path.write_text('{"symbol": "OK"}\nTIDAK-JSON\n{"symbol": "2"}\n', encoding="utf-8")
        self.assertEqual([e["symbol"] for e in pfh.read_events(self.path)], ["2", "OK"])

    def test_berkas_tidak_ada_mengembalikan_daftar_kosong(self):
        self.assertEqual(pfh.read_events(self.path), [])


class HistoryTableTest(unittest.TestCase):
    def test_tabel_memuat_kejadian_dan_alasan(self):
        import pool_flow_ui as ui
        events = [
            {"at": "2026-12-12T01:00:00Z", "event": "keluar", "pool": X, "symbol": "XRAY", "label": "FEE PRINTER",
             "fee_tvl": 0.9, "excess": 0.1, "net": -5000.0, "reason": "Fee/TVL 24 jam 0,90 % di bawah 3 %"},
            {"at": "2026-12-12T00:45:00Z", "event": "masuk", "pool": OK_A, "symbol": "ALPHA", "label": "FEE PRINTER",
             "fee_tvl": 4.0, "excess": 0.0, "net": 25000.0, "reason": "baru masuk RINGKASAN"},
        ]
        html = ui._history_table_html(events)
        header = html.split("<thead>", 1)[1].split("</thead>", 1)[0]
        for title in ("Kejadian", "Fee/TVL terakhir", "Alasan"):
            self.assertIn(title, header)
        self.assertIn("keluar", html)
        self.assertIn("Fee/TVL 24 jam 0,90 % di bawah 3 %", html)
        self.assertIn(">0,90%</td>", html)
        self.assertLess(html.index("XRAY"), html.index("ALPHA"))  # urutan dari pemanggil (terbaru dulu)


class AlertRunTest(unittest.TestCase):
    """main() di scripts/pool_flow_alert.py: riwayat ikut tersimpan, heartbeat tanpa perubahan tidak menulis."""

    CREDS = {"TELEGRAM_BOT_TOKEN": "t", "TELEGRAM_CHAT_ID": "1"}

    def setUp(self):
        import importlib.util
        patcher = mock.patch.object(pf, "FLOW_SHORT_RULE_ENABLED", False)  # tes ini tentang syarat 24 jam
        patcher.start()
        self.addCleanup(patcher.stop)
        self._tmp = tempfile.TemporaryDirectory()
        self.state = Path(self._tmp.name) / "pool_flow_state.json"
        spec = importlib.util.spec_from_file_location("alert_cli", ROOT / "scripts" / "pool_flow_alert.py")
        self.alert = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.alert)

    def tearDown(self):
        self._tmp.cleanup()

    def _run(self, rows, send=(True, ""), recheck_rows=()):
        with mock.patch.dict("os.environ", self.CREDS), \
                mock.patch.object(pf, "fetch_listing", side_effect=lambda *a, **k: (rows, [], False)), \
                mock.patch.object(pf, "fetch_pool_check", side_effect=_recheck(recheck_rows)), \
                mock.patch.object(pf, "send_telegram", return_value=send) as sender:
            code = self.alert.main(["--state", str(self.state)])
        return code, sender

    def test_pool_keluar_tercatat_di_riwayat_walau_ringkasan_kosong(self):
        self._run([_fp_row(X, "XRAY", ftvl=6.5)])  # baseline + FEE PRINTER
        gone = _fp_row(X, "XRAY", ftvl=2.0)  # cek ulang: fee/TVL sudah di bawah 5 %
        code, sender = self._run([], recheck_rows=[gone])  # RINGKASAN kosong → heartbeat, tetap catat keluar
        self.assertEqual(code, 0)
        self.assertIn("Pool Flow cron jalan", sender.call_args[0][0])
        events = pfh.read_events(self.state.with_name(pfh.HISTORY_PATH.name))
        self.assertEqual(_keys(events), [(pfh.EVENT_OUT, "XRAY")])
        self.assertEqual(events[0]["reason"], "Fee/TVL 24 jam 2,00 % di bawah 5 %")
        self.assertEqual(pf.load_state(self.state)["summary_snapshot"], {})

    def test_heartbeat_tanpa_perubahan_tidak_menulis_riwayat(self):
        self._run([])
        self.assertFalse(self.state.exists())
        self.assertFalse(self.state.with_name(pfh.HISTORY_PATH.name).exists())

    def test_kirim_gagal_riwayat_tidak_ditulis(self):
        self._run([_fp_row(X, "XRAY")])
        code, _sender = self._run([], send=(False, "jaringan"))
        self.assertEqual(code, 1)
        events = pfh.read_events(self.state.with_name(pfh.HISTORY_PATH.name))
        self.assertEqual(events, [])
        self.assertEqual(pf.load_state(self.state)["summary_snapshot"][X]["label"], pf.SUMMARY_LABEL)


if __name__ == "__main__":
    unittest.main()

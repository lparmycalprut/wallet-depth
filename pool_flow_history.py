# -*- coding: utf-8 -*-
"""Riwayat RINGKASAN: catat pool yang masuk atau keluar (permintaan user, 2026-12-12).

- Snapshot = nilai terakhir tiap pool di tabel RINGKASAN (FEE PRINTER),
  disimpan di state ``summary_snapshot`` (``None`` = belum ada baseline).
- Tiap scan terjadwal dibandingkan dengan snapshot. Perbedaan dicatat sebagai kejadian:
  ``masuk`` atau ``keluar`` (dengan alasan dan nilai terakhir).
- Kejadian ditambahkan ke ``pool_flow_history.jsonl`` (satu JSON per baris, maksimal ``HISTORY_CAP``).
- Bila listing tidak lengkap (error atau terpotong), tidak ada kejadian yang dicatat dan snapshot tidak diubah,
  supaya pool yang hanya tidak terambil tidak dianggap keluar.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

import pool_flow as pf

HISTORY_PATH = Path(__file__).resolve().parent / "pool_flow_history.jsonl"
HISTORY_CAP = 1000  # baris kejadian terakhir yang disimpan

EVENT_NEW = "masuk"
EVENT_OUT = "keluar"

REASON_NOT_FOUND = ("tidak ditemukan di Meteora saat dicek ulang "
                    "(pool_address tidak ada di data pool)")
REASON_NO_FAILED_RULE = ("data pool saat dicek ulang memenuhi semua syarat yang bisa dicek; "
                         "penyebab tidak terdeteksi dari data ini")
REASON_NO_RECHECK = "tidak ada cek ulang data pool"


def _now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _values(item: dict, label: str) -> dict:
    """Nilai yang disimpan per pool (``item`` = hasil ``pool_flow.evaluate_pool``): cukup untuk menjelaskan keluarnya pool."""
    return {
        "symbol": item.get("symbol") or "",
        "label": label,
        "fee_tvl": item.get("fee_tvl"),
        "excess": pf.fee_volume_excess(item),
        "net": item.get("net_deposits"),
    }


def _event(at: str, kind: str, pool: str, values: dict, label: str, reason: str) -> dict:
    return {
        "at": at,
        "event": kind,
        "pool": pool,
        "symbol": values.get("symbol") or "",
        "label": label,
        "fee_tvl": values.get("fee_tvl"),
        "excess": values.get("excess"),
        "net": values.get("net"),
        "reason": reason,
    }


def record_summary(state: dict, result: dict, *, at: str | None = None,
                   recheck: Callable[[str], dict | None] | None = None) -> list[dict]:
    """Bandingkan RINGKASAN sekarang dengan snapshot tersimpan.

    Mengubah ``state["summary_snapshot"]`` in-memory dan mengembalikan daftar kejadian.
    Tidak menulis file. Daftar kosong saat baseline pertama atau listing tidak lengkap.

    Pool yang keluar dicek ulang lewat ``recheck(pool_address)``: ``{"row": data 24 jam, "short": data 12 jam}``
    (``None`` bila tidak ditemukan; lihat ``pf.fetch_pool_check``).
    Alasan keluar dihitung dari data itu (``pf.exit_reasons``). Bila cek ulang gagal (error),
    pool tetap di snapshot dan dicek lagi pada scan berikutnya, tanpa kejadian.
    """
    if result.get("truncated") or result.get("listing_errors"):
        return []
    at = at or _now_iso()
    current = {row["pool"]: (row, label) for row, label in pf.summary_table_rows(result)}
    snapshot = {pool: _values(row, label) for pool, (row, label) in current.items()}
    prev = state.get("summary_snapshot")
    if prev is not None:
        # Entri lama dari label yang sudah dihapus (SELISIH BESAR) dianggap tidak pernah ada di RINGKASAN.
        prev = {pool: value for pool, value in prev.items() if value.get("label") == pf.SUMMARY_LABEL}
    if prev is None:
        # Baseline pertama: hanya bila sudah ada pool. RINGKASAN kosong tidak menulis state
        # (heartbeat tetap tidak mengubah state), sehingga pool pertama nanti tercatat sebagai baseline.
        if snapshot:
            state["summary_snapshot"] = snapshot
        return []

    events: list[dict] = []
    for pool, (row, label) in current.items():
        if pool not in prev:
            events.append(_event(at, EVENT_NEW, pool, snapshot[pool], label, "baru masuk RINGKASAN"))
    for pool, old_values in prev.items():
        if pool in current:
            continue
        label = old_values.get("label") or ""
        if recheck is None:
            events.append(_event(at, EVENT_OUT, pool, old_values, label, REASON_NO_RECHECK))
            continue
        try:
            found = recheck(pool)
        except Exception:  # noqa: BLE001 — cek ulang gagal: pool tetap di snapshot, dicoba lagi pada scan berikutnya
            snapshot[pool] = old_values
            continue
        if found is None:
            events.append(_event(at, EVENT_OUT, pool, old_values, label, REASON_NOT_FOUND))
            continue
        reasons = pf.exit_reasons(found["row"], found.get("short"))
        reason = "; ".join(reasons) if reasons else REASON_NO_FAILED_RULE
        events.append(_event(at, EVENT_OUT, pool, _values(pf.evaluate_pool(found["row"]), label), label, reason))
    state["summary_snapshot"] = snapshot
    return events


def append_events(events: list[dict], path: Path | None = None) -> bool:
    """Tambahkan kejadian ke berkas riwayat. ``True`` bila ada yang ditulis."""
    if not events:
        return False
    path = Path(path) if path is not None else HISTORY_PATH
    lines = path.read_text(encoding="utf-8").splitlines() if path.exists() else []
    lines += [json.dumps(event, ensure_ascii=False) for event in events]
    path.write_text("\n".join(lines[-HISTORY_CAP:]) + "\n", encoding="utf-8")
    return True


def read_events(path: Path | None = None, limit: int = 50) -> list[dict]:
    """Kejadian terbaru dulu. Baris rusak dilewati."""
    path = Path(path) if path is not None else HISTORY_PATH
    if not path.exists():
        return []
    out: list[dict] = []
    for line in reversed(path.read_text(encoding="utf-8").splitlines()):
        if len(out) >= limit:
            break
        try:
            out.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return out

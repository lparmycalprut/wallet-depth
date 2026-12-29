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

import pool_flow as pf

HISTORY_PATH = Path(__file__).resolve().parent / "pool_flow_history.jsonl"
HISTORY_CAP = 1000  # baris kejadian terakhir yang disimpan

EVENT_NEW = "masuk"
EVENT_OUT = "keluar"

_SHORT_MIN_TEXT = f"{pf.FLOW_SHORT_MIN_FEE_TVL:g}".replace(".", ",")
REASON_NOT_LISTED = (f"tidak lagi di listing Meteora (kemungkinan Fee/TVL 24 jam di bawah {pf.FLOW_MIN_FEE_TVL:g} % "
                     f"atau 12 jam di bawah {_SHORT_MIN_TEXT} %, atau filter server lain)")
REASON_FALLBACK = "tidak lagi memenuhi aturan RINGKASAN"


def _now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _values(row: dict, label: str) -> dict:
    """Nilai yang disimpan per pool: cukup untuk menjelaskan kenapa pool keluar."""
    return {
        "symbol": row.get("symbol") or "",
        "label": label,
        "fee_tvl": row.get("fee_tvl"),
        "excess": pf.fee_volume_excess(row),
        "net": row.get("net_deposits"),
    }


def _exit_reason(item: dict | None) -> str:
    """Alasan pool keluar dari RINGKASAN, dibaca dari hasil scan terbaru (``None`` = tidak di listing)."""
    if item is None:
        return REASON_NOT_LISTED
    if item.get("reasons"):
        return "; ".join(item["reasons"])
    fee_tvl = item.get("fee_tvl")
    if fee_tvl is None or fee_tvl < pf.FLOW_MIN_FEE_TVL:
        return f"Fee/TVL di bawah {pf.FLOW_MIN_FEE_TVL:g} %"
    excess = pf.fee_volume_excess(item)
    if excess is None:
        return "fee/volume kosong"
    if not pf.FLOW_MIN_FEE_VOLUME_EXCESS <= excess <= pf.FLOW_MAX_FEE_VOLUME_EXCESS:
        return f"selisih fee/volume − tarif di luar ±{pf.FLOW_MAX_FEE_VOLUME_EXCESS:g}".replace(".", ",")
    if not pf.FLOW_SHORT_RULE_ENABLED:  # syarat 12 jam sedang dimatikan (permintaan user, 2026-12-29)
        return REASON_FALLBACK
    short = item.get("short")
    if short is None:
        return f"tidak ada di listing 12 jam (kemungkinan Fee/TVL 12 jam di bawah {_SHORT_MIN_TEXT} %)"
    short_fee_tvl = short.get("fee_tvl")
    if short_fee_tvl is None or short_fee_tvl < pf.FLOW_SHORT_MIN_FEE_TVL:
        return f"Fee/TVL 12 jam di bawah {_SHORT_MIN_TEXT} %"
    if not pf.short_fee_printer_ok(item):
        return f"selisih fee/volume 12 jam − tarif di luar ±{pf.FLOW_MAX_FEE_VOLUME_EXCESS:g}".replace(".", ",")
    return REASON_FALLBACK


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


def record_summary(state: dict, result: dict, *, at: str | None = None) -> list[dict]:
    """Bandingkan RINGKASAN sekarang dengan snapshot tersimpan.

    Mengubah ``state["summary_snapshot"]`` in-memory dan mengembalikan daftar kejadian.
    Tidak menulis file. Daftar kosong saat baseline pertama atau listing tidak lengkap.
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

    by_pool = {item["pool"]: item for item in result.get("results") or []}
    events: list[dict] = []
    for pool, (row, label) in current.items():
        if pool not in prev:
            events.append(_event(at, EVENT_NEW, pool, snapshot[pool], label, "baru masuk RINGKASAN"))
    for pool, old_values in prev.items():
        if pool in current:
            continue
        item = by_pool.get(pool)
        values = _values(item, old_values.get("label") or "") if item else old_values
        events.append(_event(at, EVENT_OUT, pool, values, old_values.get("label") or "",
                             _exit_reason(item)))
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

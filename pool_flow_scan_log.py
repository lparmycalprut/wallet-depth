# -*- coding: utf-8 -*-
"""Catatan setiap scan manual (tombol SCAN ALL di halaman), permintaan user (2026-12-29).

Satu baris JSON per scan di ``pool_flow_scan_log.jsonl``: waktu, sumber, ringkasan listing, daftar FEE PRINTER,
dan nilai tiap pool di listing (Fee/TVL 24 jam, selisih, TVL, holders, alasan gugur). Tujuannya supaya kejadian
masuk atau keluar bisa dicek ulang. Berkas ini tidak di-commit (lihat ``.gitignore``).

Scan otomatis (GitHub Actions) belum ditulis ke sini: runner tidak menyimpan berkas di repo.
"""
from __future__ import annotations

import json
from pathlib import Path

import pool_flow as pf

SCAN_LOG_PATH = Path(__file__).resolve().parent / "pool_flow_scan_log.jsonl"
SCAN_LOG_CAP = 2000  # baris scan terakhir yang disimpan


def _pool_entry(item: dict, fee_printer_pools: set) -> dict:
    short = item.get("short") or None
    return {
        "pool": item.get("pool"),
        "mint": item.get("mint") or "",  # koin (token dasar) untuk penyaringan tampilan: satu pool per koin
        "symbol": item.get("symbol") or "",
        "fee_tier": item.get("fee_tier"),
        "fee_tvl": item.get("fee_tvl"),
        "excess": pf.fee_volume_excess(item),
        "short_fee_tvl": short.get("fee_tvl") if short else None,
        "short_excess": pf.fee_volume_excess(short) if short else None,
        "short_listed": short is not None,  # ada di listing 12 jam
        "short_reasons": pf.short_fail_reasons(item),  # syarat 12 jam yang gagal (tidak masuk ``reasons``)
        "tvl": item.get("tvl"),
        "active_tvl": item.get("active_tvl"),
        "holders": item.get("holders"),
        "market_cap": item.get("market_cap"),
        "net_deposits": item.get("net_deposits"),
        "passes": bool(item.get("passes")),  # lolos keamanan (blokir mint/freeze, top holders)
        "rule_24h": pf.fee_printer_ok(item),  # lolos syarat 24 jam FEE PRINTER (Fee/TVL 24 jam dan selisih)
        "fee_printer": item.get("pool") in fee_printer_pools,
        # Alasan gugur lengkap: keamanan/TVL/data (``reasons``) + syarat 24 jam FEE PRINTER yang gagal.
        "reasons": [*(item.get("reasons") or []), *pf.fee_printer_24h_reasons(item)],
        "warnings": list(item.get("warnings") or []),
    }


def scan_log_entry(result: dict, *, source: str) -> dict:
    """Satu baris catatan untuk hasil scan ``result`` (dari ``pool_flow.scan_pools``)."""
    fee_printer = pf.fee_printer_rows(result.get("passing") or [])
    fee_printer_pools = {row.get("pool") for row in fee_printer}
    return {
        "at": result.get("scanned_at"),
        "source": source,
        "timeframe": result.get("timeframe"),
        "short_rule": pf.short_rule_of(result),  # syarat 12 jam berlaku untuk scan ini
        "listing_rows": result.get("listing_rows"),
        "listing_rows_short": result.get("listing_rows_short"),
        "candidates": result.get("candidates"),
        "listing_errors": result.get("listing_errors"),
        "truncated": result.get("truncated"),
        "fee_printer": [row.get("symbol") or "" for row in fee_printer],
        "pools": [_pool_entry(item, fee_printer_pools) for item in result.get("results") or []],
    }


def read_scan_log(path: Path | None = None, limit: int = 50) -> list:
    """``limit`` catatan scan terakhir, terbaru dulu. Baris rusak dilewati; berkas belum ada -> daftar kosong."""
    path = Path(path) if path is not None else SCAN_LOG_PATH
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return []
    entries = []
    for line in reversed(lines):
        if len(entries) >= limit:
            break
        line = line.strip()
        if not line:
            continue
        try:
            entry = json.loads(line)
        except ValueError:
            continue
        if isinstance(entry, dict):
            entries.append(entry)
    return entries


def append_scan_log(result: dict, *, source: str, path: Path | None = None) -> bool:
    """Tambahkan catatan scan ke berkas. ``False`` bila berkas gagal ditulis (scan tetap berjalan)."""
    path = Path(path) if path is not None else SCAN_LOG_PATH
    line = json.dumps(scan_log_entry(result, source=source), ensure_ascii=False, default=str)
    try:
        lines = path.read_text(encoding="utf-8").splitlines() if path.exists() else []
        lines.append(line)
        path.write_text("\n".join(lines[-SCAN_LOG_CAP:]) + "\n", encoding="utf-8")
    except OSError as exc:
        print(f"catatan scan gagal ditulis: {exc}")
        return False
    return True

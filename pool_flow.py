# -*- coding: utf-8 -*-
"""🏆 Scan ALL Meteora — logika inti, tanpa Streamlit.

FEE PRINTER (permintaan user, 2026-11-24):
- Listing Meteora pool-discovery, timeframe 24h, kategori top, dengan filter server
  (``flow_server_filter``, curl user) dan dua batas waktu yang dihitung ulang tiap scan.
- Syarat lokal (sejak 2026-12-24; Fee/TVL 5 % sejak 2026-12-31): fee/TVL 24H ≥ 5 % dan fee/volume − tarif dasar ≤ +0,1 poin persentase (inklusif; batas bawah dihapus 2026-12-31, permintaan user).
  Net deposit hanya data, bukan filter. RINGKASAN hanya memuat FEE PRINTER (LAGI TRENDING tidak dimasukkan, permintaan user 2026-12-31); alert Telegram sama. SELISIH BESAR (di luar ±0,1) ada di tabel terpisah di halaman.
- Keamanan tetap: blokir bila mint/freeze authority aktif atau top holders > 30 %.
- Urutan: Fee/TVL terbesar dulu (permintaan user, 2026-11-30).
- Alert Telegram (tiap 15 menit): RINGKASAN, atau heartbeat bila tidak ada pool.
"""
from __future__ import annotations

import html as _html
import json
import math
import os
import time
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

import links

POOLS_URL = "https://pool-discovery-api.datapi.meteora.ag/pools"
HTTP_TIMEOUT = 25
USER_AGENT = "Mozilla/5.0 (wallet-depth-pool-flow)"

FLOW_TIMEFRAME = "24h"  # listing 24 jam (curl user, 2026-12-31)
FLOW_CATEGORY = "all"  # kategori all (curl user, 2026-12-31; sebelumnya top)
FLOW_SORT_BY = "fee_active_tvl_ratio:desc"  # urutan listing (curl user, 2026-12-31)

# FEE PRINTER (permintaan user, 2026-11-24; sejak 2026-11-30 hanya fee/volume). Syarat lokal, di luar filter server:
# poin persentase — fee/volume − tarif dasar maksimal (inklusif). FEE PRINTER hanya memakai batas ini (permintaan user,
# 2026-12-31: batas bawah −0,1 dihapus). SELISIH BESAR dan LAGI TRENDING juga memakai batas ini.
FLOW_MAX_FEE_VOLUME_EXCESS = 0.1

# Filter server (curl user, 2026-12-31). Batas waktu token dihitung ulang tiap scan (lihat flow_server_filter).
FLOW_SERVER_MIN_HOLDERS = 1_500  # holder token base
FLOW_SERVER_MIN_FEE_PCT = 0.5  # fee tier pool (%)
FLOW_SERVER_MIN_FEE_TVL = 1  # fee/TVL 24 jam minimal (%) di filter server (permintaan user, 2026-12-31); lebih longgar dari syarat lokal
# Syarat lokal, bukan filter server. Fee/TVL dan TVL dicek di kode, jadi alasan keluar bisa dibaca dari data pool.
# TVL minimal (permintaan user, 2026-12-30). Pool di bawah ini disembunyikan.
FLOW_MIN_TVL = 5_000  # USD, inklusif
FLOW_MIN_FEE_TVL = 5  # % — fee/TVL 24H minimal (inklusif), syarat FEE PRINTER (permintaan user, 2026-12-31; sebelumnya 3 sejak 2026-12-13)
FLOW_SHORT_TIMEFRAME = "12h"  # listing kedua: syarat tambahan FEE PRINTER (permintaan user)
FLOW_SHORT_MIN_FEE_TVL = 1.5  # % — fee/TVL 12 jam minimal (inklusif), syarat tambahan FEE PRINTER (permintaan user, 2026-12-31; sebelumnya 2,5)
# Saklar syarat 12 jam. True = FEE PRINTER cek fee/TVL 12 jam minimal 1,5 % dan selisih fee/volume 12 jam ≤ +0,1
# (permintaan user, 2026-12-31; sebelumnya False sejak 2026-12-29).
FLOW_SHORT_RULE_ENABLED = True

# Peringatan keamanan (label saja, tidak menyaring).
FLOW_SEC_HOLDERS_BLOCK = 30.0           # % top_holders_pct token dasar, blokir di atas ini
FLOW_SEC_HOLDERS_WARN = 15.0            # % top_holders_pct, peringatan di atas ini
FLOW_SEC_DEV_WARN = 5.0                 # % dev_balance_pct, peringatan di atas ini
FLOW_SEC_LP_OUTFLOW_TVL_MAX = 50_000.0  # USD: peringatan LP keluar hanya bila TVL di bawah ini

# RINGKASAN: label asal, sama dengan judul tabel di halaman.
SUMMARY_LABEL = "FEE PRINTER"
EXCESS_LABEL = "SELISIH BESAR"  # tabel terpisah di halaman: fee/volume − tarif dasar di luar ±0,1 (permintaan user, 2026-12-24)
FLOW_MAX_PAGES = 100             # batas keamanan: 100 × 50 = 5.000 pool (cursor after_key)
FLOW_PAGE_SIZE = 50
FLOW_ALERT_CAP = 300             # riwayat alert yang disimpan

STATE_PATH = Path(__file__).resolve().parent / "pool_flow_state.json"

ENV_TOKEN = "TELEGRAM_BOT_TOKEN"
ENV_CHAT = "TELEGRAM_CHAT_ID"

SOL_MINT = "So11111111111111111111111111111111111111112"


# ---------------------------------------------------------------------------
# Angka & format
# ---------------------------------------------------------------------------

def _num(value):
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _compact(value, prefix: str, small_digits: int, big_digits: int) -> str:
    """Angka ringkas: di bawah 1.000 apa adanya; 1.000–999.999 memakai K; 1.000.000 ke atas memakai M.

    Tanpa pemisah ribuan titik (permintaan user 2026-11-15). Desimal memakai koma.
    """
    if value is None:
        return "—"
    number = float(value)
    sign = "-" if number < 0 else ""
    size = abs(number)
    if size >= 1_000_000:
        scaled, unit, digits = size / 1_000_000, "M", big_digits
    elif size >= 1_000:
        scaled, unit, digits = size / 1_000, "K", big_digits
    else:
        scaled, unit, digits = size, "", small_digits
    text = f"{scaled:.{digits}f}"
    if unit == "" and float(text) >= 1_000:  # pembulatan naik ke ribuan: tampilkan K
        scaled, unit, digits = size / 1_000, "K", big_digits
        text = f"{scaled:.{digits}f}"
    text = text.replace(".", ",")
    if digits == 1 and text.endswith(",0"):  # 50,0K → 50K
        text = text[:-2]
    return f"{sign}{prefix}{text}{unit}"


def fmt_usd(value) -> str:
    return _compact(value, "$", 0, 1)


def fmt_usd2(value) -> str:
    return _compact(value, "$", 2, 2)


def fmt_int(value) -> str:
    if value is None:
        return "—"
    return _compact(round(value), "", 0, 1)


def fmt_pct(value) -> str:
    if value is None:
        return "—"
    return f"{value:.1f}%".replace(".", ",")


def fmt_pct2(value) -> str:
    """Persen dengan 2 desimal (untuk volatility dan fee/active TVL, batas 3 % dan 2 × perlu presisi)."""
    if value is None:
        return "—"
    return f"{value:.2f}%".replace(".", ",")


def _h(value) -> str:
    """Escape untuk Telegram HTML."""
    return _html.escape(str(value or ""), quote=True)


# ---------------------------------------------------------------------------
# Pengambilan data Meteora
# ---------------------------------------------------------------------------

def _get_payload(params: dict, *, timeout: int = HTTP_TIMEOUT) -> dict:
    url = POOLS_URL + "?" + urllib.parse.urlencode(params)
    request = urllib.request.Request(
        url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        payload = json.load(response)
    return payload if isinstance(payload, dict) else {}


def flow_server_filter(now_ms: float | None = None) -> str:
    """Filter server (curl user, 2026-12-31), urutan parameter persis seperti curl.

    Batas waktu token di curl user adalah nilai tetap saat curl dibuat. Di sini dihitung ulang tiap scan:
    token dibuat ≤ sekarang. Tanpa ini, token baru tidak pernah masuk listing.
    Fee/TVL minimal 1 % ikut difilter di server (permintaan user, 2026-12-31). Syarat lokal fee/TVL 5 %,
    TVL, dan market cap tetap dicek di kode.
    """
    now = int(now_ms if now_ms is not None else time.time() * 1000)
    return (
        "base_token_has_critical_warnings=false"
        "&&quote_token_has_critical_warnings=false"
        "&&base_token_has_high_supply_concentration=false"
        "&&base_token_has_high_single_ownership=false"
        "&&pool_type=dlmm"
        f"&&base_token_created_at<={now}"
        f"&&base_token_holders>={FLOW_SERVER_MIN_HOLDERS}"
        f"&&fee_pct>={FLOW_SERVER_MIN_FEE_PCT:g}"
        f"&&fee_tvl_ratio>={FLOW_SERVER_MIN_FEE_TVL:g}"
    )


def fetch_top_page(after_key: str | None = None, *, timeframe: str = FLOW_TIMEFRAME,
                   category: str = FLOW_CATEGORY, server_filter: str | None = None,
                   sort_by: str | None = FLOW_SORT_BY) -> tuple[list, str | None, bool]:
    """Satu halaman listing Meteora (24H, kategori ``all``, urut ``sort_by``; curl user 2026-12-31).

    Meteora memakai cursor: halaman berikutnya diminta dengan ``after_key`` dari
    respons sebelumnya (parameter ``page`` diabaikan API). Kembalikan (rows, next_after_key, has_more).
    """
    params: dict = {"page_size": FLOW_PAGE_SIZE}
    if sort_by:
        params["sort_by"] = sort_by
    params.update({"timeframe": timeframe, "category": category,
                   "filter_by": server_filter or flow_server_filter()})
    if after_key:
        params["after_key"] = after_key
    payload = _get_payload(params)
    rows = [row for row in (payload.get("data") or []) if isinstance(row, dict)]
    next_key = payload.get("after_key") or None
    return rows, (str(next_key) if next_key else None), bool(payload.get("has_more"))


def fetch_listing(max_pages: int = FLOW_MAX_PAGES, **listing) -> tuple[list, list, bool]:
    """Ambil seluruh listing lewat cursor ``after_key``, berurutan, sampai
    ``has_more`` = false. ``listing`` = argumen ``fetch_top_page`` (default 24H).

    Kembalikan (rows, errors, truncated). ``truncated`` = True bila listing belum
    lengkap: batas ``max_pages`` tercapai selagi masih ada halaman, cursor tidak
    maju, atau ada halaman yang gagal diambil.
    """
    rows: list = []
    errors: list = []
    cursor = None
    for _ in range(max(1, max_pages)):
        try:
            page_rows, next_key, has_more = fetch_top_page(cursor, **listing)
        except Exception as exc:  # noqa: BLE001 — catat; tanpa cursor tidak bisa lanjut
            errors.append(str(exc) or type(exc).__name__)
            return rows, errors, True
        rows.extend(page_rows)
        if not has_more or not next_key:
            return rows, errors, False
        if next_key == cursor:  # cursor macet: hentikan, jangan loop
            return rows, errors, True
        cursor = next_key
    return rows, errors, True


# ---------------------------------------------------------------------------
# Data baris pool (murni)
# ---------------------------------------------------------------------------

def mint_of_pool(row: dict) -> str:
    """Mint non-SOL dari pool (token_x kecuali itu SOL)."""
    x = str((row.get("token_x") or {}).get("address") or "")
    y = str((row.get("token_y") or {}).get("address") or "")
    return y if x == SOL_MINT else x


def token_info(row: dict, mint: str) -> tuple[str, str]:
    """(symbol, name) token ``mint`` di dalam baris pool."""
    for side_key in ("token_x", "token_y"):
        side = row.get(side_key) or {}
        if str(side.get("address") or "") == mint:
            return str(side.get("symbol") or "?"), str(side.get("name") or "")
    other = row.get("token_x") or {}
    return str(other.get("symbol") or "?"), str(other.get("name") or "")


# ---------------------------------------------------------------------------
# Filter (murni)
# ---------------------------------------------------------------------------

def base_market_cap(row: dict):
    """Market cap token base (token_x, sisi token di listing Meteora)."""
    return _num((row.get("token_x") or {}).get("market_cap"))


def security_checks(row: dict) -> tuple[list[str], list[str]]:
    """(blokir, peringatan) dari field keamanan Meteora. Nilai kosong tidak dihitung.

    Blokir: mint/freeze authority masih aktif, atau top holders > FLOW_SEC_HOLDERS_BLOCK.
    Peringatan: top holders > FLOW_SEC_HOLDERS_WARN, dev balance > FLOW_SEC_DEV_WARN,
    atau total_withdraws > total_deposits saat TVL < FLOW_SEC_LP_OUTFLOW_TVL_MAX.
    """
    token = row.get("token_x") or {}
    blocks: list[str] = []
    warns: list[str] = []
    if token.get("has_mint_authority") is True:
        blocks.append("mint authority masih aktif")
    if token.get("has_freeze_authority") is True:
        blocks.append("freeze authority masih aktif")
    holders = _num(token.get("top_holders_pct"))
    if holders is not None:
        if holders > FLOW_SEC_HOLDERS_BLOCK:
            blocks.append(f"top holders > {FLOW_SEC_HOLDERS_BLOCK:g}%")
        elif holders > FLOW_SEC_HOLDERS_WARN:
            warns.append(f"top holders {fmt_pct(holders)}")
    dev = _num(token.get("dev_balance_pct"))
    if dev is not None and dev > FLOW_SEC_DEV_WARN:
        warns.append(f"dev {fmt_pct(dev)}")
    tvl = _num(row.get("tvl"))
    withdraws = _num(row.get("total_withdraws"))
    deposits = _num(row.get("total_deposits"))
    if (tvl is not None and tvl < FLOW_SEC_LP_OUTFLOW_TVL_MAX
            and withdraws is not None and deposits is not None and withdraws > deposits):
        warns.append(f"LP keluar > masuk (TVL < {fmt_usd(FLOW_SEC_LP_OUTFLOW_TVL_MAX)})")
    return blocks, warns


# Data yang wajib ada agar pool bisa ditampilkan (permintaan user, 2026-12-29): bila server tidak mengirimnya,
# pool tidak ditampilkan (gugur sebagai pengaman), bukan ditampilkan dengan kolom kosong.
REQUIRED_DATA_LABELS = (
    ("symbol", "symbol token"),
    ("tvl", "TVL"),
    ("fee_tier", "tarif fee"),
    ("fee_tvl", "fee/TVL"),
    ("net_deposits", "net deposit"),
    ("avg_volume", "avg volume"),
    ("avg_fee", "avg fee"),
    ("fee_24h", "fee 24 jam"),
    ("volume_24h", "volume 24 jam"),
)


def missing_required_data(item: dict) -> list:
    """Label data wajib yang kosong pada satu pool (``[]`` bila lengkap)."""
    activity = item.get("activity") or {}
    missing = []
    for key, label in REQUIRED_DATA_LABELS:
        if key == "symbol":
            empty = item.get("symbol") in (None, "", "?")
        elif key == "fee_24h":
            empty = activity.get("fee") is None
        elif key == "volume_24h":
            empty = activity.get("volume") is None
        else:
            empty = item.get(key) is None
        if empty:
            missing.append(label)
    return missing


def evaluate_pool(row: dict) -> dict:
    """Ambil field tampilan satu baris pool dan terapkan cek keamanan.

    Filter FEE PRINTER (fee/TVL, fee/volume) dicek di ``fee_printer_ok``.
    Di sini pool hanya gagal bila kena blokir keamanan (``reasons`` berisi ``keamanan: …``).
    Peringatan tetap tampil sebagai label.
    """
    pool = str(row.get("pool_address") or "")
    mint = mint_of_pool(row)
    symbol, name = token_info(row, mint)
    fee_tier = _num(row.get("fee_pct"))
    fee_active_tvl = _num(row.get("fee_active_tvl_ratio"))
    volatility = _num(row.get("volatility"))
    avg_volume = _num(row.get("avg_volume"))

    reasons: list[str] = []
    security_blocks, security_warnings = security_checks(row)
    reasons.extend(f"keamanan: {text}" for text in security_blocks)
    tvl_value = _num(row.get("tvl"))
    if tvl_value is not None and tvl_value < FLOW_MIN_TVL:
        reasons.append(f"TVL di bawah ${FLOW_MIN_TVL:,}".replace(",", "."))

    item = {
        "pool": pool,
        "mint": mint,
        "symbol": symbol,
        "name": name,
        "pool_name": str(row.get("name") or ""),
        "fee_tier": fee_tier,
        "tvl": _num(row.get("tvl")),
        "active_tvl": _num(row.get("active_tvl")),
        "holders": _num(row.get("base_token_holders")),
        "market_cap": base_market_cap(row),
        "volatility": volatility,
        "fee_active_tvl": fee_active_tvl,
        "token_created_at": _num((row.get("token_x") or {}).get("created_at")),  # ms sejak epoch
        "pool_created_at": _num(row.get("pool_created_at")),  # ms sejak epoch (umur pool)
        "fee_tvl": _num(row.get("fee_tvl_ratio")),  # % (fee 24H ÷ TVL × 100)
        "net_deposits": _num(row.get("net_deposits")),  # USD: net deposit pool
        "avg_volume": avg_volume,
        "avg_fee": _num(row.get("avg_fee")),
        "passes": not reasons,
        "reasons": reasons,
        "warnings": security_warnings,
        "activity": pool_activity(row),
    }
    missing = missing_required_data(item)
    if missing:
        reasons.append("data kosong dari server: " + ", ".join(missing))
    item["reasons"] = reasons
    item["passes"] = not reasons
    return item


def fetch_pool_row(pool_address: str, timeframe: str = FLOW_TIMEFRAME) -> dict | None:
    """Data satu pool dari Meteora (tanpa filter server), untuk cek ulang saat pool keluar dari listing.

    ``None`` bila API tidak mengembalikan pool itu. Error jaringan dilempar ke pemanggil.
    """
    payload = _get_payload({"page_size": FLOW_PAGE_SIZE, "timeframe": timeframe,
                            "category": FLOW_CATEGORY, "filter_by": f"pool_address={pool_address}"})
    for row in payload.get("data") or []:
        if isinstance(row, dict) and str(row.get("pool_address") or "") == pool_address:
            return row
    return None


def fetch_pool_check(pool_address: str) -> dict | None:
    """Cek ulang satu pool: ``{"row": data 24 jam, "short": data 12 jam atau None}``. ``None`` bila 24 jam tidak ada.

    Data 12 jam hanya diambil bila syarat 12 jam aktif (``FLOW_SHORT_RULE_ENABLED``).
    """
    row = fetch_pool_row(pool_address)
    if row is None:
        return None
    short = fetch_pool_row(pool_address, FLOW_SHORT_TIMEFRAME) if FLOW_SHORT_RULE_ENABLED else None
    return {"row": row, "short": short}


def _plain2(value: float, digits: int = 2) -> str:
    return f"{value:.{digits}f}".replace(".", ",")


def _signed2(value: float) -> str:
    return f"{value:+.2f}".replace(".", ",")


def _usd_plain(value: float) -> str:
    return f"${value:,.0f}".replace(",", ".")


def fee_printer_24h_reasons(item: dict) -> list[str]:
    """Syarat 24 jam FEE PRINTER yang gagal untuk satu pool, sebagai teks alasan (``[]`` bila tidak ada).

    Sumber yang sama untuk alasan keluar RINGKASAN (``exit_reasons``) dan catatan scan manual, supaya alasannya
    tidak berbeda. Data kosong (tarif, fee, volume, fee/TVL) sudah dilaporkan sebagai ``data kosong dari server``
    di ``reasons``, jadi di sini hanya kasus volume 0 yang ditambahkan.
    """
    reasons: list[str] = []
    fee_tvl = item.get("fee_tvl")
    if fee_tvl is not None and fee_tvl < FLOW_MIN_FEE_TVL:
        reasons.append(f"Fee/TVL 24 jam {_plain2(fee_tvl)} % di bawah {FLOW_MIN_FEE_TVL:g} %")
    excess = fee_volume_excess(item)
    if excess is not None and excess > FLOW_MAX_FEE_VOLUME_EXCESS:
        reasons.append(f"selisih fee/volume − tarif {_signed2(excess)} di atas batas {_signed2(FLOW_MAX_FEE_VOLUME_EXCESS)}")
    elif excess is None and (item.get("activity") or {}).get("volume") == 0:
        reasons.append("volume 24 jam 0, fee/volume tidak bisa dihitung")
    return reasons


def short_reasons_from(short: dict | None, *, listed_complete: bool = True) -> list[str]:
    """Syarat 12 jam yang gagal dari metrik 12 jam (``short_metrics``), ``[]`` bila tidak ada yang gagal.

    ``None`` = pool tidak ada di listing 12 jam. Bila listing 12 jam sendiri tidak lengkap
    (``listed_complete`` False), alasannya ditulis sebagai data belum lengkap, bukan sebagai pool yang tidak ada.
    Dipakai ``exit_reasons`` dan catatan scan manual (``pool_flow_scan_log``).
    """
    if short is None:
        if not listed_complete:
            return ["listing 12 jam belum lengkap, tidak bisa dicek"]
        return ["tidak ada di listing 12 jam"]
    reasons: list[str] = []
    short_tvl = short.get("fee_tvl")
    if short_tvl is None or short_tvl < FLOW_SHORT_MIN_FEE_TVL:
        reasons.append(f"Fee/TVL 12 jam {_plain2(short_tvl) + ' %' if short_tvl is not None else 'kosong'}"
                       f" di bawah {_plain2(FLOW_SHORT_MIN_FEE_TVL, 1)} %")
    short_excess = fee_volume_excess(short)
    if short_excess is None:
        reasons.append("fee/volume 12 jam atau tarif dasar 12 jam kosong")
    elif short_excess > FLOW_MAX_FEE_VOLUME_EXCESS:
        reasons.append(f"selisih fee/volume 12 jam − tarif {_signed2(short_excess)} di atas batas "
                       f"{_signed2(FLOW_MAX_FEE_VOLUME_EXCESS)}")
    return reasons


def short_rule_of(item: dict) -> bool:
    """Apakah syarat 12 jam berlaku untuk pool/hasil ini.

    Hasil scan membawa pilihan scan (``short_rule``, tombol Filter 12 jam di halaman). Tanpa itu, pakai saklar global
    ``FLOW_SHORT_RULE_ENABLED`` (alert terjadwal dan tes lama).
    """
    return bool(item.get("short_rule", FLOW_SHORT_RULE_ENABLED))


def short_fail_reasons(item: dict) -> list[str]:
    """Syarat 12 jam yang gagal untuk satu pool dari hasil scan. ``[]`` bila saklar 12 jam mati.

    Tidak masuk ``reasons`` (dan tidak mengubah ``passes``), supaya RINGKASAN, alert, dan urutan tidak berubah.
    """
    if not short_rule_of(item):
        return []
    return short_reasons_from(item.get("short"), listed_complete=item.get("short_complete", True))


def exit_reasons(row: dict, short_row: dict | None = None) -> list[str]:
    """Semua syarat yang gagal, dihitung dari data satu pool (``[]`` bila tidak ada yang gagal).

    Dipakai saat pool keluar dari RINGKASAN: alasannya dibaca dari angka pool itu, bukan tebakan.
    Dua syarat filter server (konsentrasi supply dan kepemilikan tunggal) tidak ada di respons per pool,
    jadi tidak bisa dicek ulang di sini. ``short_row`` = data 12 jam pool (hanya bila syarat 12 jam aktif).
    """
    item = evaluate_pool(row)
    reasons: list[str] = []

    holders = item.get("holders")  # filter server: holder token ≥ FLOW_SERVER_MIN_HOLDERS
    if holders is not None and holders < FLOW_SERVER_MIN_HOLDERS:
        reasons.append(f"holder token {int(holders):,} di bawah {FLOW_SERVER_MIN_HOLDERS:,}".replace(",", "."))
    fee_tier = item.get("fee_tier")  # filter server: fee pool ≥ FLOW_SERVER_MIN_FEE_PCT
    if fee_tier is not None and fee_tier < FLOW_SERVER_MIN_FEE_PCT:
        reasons.append(f"tarif fee {_plain2(fee_tier)} % di bawah {_plain2(FLOW_SERVER_MIN_FEE_PCT, 1)} %")
    if str(row.get("pool_type") or "") != "dlmm":  # filter server: pool_type = dlmm
        reasons.append(f"tipe pool {row.get('pool_type') or 'kosong'}, bukan dlmm")
    for side in ("token_x", "token_y"):  # filter server: tidak ada peringatan kritis di token
        side_row = row.get(side) or {}
        critical = [str(w.get("type")) for w in side_row.get("warnings") or []
                    if isinstance(w, dict) and w.get("severity") == "critical"]
        if critical:
            reasons.append(f"peringatan kritis {side_row.get('symbol') or side}: {', '.join(critical)}")

    blocks, _ = security_checks(row)
    reasons.extend(f"keamanan: {text}" for text in blocks)

    tvl = item.get("tvl")
    if tvl is not None and tvl < FLOW_MIN_TVL:
        reasons.append(f"TVL {_usd_plain(tvl)} di bawah {_usd_plain(FLOW_MIN_TVL)}")
    reasons.extend(fee_printer_24h_reasons(item))

    if FLOW_SHORT_RULE_ENABLED:  # syarat tambahan 12 jam (saklar)
        reasons.extend(short_reasons_from(short_metrics(short_row) if short_row is not None else None))

    missing = missing_required_data(item)
    if missing:
        reasons.append("data kosong dari server: " + ", ".join(missing))
    return reasons


# ---------------------------------------------------------------------------
# Aktivitas per pool (volume, swap, rata² swap) untuk kolom tabel dan alert.
# ---------------------------------------------------------------------------

def pool_activity(row: dict) -> dict:
    """Ringkasan aktivitas satu pool (timeframe 24H) dari baris Meteora."""
    volume = _num(row.get("volume"))
    swaps = _num(row.get("swap_count"))
    avg_swap = volume / swaps if (volume is not None and swaps and swaps > 0) else None
    return {
        "pool": str(row.get("pool_address") or ""),
        "name": str(row.get("name") or ""),
        "pool_type": str(row.get("pool_type") or ""),
        "fee_tier": _num(row.get("fee_pct")),
        "tvl": _num(row.get("tvl")),
        "active_tvl": _num(row.get("active_tvl")),
        "fee": _num(row.get("fee")),
        "volume": volume,
        "swaps": swaps,
        "traders": _num(row.get("unique_traders")),
        "avg_swap": avg_swap,
        "fee_active_tvl": _num(row.get("fee_active_tvl_ratio")),
    }


def fmt_ratio_pct(value, digits: int = 2) -> str:
    """Rasio sebagai persen dengan ``digits`` desimal (nilainya kecil, mis. 1,66 %)."""
    if value is None:
        return "—"
    return f"{value * 100:.{digits}f}%".replace(".", ",")


def fmt_times_plain(value) -> str:
    """Angka rasio dengan 2 desimal, mis. ``24,55``. ``—`` bila kosong."""
    if value is None:
        return "—"
    return f"{value:.2f}".replace(".", ",")


def avg_volume_tvl_ratio(result: dict):
    """Rasio avg volume per menit ÷ TVL (``None`` bila salah satu tidak ada atau TVL nol)."""
    avg = result.get("avg_volume")
    tvl = result.get("tvl")
    if avg is None or not tvl:
        return None
    return avg / tvl


def sort_key(result: dict):
    """Urutan tampilan dan alert: rasio avg volume/menit ÷ TVL terbesar dulu.

    Pengurutan lama (fee/active TVL, lalu avg volume) sudah dihapus (2026-11-15).
    Seri: urutan listing (sort stabil).
    """
    return -(avg_volume_tvl_ratio(result) or 0.0)


def avg_fee_tvl_ratio(result: dict):
    """Rasio avg fee per menit ÷ TVL (``None`` bila salah satu tidak ada atau TVL nol)."""
    avg = result.get("avg_fee")
    tvl = result.get("tvl")
    if avg is None or not tvl:
        return None
    return avg / tvl


def fee_volume_pct(item: dict):
    """Fee/volume (%) = fee 24H ÷ volume 24H × 100 (tarif fee efektif per dolar yang diperdagangkan).

    ``None`` bila fee atau volume tidak ada, atau volume ≤ 0.
    """
    activity = item.get("activity") or {}
    fee = activity.get("fee")
    volume = activity.get("volume")
    if fee is None or volume is None or volume <= 0:
        return None
    return fee / volume * 100.0


def fee_volume_excess(item: dict):
    """Fee/volume − tarif dasar (poin persentase). Selisih kecil = fee hampir seluruhnya dari tarif dasar.

    ``None`` bila fee/volume atau tarif dasar (``fee_tier``) tidak ada.
    """
    ratio = fee_volume_pct(item)
    base = item.get("fee_tier")
    if ratio is None or base is None:
        return None
    # dibulatkan agar batas inklusif (±0,1) tidak meleset karena galat floating point
    return round(ratio - base, 9)


def fee_printer_ok(item: dict) -> bool:
    """Syarat FEE PRINTER (permintaan user, 2026-12-12), inklusif:

    - fee/TVL 24H ≥ 5 % (data kosong berarti gugur),
    - fee/volume − tarif dasar ≤ +0,1 poin persentase, inklusif, tanpa batas bawah (2026-12-31, permintaan user;
      data fee/volume kurang berarti gugur).
    Net deposit tidak lagi menjadi syarat (hanya ditampilkan). Keamanan dicek di ``evaluate_pool`` (``passing``).
    """
    fee_tvl = item.get("fee_tvl")
    if fee_tvl is None or fee_tvl < FLOW_MIN_FEE_TVL:
        return False
    excess = fee_volume_excess(item)
    return excess is not None and excess <= FLOW_MAX_FEE_VOLUME_EXCESS


def short_metrics(row: dict) -> dict:
    """Metrik 12 jam satu pool dari listing 12 jam. Bentuknya sama dengan item yang dibaca ``fee_volume_excess``."""
    return {
        "fee_tvl": _num(row.get("fee_tvl_ratio")),  # % (fee 12 jam ÷ TVL × 100)
        "fee_tier": _num(row.get("fee_pct")),
        "activity": pool_activity(row),
    }


def short_fee_tvl(item: dict):
    """Fee/TVL 12 jam (%) atau ``None`` bila pool tidak ada di listing 12 jam."""
    short = item.get("short")
    return short.get("fee_tvl") if short else None


def short_fee_volume_excess(item: dict):
    """Fee/volume − tarif dasar 12 jam (poin persentase) atau ``None``."""
    short = item.get("short")
    return fee_volume_excess(short) if short else None


def short_fee_printer_ok(item: dict) -> bool:
    """Syarat tambahan FEE PRINTER dari listing 12 jam (permintaan user), inklusif:

    - fee/TVL 12 jam ≥ 1,5 % (data kosong berarti gugur),
    - fee/volume − tarif dasar 12 jam ≤ +0,1 poin persentase, inklusif, tanpa batas bawah (2026-12-31).
    Pool yang tidak ada di listing 12 jam gugur.
    """
    fee_tvl = short_fee_tvl(item)
    if fee_tvl is None or fee_tvl < FLOW_SHORT_MIN_FEE_TVL:
        return False
    excess = short_fee_volume_excess(item)
    return excess is not None and excess <= FLOW_MAX_FEE_VOLUME_EXCESS


def fee_printer_sort_key(item: dict):
    """Urut FEE PRINTER: Fee/TVL 24 jam terbesar dulu, lalu Fee/TVL 12 jam terbesar (pemutus seri).

    Kosong di bawah. Permintaan user (2026-12-31): mencari pool terbaik.
    """
    fee_24 = item.get("fee_tvl")
    fee_12 = short_fee_tvl(item)
    return (fee_24 is None, -(fee_24 or 0.0), fee_12 is None, -(fee_12 or 0.0))


def fee_tvl_desc_key(item: dict):
    """Kunci urut Fee/TVL terbesar dulu. Fee/TVL kosong di bawah (permintaan user, 2026-11-30)."""
    fee_tvl = item.get("fee_tvl")
    return (fee_tvl is None, -(fee_tvl or 0.0))


def fee_printer_rows(passing: list) -> list:
    """Pool FEE PRINTER: lolos ``fee_printer_ok`` (24 jam) dan, bila syarat 12 jam berlaku (``short_rule_of``), ``short_fee_printer_ok`` (12 jam). Urut Fee/TVL 24 jam, lalu 12 jam, terbesar dulu.

    Seri: urutan listing (sort stabil).
    """
    rows = [item for item in passing
            if fee_printer_ok(item) and (not short_rule_of(item) or short_fee_printer_ok(item))]
    return sorted(rows, key=fee_printer_sort_key)


def summary_rows(result: dict) -> list:
    """RINGKASAN untuk alert Telegram: hanya pool dari tabel FEE PRINTER. Daftar (row, label), label ``SUMMARY_LABEL``."""
    return [(row, SUMMARY_LABEL) for row in fee_printer_rows(result.get("passing") or [])]


def summary_table_rows(result: dict) -> list:
    """Isi tabel RINGKASAN di halaman: pool FEE PRINTER, urut Fee/TVL terbesar dulu. Daftar (row, label).

    Sejak 2026-12-12 SELISIH BESAR dihapus dari RINGKASAN. Alert dan halaman memakai daftar yang sama.
    """
    return [(row, SUMMARY_LABEL) for row in fee_printer_rows(result.get("passing") or [])]


def best_per_token(items: list, row_of=lambda item: item) -> list:
    """Satu pool per koin (mint token dasar): yang Fee/TVL 24 jam tertinggi (permintaan user, 2026-12-31).

    Hanya untuk tampilan. Urutan asal dipertahankan; seri dimenangkan yang lebih dulu. Baris tanpa mint tidak disaring.
    ``row_of`` = cara mengambil data pool dari item (mis. item tuple (row, label)).
    """
    def rank(item) -> float:
        fee_tvl = row_of(item).get("fee_tvl")
        return float("-inf") if fee_tvl is None else fee_tvl

    best: dict = {}
    for item in items:
        mint = row_of(item).get("mint")
        if not mint:
            continue
        current = best.get(mint)
        if current is None or rank(item) > rank(current):
            best[mint] = item
    kept = {id(item) for item in best.values()}
    return [item for item in items if not row_of(item).get("mint") or id(item) in kept]


def excess_rows(result: dict) -> list:
    """Tabel SELISIH BESAR di halaman: pool dengan fee/volume − tarif dasar di atas +0,1 (hanya positif).

    Fungsi keamanan berlaku (permintaan user, 2026-12-13): hanya pool ``passing`` (tanpa blokir mint/freeze
    aktif atau top holders > 30 %). Fee/TVL dan net deposit tidak dipakai di tabel ini.
    Urut selisih terbesar dulu. Tidak masuk RINGKASAN maupun alert Telegram.
    """
    rows = []
    for item in result.get("passing") or []:
        excess = fee_volume_excess(item)
        if excess is None or excess <= FLOW_MAX_FEE_VOLUME_EXCESS:
            continue
        rows.append(item)
    return sorted(rows, key=lambda item: -fee_volume_excess(item))


# Tabel LAGI TRENDING (permintaan user, 2026-12-31): kandidat SELISIH BESAR yang selisihnya juga positif
# di timeframe kecil. Ketiga timeframe wajib, dan selisihnya minimal nilai ini (inklusif).
TREND_TIMEFRAMES = ("30m", "1h", "4h")
TREND_MIN_EXCESS = 0.5  # poin persentase, minimal (inklusif); permintaan user 2026-12-31, diubah dari 0,25 ke 0,5 (2026-12-31)
TREND_MIN_FEE_TVL = 10.0  # % Fee/TVL 24 jam minimal, inklusif; filter lokal LAGI TRENDING (permintaan user, 2026-12-31)


def timeframe_excess(row: dict):
    """Selisih fee/volume − tarif dasar (poin persentase) dari data satu pool pada timeframe apa pun.

    ``None`` bila volume nol atau kosong, atau tarif dasar tidak ada.
    """
    item = {"activity": pool_activity(row), "fee_tier": _num(row.get("fee_pct"))}
    return fee_volume_excess(item)


def attach_trending(result: dict, fetch) -> None:
    """Isi ``result["trending"]`` (LAGI TRENDING) dan ``result["trending_incomplete"]``.

    Kandidat = baris SELISIH BESAR (``excess_rows``) dengan Fee/TVL 24 jam minimal ``TREND_MIN_FEE_TVL`` (inklusif).
    Kandidat di bawah itu dilewati tanpa mengambil data timeframe. Tiap kandidat dicek ulang di 30m, 1h, dan 4h lewat
    ``fetch(pool, timeframe)`` (``fetch_pool_row``). Pool masuk bila selisih di ketiga timeframe minimal +0,5 (inklusif).
    Pool yang datanya tidak lengkap (kosong atau gagal diambil) tidak ditampilkan, dan dihitung di
    ``trending_incomplete``. Urut Fee/TVL 24 jam terbesar dulu.
    """
    rows: list = []
    incomplete = 0
    for item in excess_rows(result):
        fee_tvl = item.get("fee_tvl")
        if fee_tvl is None or fee_tvl < TREND_MIN_FEE_TVL:
            continue
        trend: dict = {}
        complete = True
        for timeframe in TREND_TIMEFRAMES:
            try:
                row = fetch(item["pool"], timeframe)
            except Exception:  # noqa: BLE001 — satu pool gagal tidak menghentikan tabel lain
                row = None
            excess = timeframe_excess(row) if row else None
            if excess is None:
                complete = False
                break
            trend[timeframe] = excess
        if not complete:
            incomplete += 1
            continue
        if all(value >= TREND_MIN_EXCESS for value in trend.values()):
            rows.append({**item, "trend": trend})
    rows.sort(key=fee_tvl_desc_key)  # Fee/TVL terbesar dulu (permintaan user, 2026-12-31)
    result["trending"] = rows
    result["trending_incomplete"] = incomplete


def ranked(passing: list) -> list:
    """Pool diurutkan dari avg volume per menit ÷ TVL terbesar (urutan top-pool, sama untuk tabel dan alert)."""
    return sorted(passing, key=sort_key)


def most_crowded(result: dict):
    """Pool paling ramai = avg volume per menit terbesar di seluruh hasil scan.

    Hanya memakai data listing, jadi alert tetap ringan.
    """
    ordered = ranked(result.get("passing") or [])
    if not ordered:
        return None
    top = ordered[0]
    activity = top["activity"]
    return {
        "mint": top["mint"],
        "symbol": top["symbol"],
        "pool": top["pool"],
        "pool_name": top["pool_name"],
        "avg_volume": top["avg_volume"],
        "pool_volume": activity["volume"],
        "pool_swaps": activity["swaps"],
        "pool_avg_swap": activity["avg_swap"],
        "row": top,
    }


def _scan(rows: list, errors: list, truncated: bool, timeframe: str, *, rows_short: list | None = None,
          short_complete: bool = True, short_rule: bool = True) -> dict:
    """Evaluasi baris listing (tanpa duplikat pool). ``passing`` = pool yang tidak kena blokir keamanan.

    ``rows_short`` = listing 12 jam. Metrik 12 jam tiap pool ada di ``short`` (``None`` bila pool tidak ada di listing itu).
    Urutan tampilan ada di ``fee_printer_rows``; ``passing`` hanya urut ``sort_key`` (untuk top-pool).
    """
    unique: dict[str, dict] = {}
    for row in rows:
        address = str(row.get("pool_address") or "")
        if address and address not in unique:
            unique[address] = row
    short_by_pool: dict[str, dict] = {}
    for row in rows_short or []:
        address = str(row.get("pool_address") or "")
        if address and address not in short_by_pool:
            short_by_pool[address] = short_metrics(row)
    results = [evaluate_pool(row) for row in unique.values()]
    for item in results:
        item["short"] = short_by_pool.get(item["pool"])
        item["short_complete"] = short_complete
        item["short_rule"] = short_rule
    passing = sorted((r for r in results if r["passes"]), key=sort_key)
    return {
        "timeframe": timeframe,
        "timeframe_short": FLOW_SHORT_TIMEFRAME,
        "short_rule": short_rule,  # syarat 12 jam berlaku untuk scan ini (tombol Filter 12 jam)
        "scanned_at": now_iso(),
        "listing_rows": len(rows),
        "listing_rows_short": len(rows_short or []),
        "listing_errors": len(errors),
        "truncated": bool(truncated),
        "candidates": len(unique),
        "results": results,
        "passing": passing,
    }


def scan_pools(max_pages: int = FLOW_MAX_PAGES, *, listing: tuple | None = None,
               listing_short: tuple | None = None, now_ms: float | None = None,
               short_rule: bool | None = None) -> dict:
    """Scan lengkap: listing 24H (dan 12H bila syarat 12 jam berlaku) → cek keamanan → urutan.

    ``short_rule``: tombol Filter 12 jam. ``None`` = ikut saklar global ``FLOW_SHORT_RULE_ENABLED``.
    Bila mati, listing 12H tidak diambil sama sekali (scan hanya 24H).
    ``listing`` dan ``listing_short`` = (rows, errors, truncated) untuk tes tanpa jaringan.
    ``now_ms`` (opsional): waktu acuan filter server, untuk tes.
    Listing 12H ikut tidak lengkap bila gagal; hasil lalu ditandai ``truncated``.
    """
    short_on = FLOW_SHORT_RULE_ENABLED if short_rule is None else bool(short_rule)
    if listing is not None:
        rows, errors, truncated = listing
    else:
        rows, errors, truncated = fetch_listing(max_pages, server_filter=flow_server_filter(now_ms))
    if not short_on:
        rows_short, errors_short, truncated_short = [], [], False
    elif listing_short is not None:
        rows_short, errors_short, truncated_short = listing_short
    else:
        rows_short, errors_short, truncated_short = fetch_listing(
            max_pages, timeframe=FLOW_SHORT_TIMEFRAME, server_filter=flow_server_filter(now_ms))
    return _scan(rows, [*errors, *errors_short], bool(truncated or truncated_short), FLOW_TIMEFRAME,
                 rows_short=rows_short, short_complete=not (errors_short or truncated_short),
                 short_rule=short_on)


# ---------------------------------------------------------------------------
# State (hanya riwayat alert)
# ---------------------------------------------------------------------------

def empty_state() -> dict:
    return {
        "version": 2,
        "best_alert": {"next_no": 1, "last_no": {}},
        "alerts": [],
        # Snapshot RINGKASAN untuk riwayat masuk/keluar (pool_flow_history.py). None = belum ada baseline.
        "summary_snapshot": None,
    }


def load_state(path: Path | None = None) -> dict:
    path = Path(path) if path is not None else STATE_PATH
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return empty_state()
    state = empty_state()
    if isinstance(data, dict):
        # Kunci lama (watchlist, history, watch_negative) sengaja dibuang.
        state.update({k: v for k, v in data.items() if k in state})
    return state


def save_state(state: dict, path: Path | None = None) -> None:
    path = Path(path) if path is not None else STATE_PATH
    path.write_text(json.dumps(state, ensure_ascii=False, indent=2) + "\n",
                    encoding="utf-8")


# ---------------------------------------------------------------------------
# Alert: RINGKASAN (tiap jam)
# ---------------------------------------------------------------------------

def alert_copy_markup(passing: list) -> dict | None:
    """Inline keyboard: satu tombol 📋 CA per pool. ``copy_text`` (Bot API 7.11+)
    menyalin CA lengkap ke clipboard di aplikasi Telegram. ``None`` bila tidak ada CA."""
    rows = []
    for row in passing:
        mint = row.get("mint") or ""
        if not mint:
            continue
        label = f"📋 CA {row.get('symbol') or '?'}"[:40]
        rows.append([{"text": label, "copy_text": {"text": mint}}])
    return {"inline_keyboard": rows} if rows else None


def alert_link_lines(mint: str, pool: str) -> list[str]:
    """Baris CA (tap untuk salin) dan tautan berlabel: GMGN · Dex · Meteora · HawkFi."""
    lines: list[str] = []
    if mint:
        lines.append(f"🧬 <code>{_h(mint)}</code>")
    links_row = []
    if mint:
        links_row.append(f'<a href="{_h(links.gmgn_token_url(mint))}">GMGN</a>')
        links_row.append(f'<a href="{_h(links.dexscreener_token_url(mint))}">DexScreener</a>')
    if pool:
        links_row.append(f'<a href="{_h(links.meteora_dlmm_url(pool))}">Meteora</a>')
        links_row.append(f'<a href="{_h(links.hawkfi_meteora_url(pool))}">HawkFi</a>')
    if links_row:
        lines.append("🔗 " + " · ".join(links_row))
    return lines


def summary_alert_text(no: int, entries: list, seen: dict) -> str:
    """Alert Telegram RINGKASAN: pool dari tabel FEE PRINTER, satu blok per pool.

    Tiap blok: nama, label asal tabel, tag baru/sudah pernah, fee/volume dan selisih, peringatan, tautan.
    ``entries`` = hasil ``summary_rows`` (row, label). ``seen`` = ``best_alert.last_no`` sebelum alert ini.
    """
    lines = [
        f"<b>alert #{no}</b>",
        "📋 RINGKASAN Scan ALL (24H)",
        "━━━━━━━━━━━━━━━━━━",
    ]
    for row, label in entries:
        pool = row["pool"]
        seen_no = seen.get(pool)
        tag = f"🔁 sudah pernah · alert #{seen_no}" if seen_no else "🆕 baru"
        name = row.get("pool_name") or pool[:6]
        lines.append("")
        lines.append(f"<b>{_h(row['symbol'])}</b> · {_h(name)}  [{_h(label)}]  {tag}")
        lines.append(f"📊 fee/volume {fmt_pct2(fee_volume_pct(row))} · selisih {fmt_pct2(fee_volume_excess(row))}"
                     f" · net {fmt_usd(row.get('net_deposits'))}")
        if row.get("warnings"):
            lines.append("⚠️ Peringatan keamanan: " + _h("; ".join(row["warnings"])))
        lines.extend(alert_link_lines(row.get("mint") or "", pool))
    return "\n".join(lines)


def heartbeat_text(result: dict | None = None, error: str | None = None, now: str | None = None) -> str:
    """Pesan cron (permintaan user, 2026-11-24): dikirim tiap run bila tidak ada pool FEE PRINTER,
    atau saat scan gagal. Tujuannya agar user tahu cron berjalan. Tidak mengubah state.
    """
    lines = [f"💓 <b>Pool Flow cron jalan</b> · {_h(now or now_iso())}"]
    if error is not None:
        lines.append(f"❌ Scan gagal: {_h(error)}")
        return "\n".join(lines)
    result = result or {}
    lines.append(f"📡 listing 24H: {result.get('listing_rows', 0)} baris · "
                 f"dievaluasi {result.get('candidates', 0)} · lolos {len(result.get('passing') or [])}")
    lines.append("🔎 FEE PRINTER: 0 pool (tidak ada yang memenuhi kriteria)")
    if result.get("listing_errors"):
        lines.append(f"⚠️ halaman listing gagal: {result['listing_errors']}")
    if result.get("truncated"):
        lines.append("⚠️ listing belum lengkap (terpotong)")
    return "\n".join(lines)


def apply_summary_alert(state: dict, entries: list) -> tuple[str | None, dict | None]:
    """Teks RINGKASAN + tombol 📋 CA per pool. ``(None, None)`` bila tidak ada pool yang memenuhi kriteria."""
    if not entries:
        return None, None
    no = int(state["best_alert"]["next_no"])
    seen = state["best_alert"]["last_no"]
    text = summary_alert_text(no, entries, seen)
    pools = [row["pool"] for row, _label in entries]
    for pool in pools:
        seen[pool] = no
    state["best_alert"]["next_no"] = no + 1
    state["alerts"].append({"no": no, "kind": "summary", "at": now_iso(), "pools": pools})
    del state["alerts"][:-FLOW_ALERT_CAP]
    return text, alert_copy_markup([row for row, _label in entries])


# ---------------------------------------------------------------------------
# Telegram (secret yang sama dengan Sweep: TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID)
# ---------------------------------------------------------------------------

TELEGRAM_CHUNK = 3800  # batas Telegram 4096 karakter; sisakan ruang


def split_for_telegram(text: str, limit: int = TELEGRAM_CHUNK) -> list[str]:
    """Pecah teks per baris agar tiap bagian ≤ ``limit`` karakter."""
    parts: list[str] = []
    current = ""
    for line in text.split("\n"):
        while len(line) > limit:  # baris tunggal yang terlalu panjang
            if current:
                parts.append(current)
                current = ""
            parts.append(line[:limit])
            line = line[limit:]
        candidate = f"{current}\n{line}" if current else line
        if len(candidate) > limit:
            parts.append(current)
            current = line
        else:
            current = candidate
    if current:
        parts.append(current)
    return parts


def send_telegram(text: str, reply_markup: dict | None = None) -> tuple[bool, str]:
    """Kirim pesan (dipecah bila panjang). ``reply_markup`` (mis. tombol copy CA)
    dipasang di bagian terakhir. ``(False, alasan)`` bila gagal."""
    chunks = split_for_telegram(text)
    for index, chunk in enumerate(chunks):
        markup = reply_markup if index == len(chunks) - 1 else None
        ok, error = _send_telegram_once(chunk, markup)
        if not ok:
            return False, error
    return True, ""


def _send_telegram_once(text: str, reply_markup: dict | None = None) -> tuple[bool, str]:
    token = (os.environ.get(ENV_TOKEN) or "").strip()
    chat = (os.environ.get(ENV_CHAT) or "").strip()
    if not token or not chat:
        return False, "kredensial Telegram belum dipasang"
    url = f"https://api.telegram.org/bot{token}/sendMessage"
    body = {"chat_id": chat, "text": text, "parse_mode": "HTML",
            "disable_web_page_preview": True}
    if reply_markup:
        body["reply_markup"] = reply_markup
    payload = json.dumps(body).encode("utf-8")
    request = urllib.request.Request(
        url, data=payload, headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=HTTP_TIMEOUT):
            return True, ""
    except Exception as exc:  # noqa: BLE001
        return False, str(exc)[:160]

# -*- coding: utf-8 -*-
"""UI main app: 🏆 Scan ALL (24H) dengan RINGKASAN (FEE PRINTER) di atas tabel FEE PRINTER, satu tombol SCAN ALL.

Logika ada di ``pool_flow.py``; modul ini hanya menampilkan hasil scan.
Scan tidak menulis berkas apa pun.

Tabel dibuat HTML dengan lebar minimum dan scroll horizontal (AGENTS.md,
"Mobile UI invariant": semua kolom tetap ada, tanpa kartu dan tanpa kolom
yang disembunyikan).
"""
from __future__ import annotations

import functools
import html as _html

import pool_flow as pf
import pool_flow_history as pfh
import pool_flow_scan_log as pfl
from links import external_links_html, pool_links_html

RESULT_KEY = "pool_flow_result"
SHORT_TOGGLE_KEY = "pool_flow_short_rule"  # tombol Filter 12 jam (per sesi browser)
BUTTON_LABEL = "SCAN ALL"
# Warna tabel (permintaan user): FEE PRINTER biru. Nama warna untuk st.markdown.
SLOW_FEE_PRINTER_COLOR = "blue"  # warna border tabel (tidak dipakai untuk judul lagi)
FEE_PRINTER_TITLE_CLASS = "fee-printer-title"  # judul FEE PRINTER: hijau tua menyala, lihat dashboard_components.render_styles
SLOW_FEE_PRINTER_BORDER = "rgba(59,130,246,.85)"
DEFAULT_BORDER = "rgba(128,128,128,.35)"

# Kolom rincian 12 jam (permintaan user): sama di tabel FEE PRINTER dan RINGKASAN.
# Dimatikan bersama saklar syarat 12 jam (permintaan user, 2026-12-24: kolomnya ikut dihapus sementara).
SHORT_DETAIL_HEADERS_ON = ["Fee/TVL 12 jam", "Selisih fee/vol 12 jam"]


def _short_on(short_on: bool | None) -> bool:
    """Syarat 12 jam berlaku untuk tampilan ini. ``None`` = saklar global ``FLOW_SHORT_RULE_ENABLED``."""
    return pf.FLOW_SHORT_RULE_ENABLED if short_on is None else bool(short_on)


def _rule_parts(short_on: bool | None = None) -> tuple:
    """Teks syarat 12 jam untuk caption: (jam yang dipakai, tambahan di ringkasan, tambahan di FEE PRINTER)."""
    if _short_on(short_on):
        return ("24 jam dan 12 jam", f" dan ≥ {pf.FLOW_SHORT_MIN_FEE_TVL:g} % 12 jam",
                f" dan ≥ {pf.FLOW_SHORT_MIN_FEE_TVL:g} % (12 jam)")
    return ("24 jam", "", "")


def _short_detail_headers(short_on: bool | None = None) -> list:
    """Judul kolom 12 jam di RINGKASAN: kosong bila syarat 12 jam tidak berlaku (tombol Filter 12 jam mati)."""
    return list(SHORT_DETAIL_HEADERS_ON) if _short_on(short_on) else []


def _fp_short_headers(short_on: bool | None = None) -> list:
    """Kolom 12 jam di tabel FEE PRINTER: selalu tampil sebagai info (permintaan user, 2026-12-31).

    Tidak menyaring pool. Bila Filter 12 jam mati, nilainya "—" (listing 12 jam tidak diambil).
    """
    return list(SHORT_DETAIL_HEADERS_ON)


def _table_headers(short_on: bool | None = None) -> list:
    return ["Token / pool", "TVL", "Fee tier", "Fee/volume", "Selisih fee/volume − tarif",
            "Fee/TVL", *_fp_short_headers(short_on), "Net deposit", "Avg volume/menit (pool)",
            "Avg volume/menit ÷ TVL", "Avg fee/menit ÷ TVL",
            "Volume 24H (pool)", "Peringatan keamanan"]



def _filter_caption(short_on: bool | None = None) -> str:
    jam, _cap, tail = _rule_parts(short_on)
    return ("Filter server: Timeframe 24H · kategori all · urut fee/active TVL · dlmm · "
            "holders ≥ 1.500 · fee ≥ 0.5% · fee/TVL 24 jam ≥ 1 % · tanpa peringatan kritis token · "
            "tanpa konsentrasi/kepemilikan tunggal tinggi. "
            "Syarat lokal: TVL ≥ $5.000 · "
            f"FEE PRINTER: fee/TVL 24 jam ≥ {pf.FLOW_MIN_FEE_TVL:g} %{tail} · fee/volume − tarif dasar ≤ +0,1 "
            f"({jam}).")


def _render_scan_result(result: dict) -> None:
    import streamlit as st

    passing = result.get("passing") or []
    if result.get("truncated"):
        st.warning("Listing belum lengkap: pengambilan berhenti sebelum semua halaman "
                   f"terambil (batas {pf.FLOW_MAX_PAGES} halaman atau ada halaman gagal), "
                   "sebagian pool belum terambil.")
    if not passing:
        st.info("Tidak ada pool dari listing.")
        _render_scan_details(result, passing)
        return
    rows = pf.best_per_token(pf.fee_printer_rows(passing))
    top = pf.most_crowded(result)
    top_pool = top["pool"] if top else None
    short_on = pf.short_rule_of(result)  # syarat 12 jam berlaku untuk scan ini (tombol Filter 12 jam)
    jam, _cap, tail = _rule_parts(short_on)
    order = "urut Fee/TVL 24 jam, lalu 12 jam, terbesar dulu" if short_on else "urut Fee/TVL 24 jam, terbesar dulu"
    info_12j = "" if short_on else "Filter 12 jam mati, kolom 12 jam kosong · "
    # Semua tabel di halaman tertutup secara default (permintaan user, 2026-12-31).
    with st.expander(f"FEE PRINTER · {len(rows)} pool", expanded=False):
        st.markdown(f'<span class="{FEE_PRINTER_TITLE_CLASS}">FEE PRINTER</span>', unsafe_allow_html=True)
        st.markdown(f"*· {len(rows)} pool · fee/TVL ≥ {pf.FLOW_MIN_FEE_TVL:g} % (24 jam){tail} · "
                    f"{info_12j}"
                    f"fee/volume − tarif dasar ≤ +0,1 ({jam}) · "
                    f"{order}*")
        _render_pool_table(rows, "Tidak ada pool untuk FEE PRINTER.", top_pool,
                           accent=SLOW_FEE_PRINTER_BORDER,
                           builder=functools.partial(_fee_printer_table_html, short_on=short_on))
    _render_scan_details(result, passing)


def _render_scan_details(result: dict, passing: list) -> None:
    """Keterangan hasil scan. Diletakkan paling bawah, di bawah semua tabel (permintaan user, 2026-12-31)."""
    import streamlit as st

    st.caption(
        f"Listing {result.get('listing_rows', 0)} baris · pool dievaluasi "
        f"{result.get('candidates', 0)} · ditampilkan {len(passing)} · "
        f"dicatat {result.get('scanned_at', '')}"
        + (f" · {result['listing_errors']} halaman listing gagal"
           if result.get("listing_errors") else ""))
    if passing:
        st.caption("Geser tabel ke kanan untuk melihat semua kolom. Keamanan: pool dengan mint/freeze "
                   "authority aktif atau top holders > 30 % dibuang; peringatan muncul bila top holders "
                   "> 15 %, dev > 5 %, atau LP keluar lebih besar dari masuk saat TVL < $50K. "
                   "Pool yang data wajibnya kosong dari server tidak ditampilkan. "
                   "Baris kuning = pool teratas (avg volume/menit ÷ TVL terbesar).")


def _summary_headers(short_on: bool | None = None) -> list:
    return ["Token / pool", "Asal tabel", "Fee tier", "Fee/volume", "Selisih fee/volume − tarif", "Net deposit",
            "TVL", "Fee/TVL", *_short_detail_headers(short_on), "Peringatan keamanan"]
SUMMARY_BORDER = "rgba(34,197,94,.85)"  # hijau: RINGKASAN (permintaan user, 2026-11-15)
# Badge asal tabel: warna sama dengan judul/border tabel di halaman.
_SUMMARY_BADGE = {
    # Badge FEE PRINTER: teks hijau tua menyala (iframe tidak memakai CSS app, jadi gaya inline).
    pf.SUMMARY_LABEL: ("background:rgba(59,130,246,.28);color:#14532d;font-weight:800;"
                            "text-shadow:0 0 6px rgba(34,197,94,.85),0 0 14px rgba(22,163,74,.5)"),
}


def _summary_table_html(entries: list, short_on: bool | None = None) -> str:
    """RINGKASAN compact: token/pool, asal tabel, fee tier, fee/volume, selisih fee/volume − tarif dasar, net deposit, TVL, Fee/TVL, peringatan keamanan."""
    body = []
    for row, label in entries:
        badge = (f"<span style='{_SUMMARY_BADGE.get(label, '')};padding:2px 10px;"
                 f"border-radius:999px;font-weight:600;white-space:nowrap'>"
                 f"{_html.escape(label)}</span>")
        cells = [
            _cell_token_html(row),
            badge,
            _html.escape(f"{row['fee_tier']:g}%" if row.get("fee_tier") is not None else "—"),
            _html.escape(pf.fmt_pct2(pf.fee_volume_pct(row))),
            _html.escape(pf.fmt_pct2(pf.fee_volume_excess(row))),
            _html.escape(pf.fmt_usd(row.get("net_deposits"))),
            _html.escape(pf.fmt_usd(row.get("tvl"))),
            _html.escape(pf.fmt_pct2(row.get("fee_tvl"))),
            *_short_detail_cells(row, short_on),
            _html.escape("; ".join([*(row.get("reasons") or []), *(row.get("warnings") or [])]) or "—"),
        ]
        body.append((cells, False))
    return _table_html(_summary_headers(short_on), body, SUMMARY_BORDER)


def _render_summary(result: dict) -> None:
    import streamlit as st

    entries = pf.best_per_token(pf.summary_table_rows(result), row_of=lambda entry: entry[0])
    short_on = pf.short_rule_of(result)
    jam, cap, _tail = _rule_parts(short_on)
    st.markdown("**:green[RINGKASAN]**")
    st.caption(f"Pool FEE PRINTER (fee/TVL ≥ {pf.FLOW_MIN_FEE_TVL:g} % 24 jam{cap}, fee/volume − tarif dasar ≤ +0,1 "
               f"{jam}). Satu baris per pool.")
    if not entries:
        st.info("Belum ada pool yang memenuhi kriteria ringkasan.")
        return
    document = ("<!doctype html><html><head><meta charset=\"utf-8\">"
                f"<style>{_COPY_CSS}</style></head><body>"
                f"{_summary_table_html(entries, short_on)}{_COPY_SCRIPT}</body></html>")
    st.iframe(document, height="content", width="stretch")


EXCESS_HEADERS = ["Token / pool", "Fee tier", "Fee/volume", "Selisih fee/volume − tarif", "Fee/TVL",
                  "Net deposit", "TVL", "Peringatan keamanan"]
EXCESS_BORDER = "rgba(239,68,68,.85)"  # merah: tabel SELISIH BESAR terpisah (permintaan user, 2026-12-13)


def _excess_table_html(entries: list) -> str:
    """Tabel SELISIH BESAR: token/pool, tarif, fee/volume, selisih, Fee/TVL, net, TVL, dan alasan/peringatan."""
    body = []
    for row in entries:
        cells = [
            _cell_token_html(row),
            _html.escape(f"{row['fee_tier']:g}%" if row.get("fee_tier") is not None else "—"),
            _html.escape(pf.fmt_pct2(pf.fee_volume_pct(row))),
            _html.escape(pf.fmt_pct2(pf.fee_volume_excess(row))),
            _html.escape(pf.fmt_pct2(row.get("fee_tvl"))),
            _html.escape(pf.fmt_usd(row.get("net_deposits"))),
            _html.escape(pf.fmt_usd(row.get("tvl"))),
            _html.escape("; ".join([*(row.get("reasons") or []), *(row.get("warnings") or [])]) or "—"),
        ]
        body.append((cells, False))
    return _table_html(EXCESS_HEADERS, body, EXCESS_BORDER)


def _render_excess(result: dict) -> None:
    import streamlit as st

    entries = pf.best_per_token(pf.excess_rows(result))
    st.caption("Pool dengan fee/volume − tarif dasar di atas +0,1 (hanya selisih positif). Tabel terpisah: "
               "tidak masuk RINGKASAN maupun alert Telegram. Pool yang kena blokir keamanan tidak ditampilkan. "
               "Urut selisih terbesar dulu.")
    if not entries:
        st.info("Tidak ada pool dengan selisih di atas +0,1 setelah fungsi keamanan.")
        return
    document = ("<!doctype html><html><head><meta charset=\"utf-8\">"
                f"<style>{_COPY_CSS}</style></head><body>"
                f"{_excess_table_html(entries)}{_COPY_SCRIPT}</body></html>")
    st.iframe(document, height="content", width="stretch")


TREND_HEADERS = ["Token / pool", "Fee tier", "Selisih 30 menit", "Selisih 1 jam", "Selisih 4 jam",
                 "Selisih 24 jam", "Fee/TVL", "Net deposit", "TVL", "Peringatan keamanan"]
TREND_BORDER = "rgba(245,158,11,.9)"  # oranye: tabel LAGI TRENDING terpisah (permintaan user, 2026-12-31)


def _trending_table_html(entries: list) -> str:
    """Tabel LAGI TRENDING: selisih fee/volume − tarif dasar di 30 menit, 1 jam, 4 jam, dan 24 jam."""
    body = []
    for row in entries:
        trend = row.get("trend") or {}
        cells = [
            _cell_token_html(row),
            _html.escape(f"{row['fee_tier']:g}%" if row.get("fee_tier") is not None else "—"),
            _html.escape(pf.fmt_pct2(trend.get("30m"))),
            _html.escape(pf.fmt_pct2(trend.get("1h"))),
            _html.escape(pf.fmt_pct2(trend.get("4h"))),
            _html.escape(pf.fmt_pct2(pf.fee_volume_excess(row))),
            _html.escape(pf.fmt_pct2(row.get("fee_tvl"))),
            _html.escape(pf.fmt_usd(row.get("net_deposits"))),
            _html.escape(pf.fmt_usd(row.get("tvl"))),
            _html.escape("; ".join(row.get("warnings") or []) or "—"),
        ]
        body.append((cells, False))
    return _table_html(TREND_HEADERS, body, TREND_BORDER)


def _render_trending(result: dict) -> None:
    import streamlit as st

    entries = pf.best_per_token(result.get("trending") or [])
    st.caption("Pool SELISIH BESAR dengan Fee/TVL 24 jam minimal 10 % dan selisih fee/volume − tarif dasar minimal +0,5 "
               "pada 30 menit, 1 jam, dan 4 jam "
               "(ketiganya wajib). Syarat lain sama dengan SELISIH BESAR. Tabel terpisah; tidak masuk RINGKASAN "
               "maupun alert Telegram. Urut Fee/TVL terbesar dulu.")
    incomplete = result.get("trending_incomplete") or 0
    if incomplete:
        st.warning(f"Data 30 menit, 1 jam, atau 4 jam tidak lengkap untuk {incomplete} pool. "
                   "Pool itu tidak ditampilkan.")
    if not entries:
        st.info("Tidak ada pool dengan Fee/TVL 24 jam minimal 10 % dan selisih minimal +0,5 pada 30 menit, 1 jam, dan 4 jam.")
        return
    document = ("<!doctype html><html><head><meta charset=\"utf-8\">"
                f"<style>{_COPY_CSS}</style></head><body>"
                f"{_trending_table_html(entries)}{_COPY_SCRIPT}</body></html>")
    st.iframe(document, height="content", width="stretch")


HISTORY_HEADERS = ["Waktu (UTC)", "Kejadian", "Token / pool", "Grup", "Fee/TVL terakhir",
                   "Selisih fee/volume − tarif", "Net deposit", "Alasan"]
_HISTORY_EVENT_STYLE = {
    pfh.EVENT_NEW: "color:#14532d;font-weight:700",
    pfh.EVENT_OUT: "color:#7f1d1d;font-weight:700",
}


def _history_table_html(events: list) -> str:
    """Tabel riwayat RINGKASAN: satu baris per kejadian, terbaru dulu."""
    body = []
    for event in events:
        kind = str(event.get("event") or "")
        pool = str(event.get("pool") or "")
        cells = [
            _html.escape(str(event.get("at") or "")),
            f"<span style='{_HISTORY_EVENT_STYLE.get(kind, '')}'>{_html.escape(kind)}</span>",
            _html.escape(f"{event.get('symbol') or '—'} · {pool}"),
            _html.escape(str(event.get("label") or "—")),
            _html.escape(pf.fmt_pct2(event.get("fee_tvl"))),
            _html.escape(pf.fmt_pct2(event.get("excess"))),
            _html.escape(pf.fmt_usd(event.get("net"))),
            _html.escape(str(event.get("reason") or "—")),
        ]
        body.append((cells, False))
    return _table_html(HISTORY_HEADERS, body, DEFAULT_BORDER)


def _render_history() -> None:
    import streamlit as st

    events = pfh.read_events(limit=50)
    st.caption("Pool yang masuk atau keluar dari RINGKASAN, dicatat tiap scan terjadwal "
               "(50 kejadian terakhir, file pool_flow_history.jsonl). Scan manual di halaman ini tidak mencatat riwayat.")
    if not events:
        st.info("Belum ada kejadian. Riwayat mulai terisi setelah scan terjadwal berikutnya.")
        return
    document = ("<!doctype html><html><head><meta charset=\"utf-8\">"
                f"<style>{_COPY_CSS}</style></head><body>"
                f"{_history_table_html(events)}</body></html>")
    st.iframe(document, height="content", width="stretch")


def _render_pool_table(rows: list, empty_text: str, top_pool: str | None = None,
                       accent: str = DEFAULT_BORDER, builder=None) -> None:
    import streamlit as st

    if not rows:
        st.info(empty_text)
        return
    # st.iframe (bukan components.v1.html): HTML dirender di iframe agar tombol copy CA bisa berjalan.
    # height="content": iframe mengikuti tinggi tabel (tanpa ruang kosong di bawah tabel, 2026-11-18).
    st.iframe(_result_document(rows, top_pool, accent, builder=builder),
              height="content", width="stretch")


def _table_html(headers: list, body: list, accent: str, *, align: list | None = None,
                readable: bool = False) -> str:
    """Pembungkus tabel HTML. ``body`` = [(sel-sel teks HTML, baris_teratas)].

    ``readable`` (tabel SLOW, permintaan user 2026-11-23): judul boleh turun baris, angka rata
    kanan dengan digit sejajar, kolom Token menempel saat digeser, dan baris belang.
    """
    align = align or ["left"] * len(headers)
    if readable:
        head_bg, zebra_bg = "#f1f5f9", "#f8fafc"
        th_base = ("padding:8px 10px;font-weight:600;vertical-align:bottom;white-space:normal;"
                   "min-width:78px;border-bottom:2px solid rgba(128,128,128,.45);background:"
                   + head_bg)  # latar judul; sel Token (sticky) memakai latar yang sama
    else:
        th_base = ("padding:6px 8px;white-space:nowrap;"
                   "border-bottom:1px solid rgba(128,128,128,.45)")

    def th_style(i: int) -> str:
        style = f"text-align:{align[i]};{th_base}"
        if readable and i == 0:
            style += ";position:sticky;left:0;z-index:2"
        return style

    head = "".join(
        f"<th style='{th_style(i)}'>{_html.escape(title)}</th>"
        for i, title in enumerate(headers))
    rows_html = []
    for r, (cells, is_top) in enumerate(body):
        if readable:
            bg = TOP_ROW_SOLID if is_top else (zebra_bg if r % 2 else "#ffffff")
            tds = "".join(
                f"<td style='padding:8px 10px;vertical-align:top;text-align:{align[i]};"
                f"border-bottom:1px solid rgba(128,128,128,.2);font-variant-numeric:tabular-nums;"
                f"white-space:{'normal' if i == 0 else 'nowrap'};background:{bg}"
                + (";position:sticky;left:0;z-index:1" if i == 0 else "")
                + f"'>{cell}</td>"
                for i, cell in enumerate(cells))
            highlight = " style='font-weight:600'" if is_top else ""
        else:
            tds = "".join(
                f"<td style='padding:6px 8px;vertical-align:top;border-bottom:1px solid "
                f"rgba(128,128,128,.2);white-space:{'normal' if i == 0 else 'nowrap'}'>{cell}</td>"
                for i, cell in enumerate(cells))
            highlight = (f" style='background:{TOP_ROW_BG};font-weight:600'" if is_top else "")
        rows_html.append(f"<tr{highlight}>{tds}</tr>")
    return (
        "<div style='overflow-x:auto;-webkit-overflow-scrolling:touch;"
        f"border:2px solid {accent};border-radius:8px'>"
        "<table style='border-collapse:collapse;width:100%;min-width:1100px;"
        "font-size:13px;line-height:1.4'>"
        f"<thead><tr>{head}</tr></thead><tbody>{''.join(rows_html)}</tbody></table></div>"
    )


def _fp_short_cells(row: dict, short_on: bool | None = None) -> list:
    """Sel 12 jam di tabel FEE PRINTER (info, selalu tampil). "—" bila pool tidak ada di listing 12 jam atau 12 jam mati."""
    return [
        _html.escape(pf.fmt_pct2(pf.short_fee_tvl(row))),
        _html.escape(pf.fmt_pct2(pf.short_fee_volume_excess(row))),
    ]


def _short_detail_cells(row: dict, short_on: bool | None = None) -> list:
    """Sel rincian 12 jam (``_short_detail_headers``), sudah di-escape. Kosong bila syarat 12 jam tidak berlaku."""
    if not _short_on(short_on):
        return []
    return [
        _html.escape(pf.fmt_pct2(pf.short_fee_tvl(row))),
        _html.escape(pf.fmt_pct2(pf.short_fee_volume_excess(row))),
    ]


def _fee_printer_table_html(rows: list, top_pool: str | None = None, accent: str = DEFAULT_BORDER,
                            short_on: bool | None = None) -> str:
    """Tabel FEE PRINTER (24H). Satu baris per pool, urut Fee/TVL terbesar (urutan dari pemanggil).

    Baris pool teratas (``top_pool``, avg volume/menit ÷ TVL terbesar) diberi latar kuning.
    Judul boleh turun baris; angka rata kanan; kolom Token menempel saat digeser.
    """
    body = []
    for row in rows:
        cells = [
            _cell_token_html(row),
            _html.escape(pf.fmt_usd(row["tvl"])),
            _html.escape(f"{row['fee_tier']:g}%" if row["fee_tier"] is not None else "—"),
            _html.escape(pf.fmt_pct2(pf.fee_volume_pct(row))),
            _html.escape(pf.fmt_pct2(pf.fee_volume_excess(row))),
            _html.escape(pf.fmt_pct2(row.get("fee_tvl"))),
            *_fp_short_cells(row, short_on),
            _html.escape(pf.fmt_usd(row.get("net_deposits"))),
            _html.escape(pf.fmt_usd2(row["avg_volume"])),
            _html.escape(pf.fmt_ratio_pct(pf.avg_volume_tvl_ratio(row))),
            _html.escape(pf.fmt_ratio_pct(pf.avg_fee_tvl_ratio(row), digits=3)),
            _html.escape(pf.fmt_usd(row["activity"]["volume"])),
            _html.escape("; ".join(row.get("warnings") or []) or "—"),
        ]
        body.append((cells, top_pool is not None and row["pool"] == top_pool))
    headers = _table_headers(short_on)
    align = ["left"] + ["right"] * (len(headers) - 2) + ["left"]
    return _table_html(headers, body, accent, align=align, readable=True)


COPY_LABEL = "📋 CA"
TOP_ROW_BG = "rgba(250,204,21,.28)"  # kuning: pool teratas (permintaan user, 2026-11-15)
TOP_ROW_SOLID = "#fef1be"  # TOP_ROW_BG di atas putih, untuk sel yang menempel (sticky)

# Markdown Streamlit membuang <script>, jadi tabel dirender di dalam komponen HTML
# (iframe) yang mengizinkan JavaScript. Tombol copy hanya menyalin CA; tidak ada
# perubahan pada tautan.
_COPY_SCRIPT = """
<script>
function copyCa(btn) {
  var text = btn.getAttribute('data-ca') || '';
  function done(ok) {
    btn.textContent = ok ? '✅ Tersalin' : '❌ Gagal';
    setTimeout(function () { btn.textContent = '%s'; }, 1500);
  }
  function fallback() {
    var t = document.createElement('textarea');
    t.value = text;
    t.setAttribute('readonly', '');
    t.style.position = 'fixed';
    t.style.opacity = '0';
    document.body.appendChild(t);
    t.select();
    var ok = false;
    try { ok = document.execCommand('copy'); } catch (e) { ok = false; }
    document.body.removeChild(t);
    done(ok);
  }
  if (navigator.clipboard && window.isSecureContext) {
    navigator.clipboard.writeText(text).then(function () { done(true); }, fallback);
  } else {
    fallback();
  }
}
</script>
""" % COPY_LABEL

_COPY_CSS = (
    "body{margin:0;background:#ffffff;color:#000000;"
    "font-family:'Source Sans Pro',sans-serif;}"
    ".copy-ca{font-size:12px;font-weight:700;color:#1d4ed8;background:#eff6ff;"
    "border:1px solid #93c5fd;border-radius:6px;padding:1px 7px;margin-left:.3rem;"
    "cursor:pointer;white-space:nowrap;font-family:inherit;}"
    ".copy-ca:hover{background:#dbeafe;}"
)


def _copy_button_html(ca: str) -> str:
    if not ca:
        return ""
    return (f'<button type="button" class="copy-ca" data-ca="{_html.escape(ca, quote=True)}" '
            f'onclick="copyCa(this)">{COPY_LABEL}</button>')


def _result_document(rows: list, top_pool: str | None = None,
                     accent: str = DEFAULT_BORDER, builder=None) -> str:
    """Dokumen HTML utuh untuk komponen: tabel + skrip copy CA."""
    make_table = builder or _fee_printer_table_html
    return ("<!doctype html><html><head><meta charset=\"utf-8\">"
            f"<style>{_COPY_CSS}</style></head><body>"
            f"{make_table(rows, top_pool, accent)}{_COPY_SCRIPT}</body></html>")


def _cell_token_html(row: dict) -> str:
    """Nama token + pool, CA lengkap, dan link. Dipakai di dalam sel tabel."""
    name = _html.escape(f"{row['symbol']} · {row['pool_name'] or row['pool'][:8]}")
    ca = _html.escape(row.get("mint") or "")
    parts = [f"<b style='font-size:14px'>{name}</b>"]
    if ca:
        parts.append(f"<code style='font-size:11px;word-break:break-all;"
                     f"white-space:normal'>{ca}</code>")
    links_html = " &nbsp; ".join(part for part in (
        external_links_html(row.get("mint") or ""),
        pool_links_html(row.get("pool") or ""),
    ) if part)
    copy_html = _copy_button_html(row.get("mint") or "")
    if links_html or copy_html:
        parts.append(f"<span style='font-size:12px'>{links_html}{copy_html}</span>")
    return "<br>".join(parts)


def manual_scan(short_rule: bool | None = None) -> dict:
    """Scan manual (tombol SCAN ALL). Hasilnya juga dicatat ke ``pool_flow_scan_log.jsonl`` (permintaan user, 2026-12-29).

    ``short_rule``: tombol Filter 12 jam. ``None`` = saklar global. Mati = scan hanya 24 jam.
    """
    result = pf.scan_pools(short_rule=short_rule)
    pfl.append_scan_log(result, source="manual")
    pf.attach_trending(result, pf.fetch_pool_row)  # LAGI TRENDING: cek 30m, 1h, 4h per kandidat SELISIH BESAR
    return result


SCAN_LOG_HEADERS = ["Waktu (UTC)", "Timeframe", "Baris listing", "Pool dievaluasi", "FEE PRINTER",
                    "Halaman listing gagal", "Terpotong"]
SCAN_LOG_POOL_HEADERS = ["Token / pool", "Fee/TVL 24 jam", "Selisih fee/volume − tarif", "Fee/TVL 12 jam",
                         "Selisih fee/volume 12 jam", "TVL", "Holders", "Net deposit", "Lolos keamanan",
                         "Syarat 24 jam", "FEE PRINTER", "Alasan gugur"]
SCAN_LOG_BLUE = "rgba(59,130,246,.85)"


def _yes_no(flag) -> str:
    return "ya" if flag else "tidak"


def _scan_log_fee_printer_names(entry: dict) -> list:
    """Nama FEE PRINTER pada satu scan: satu pool per koin (Fee/TVL 24 jam tertinggi).

    Catatan lama tanpa ``pools`` memakai daftar tersimpan apa adanya. Catatan lama tanpa ``mint`` tidak disaring.
    """
    if entry.get("pools"):
        pools = [pool for pool in entry["pools"] if pool.get("fee_printer")]
        names = [str(pool.get("symbol") or "") for pool in pf.best_per_token(pools)]
    else:
        names = [str(s or "") for s in (entry.get("fee_printer") or [])]
    return [name for name in names if name]


def _scan_log_table_html(entries: list, selected: int) -> str:
    """Tabel catatan scan manual: satu baris per scan, terbaru dulu. Baris terpilih ditebalkan."""
    body = []
    for index, entry in enumerate(entries):
        fee_printer = _scan_log_fee_printer_names(entry)
        cells = [
            _html.escape(str(entry.get("at") or "—")),
            _html.escape(str(entry.get("timeframe") or "—")),
            _html.escape(str(entry.get("listing_rows") if entry.get("listing_rows") is not None else "—")),
            _html.escape(str(entry.get("candidates") if entry.get("candidates") is not None else "—")),
            _html.escape(", ".join(fee_printer) if fee_printer else "tidak ada"),
            _html.escape(str(entry.get("listing_errors") or 0)),
            _html.escape(_yes_no(entry.get("truncated"))),
        ]
        body.append((cells, index == selected))
    return _table_html(SCAN_LOG_HEADERS, body, SCAN_LOG_BLUE)


def _scan_log_pool_table_html(entry: dict) -> str:
    """Nilai tiap pool pada satu scan manual, dengan alasan gugur bila ada."""
    body = []
    # Satu pool per koin: yang Fee/TVL 24 jam tertinggi (permintaan user, 2026-12-31). Hanya tampilan.
    for pool in pf.best_per_token(entry.get("pools") or []):
        # Alasan 12 jam (``short_reasons``) ditampilkan bersama alasan 24 jam dan keamanan.
        reasons = [str(r) for r in [*(pool.get("reasons") or []), *(pool.get("short_reasons") or [])] if r]
        cells = [
            _html.escape(f"{pool.get('symbol') or '—'} · {pool.get('pool') or ''}"),
            _html.escape(pf.fmt_pct2(pool.get("fee_tvl"))),
            _html.escape(pf.fmt_pct2(pool.get("excess"))),
            _html.escape(pf.fmt_pct2(pool.get("short_fee_tvl"))),
            _html.escape(pf.fmt_pct2(pool.get("short_excess"))),
            _html.escape(pf.fmt_usd(pool.get("tvl"))),
            _html.escape(pf.fmt_int(pool.get("holders"))),
            _html.escape(pf.fmt_usd(pool.get("net_deposits"))),
            _html.escape(_yes_no(pool.get("passes"))),
            _html.escape(_yes_no(pool.get("rule_24h"))),
            _html.escape(_yes_no(pool.get("fee_printer"))),
            _html.escape("; ".join(reasons) if reasons else "—"),
        ]
        body.append((cells, bool(pool.get("fee_printer"))))
    return _table_html(SCAN_LOG_POOL_HEADERS, body, SCAN_LOG_BLUE)


def _render_manual_log() -> None:
    """RIWAYAT SCAN MANUAL: catatan tombol SCAN ALL (pool_flow_scan_log.jsonl). Tabel terpisah dari RINGKASAN."""
    import streamlit as st

    entries = pfl.read_scan_log(limit=50)
    st.caption("Setiap tekan SCAN ALL dicatat di pool_flow_scan_log.jsonl (50 scan terakhir, terbaru dulu). "
               "Tabel ini hanya catatan; tidak mengubah RINGKASAN dan tidak dikirim ke Telegram.")
    if not entries:
        st.info("Belum ada scan manual yang tercatat.")
        return
    document = ("<!doctype html><html><head><meta charset=\"utf-8\">"
                f"<style>{_COPY_CSS}</style></head><body>"
                f"{_scan_log_table_html(entries, selected=0)}</body></html>")
    st.iframe(document, height="content", width="stretch")
    labels = [f"{e.get('at') or '—'} · {len(_scan_log_fee_printer_names(e))} FEE PRINTER" for e in entries]
    index = st.selectbox("Pilih scan untuk melihat nilai tiap pool", range(len(entries)),
                         format_func=lambda i: labels[i], key="pool_flow_log_pick")
    chosen = entries[index]
    if not chosen.get("pools"):
        st.info("Scan ini tidak memuat pool.")
        return
    hidden = len(chosen.get("pools") or []) - len(pf.best_per_token(chosen.get("pools") or []))
    note = f" {hidden} pool disembunyikan karena koinnya sama dengan pool Fee/TVL lebih tinggi." if hidden else ""
    st.caption("Baris biru = FEE PRINTER pada scan ini. Alasan gugur memakai aturan yang berlaku saat scan dijalankan." + note)
    document = ("<!doctype html><html><head><meta charset=\"utf-8\">"
                f"<style>{_COPY_CSS}</style></head><body>"
                f"{_scan_log_pool_table_html(chosen)}</body></html>")
    st.iframe(document, height="content", width="stretch")


def render_pool_flow_page() -> None:
    import streamlit as st

    with st.container(border=True):
        st.markdown("## 🏆 Scan ALL")
        short_on = st.toggle("Filter 12 jam", value=pf.FLOW_SHORT_RULE_ENABLED, key=SHORT_TOGGLE_KEY,
                             help="Nyala: scan memakai listing 24 jam dan 12 jam, dengan syarat 12 jam. "
                                  "Mati: scan hanya listing 24 jam.")
        st.caption(_filter_caption(short_on))
        if st.button(BUTTON_LABEL, type="primary", key="pool_flow_scan",
                     use_container_width=True):
            with st.spinner("Memindai listing Meteora (24H" + (" dan 12H" if short_on else "") + ")…"):
                st.session_state[RESULT_KEY] = manual_scan(short_rule=short_on)
        result = st.session_state.get(RESULT_KEY)
        if not result:
            st.info("Belum di-scan. Tekan SCAN ALL.")
        else:
            # Setiap tabel dibungkus dropdown yang tertutup saat dimuat (permintaan user, 2026-12-31).
            _render_summary(result)  # RINGKASAN tidak dibuat dropdown (permintaan user, 2026-12-31)
            with st.expander(f"SELISIH BESAR 24H · {len(pf.best_per_token(pf.excess_rows(result)))} pool", expanded=False):
                _render_excess(result)
            with st.expander(f"LAGI TRENDING Timeframe Kecil · {len(pf.best_per_token(result.get('trending') or []))} pool",
                             expanded=False):
                _render_trending(result)
            _render_scan_result(result)
    with st.expander("RIWAYAT RINGKASAN", expanded=False):
        _render_history()
    with st.expander("RIWAYAT SCAN MANUAL", expanded=False):
        _render_manual_log()

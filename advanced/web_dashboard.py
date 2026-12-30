"""
Web Dashboard (Yerel) - Profesyonel Borsa Takip Paneli

Sade ve profesyonel gorunum:
- Takip edilen hisseler tablosu (alis tarihi, alis fiyati, guncel fiyat, degisim %)
- Guncel fiyatlar her acilista yenilenir
- Hedef bildirimleri ve kazanma orani
- Tweet/grafik bolumleri YOK - sadece takip
"""

from __future__ import annotations

import json
import threading
from datetime import datetime
from http.server import HTTPServer, BaseHTTPRequestHandler
from pathlib import Path
from typing import Any, Dict, List, Optional

import logging

import config as cfg

logger = logging.getLogger(__name__)

DASHBOARD_DIR = cfg.DATA_DIR / "dashboard"
DASHBOARD_DIR.mkdir(parents=True, exist_ok=True)


def _load_json(path: Path, default):
    """JSON dosyasi yukler."""
    if path.exists():
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            return default
    return default


def generate_dashboard_html() -> str:
    """Dashboard HTML dosyasini uretir - sade ve profesyonel."""

    # ============================================================
    # VERILERI TOPLA
    # ============================================================

    # Takip edilen hisseler (hedef_kontrol.json)
    hedef_targets = _load_json(cfg.DATA_DIR / "hedef_kontrol.json", [])

    # Hedef bildirimleri
    hedef_alerts = _load_json(cfg.DATA_DIR / "hedef_bildirimleri.json", [])
    hedef_alerts = sorted(hedef_alerts, key=lambda x: x.get("time", ""), reverse=True)[:10]

    # Kazanma orani
    kazanma_data = _load_json(cfg.DATA_DIR / "kazanma_orani.json", [])
    total = len(kazanma_data)
    checked = [r for r in kazanma_data if r.get("status") in ("GERCEKLESTI", "GERCEKLESMEDI")]
    wins = [r for r in checked if r.get("realized")]
    win_rate = (len(wins) / len(checked) * 100) if checked else 0

    # Son gerceklestirmeler
    recent_realized = sorted(
        [r for r in kazanma_data if r.get("status") in ("GERCEKLESTI", "GERCEKLESMEDI")],
        key=lambda x: x.get("checked_at", ""), reverse=True
    )[:8]

    # Kullanilan hisseler
    kullanilan_borsa = _load_json(cfg.DATA_DIR / "kullanilan_hisseler.json", {})
    kullanilan_temettu = _load_json(cfg.DATA_DIR / "kullanilan_temettu_hisseleri.json", {})

    # Istatistikler
    active_targets = [t for t in hedef_targets if t.get("status") == "BEKLIYOR"]
    hit_1pct_count = sum(1 for t in hedef_targets if t.get("hit_1pct"))
    hit_target_count = sum(1 for t in hedef_targets if t.get("hit_target"))

    # Toplam takip edilen
    total_tracked = len(hedef_targets)

    # ============================================================
    # HTML OLUSTUR
    # ============================================================

    html = f"""<!DOCTYPE html>
<html lang="tr">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Borsa Takip Paneli</title>
    <style>
        * {{ margin: 0; padding: 0; box-sizing: border-box; }}

        body {{
            font-family: 'Segoe UI', -apple-system, BlinkMacSystemFont, sans-serif;
            background: #0a0e17;
            color: #e1e5ee;
            min-height: 100vh;
            padding: 24px;
        }}

        /* ===== BASLIK ===== */
        .header {{
            display: flex;
            justify-content: space-between;
            align-items: center;
            margin-bottom: 24px;
            padding-bottom: 16px;
            border-bottom: 1px solid #1e2a3a;
        }}
        .header-left h1 {{
            font-size: 22px;
            font-weight: 600;
            color: #f0f4f8;
            letter-spacing: -0.3px;
        }}
        .header-left p {{
            font-size: 13px;
            color: #5a6a7a;
            margin-top: 4px;
        }}
        .header-right {{
            display: flex;
            gap: 10px;
            align-items: center;
        }}
        .live-dot {{
            width: 8px;
            height: 8px;
            background: #00e676;
            border-radius: 50%;
            display: inline-block;
            margin-right: 6px;
            animation: pulse 2s infinite;
        }}
        @keyframes pulse {{
            0%, 100% {{ opacity: 1; }}
            50% {{ opacity: 0.4; }}
        }}
        .btn {{
            background: #1a2535;
            color: #8899aa;
            border: 1px solid #2a3a4a;
            padding: 8px 16px;
            border-radius: 6px;
            cursor: pointer;
            font-size: 13px;
            transition: all 0.2s;
        }}
        .btn:hover {{ background: #243447; color: #c0ccd8; border-color: #3a4a5a; }}

        /* ===== ISTATISTIK KARTLARI ===== */
        .stats-row {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(160px, 1fr));
            gap: 12px;
            margin-bottom: 24px;
        }}
        .stat {{
            background: #111827;
            border: 1px solid #1e2a3a;
            border-radius: 10px;
            padding: 16px 18px;
        }}
        .stat-label {{
            font-size: 11px;
            text-transform: uppercase;
            letter-spacing: 0.8px;
            color: #5a6a7a;
            margin-bottom: 6px;
        }}
        .stat-value {{
            font-size: 26px;
            font-weight: 700;
            color: #f0f4f8;
            font-variant-numeric: tabular-nums;
        }}
        .stat-value.green {{ color: #00e676; }}
        .stat-value.red {{ color: #ff5252; }}
        .stat-value.amber {{ color: #ffab00; }}
        .stat-sub {{
            font-size: 11px;
            color: #4a5a6a;
            margin-top: 4px;
        }}

        /* ===== TABLO ===== */
        .table-section {{
            background: #111827;
            border: 1px solid #1e2a3a;
            border-radius: 12px;
            overflow: hidden;
            margin-bottom: 24px;
        }}
        .table-header {{
            display: flex;
            justify-content: space-between;
            align-items: center;
            padding: 16px 20px;
            border-bottom: 1px solid #1e2a3a;
        }}
        .table-header h2 {{
            font-size: 15px;
            font-weight: 600;
            color: #c0ccd8;
        }}
        .table-header .badge {{
            background: #1a2535;
            color: #5a8aff;
            padding: 4px 10px;
            border-radius: 12px;
            font-size: 12px;
            font-weight: 500;
        }}

        table {{
            width: 100%;
            border-collapse: collapse;
        }}
        thead th {{
            background: #0d1420;
            padding: 10px 16px;
            text-align: left;
            font-size: 11px;
            text-transform: uppercase;
            letter-spacing: 0.6px;
            color: #5a6a7a;
            font-weight: 600;
            border-bottom: 1px solid #1e2a3a;
        }}
        tbody td {{
            padding: 12px 16px;
            font-size: 14px;
            border-bottom: 1px solid #151d2a;
            font-variant-numeric: tabular-nums;
        }}
        tbody tr {{
            transition: background 0.15s;
        }}
        tbody tr:hover {{
            background: #151d2a;
        }}
        tbody tr:last-child td {{
            border-bottom: none;
        }}

        .ticker-cell {{
            display: flex;
            align-items: center;
            gap: 10px;
        }}
        .ticker-icon {{
            width: 32px;
            height: 32px;
            background: #1a2535;
            border-radius: 8px;
            display: flex;
            align-items: center;
            justify-content: center;
            font-size: 12px;
            font-weight: 700;
            color: #5a8aff;
        }}
        .ticker-name {{
            font-weight: 600;
            color: #f0f4f8;
        }}
        .ticker-type {{
            font-size: 11px;
            color: #5a6a7a;
        }}

        .price-cell {{
            color: #c0ccd8;
            font-weight: 500;
        }}
        .current-price {{
            font-weight: 600;
            color: #f0f4f8;
        }}

        .change-positive {{
            color: #00e676;
            font-weight: 600;
        }}
        .change-negative {{
            color: #ff5252;
            font-weight: 600;
        }}
        .change-neutral {{
            color: #5a6a7a;
        }}

        .status-badge {{
            display: inline-block;
            padding: 3px 10px;
            border-radius: 12px;
            font-size: 11px;
            font-weight: 600;
            text-transform: uppercase;
            letter-spacing: 0.3px;
        }}
        .status-active {{
            background: rgba(90, 138, 255, 0.15);
            color: #5a8aff;
        }}
        .status-hit1 {{
            background: rgba(0, 230, 118, 0.15);
            color: #00e676;
        }}
        .status-hit-target {{
            background: rgba(255, 171, 0, 0.15);
            color: #ffab00;
        }}
        .status-expired {{
            background: rgba(90, 106, 122, 0.15);
            color: #5a6a7a;
        }}

        /* ===== BILDIRIMLER ===== */
        .alerts-section {{
            background: #111827;
            border: 1px solid #1e2a3a;
            border-radius: 12px;
            overflow: hidden;
            margin-bottom: 24px;
        }}
        .alert-item {{
            display: flex;
            justify-content: space-between;
            align-items: center;
            padding: 12px 20px;
            border-bottom: 1px solid #151d2a;
        }}
        .alert-item:last-child {{ border-bottom: none; }}
        .alert-left {{
            display: flex;
            align-items: center;
            gap: 12px;
        }}
        .alert-icon {{
            width: 28px;
            height: 28px;
            border-radius: 6px;
            display: flex;
            align-items: center;
            justify-content: center;
            font-size: 14px;
        }}
        .alert-icon.win {{ background: rgba(0, 230, 118, 0.15); }}
        .alert-icon.info {{ background: rgba(90, 138, 255, 0.15); }}
        .alert-text {{
            font-size: 13px;
            color: #8899aa;
        }}
        .alert-text strong {{
            color: #c0ccd8;
            font-weight: 600;
        }}
        .alert-pct {{
            font-size: 14px;
            font-weight: 700;
        }}

        /* ===== GECMIS ===== */
        .history-grid {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(300px, 1fr));
            gap: 16px;
        }}
        .history-card {{
            background: #111827;
            border: 1px solid #1e2a3a;
            border-radius: 10px;
            padding: 16px;
        }}
        .history-card h3 {{
            font-size: 13px;
            color: #5a6a7a;
            margin-bottom: 12px;
            text-transform: uppercase;
            letter-spacing: 0.5px;
        }}
        .history-item {{
            display: flex;
            justify-content: space-between;
            align-items: center;
            padding: 8px 0;
            border-bottom: 1px solid #151d2a;
            font-size: 13px;
        }}
        .history-item:last-child {{ border-bottom: none; }}

        /* ===== BOS DURUM ===== */
        .empty-state {{
            text-align: center;
            padding: 40px 20px;
            color: #4a5a6a;
        }}
        .empty-state .icon {{
            font-size: 40px;
            margin-bottom: 12px;
        }}
        .empty-state p {{
            font-size: 14px;
            margin-bottom: 6px;
        }}
        .empty-state .sub {{
            font-size: 12px;
            color: #3a4a5a;
        }}

        /* ===== FOOTER ===== */
        .footer {{
            text-align: center;
            padding: 20px;
            color: #3a4a5a;
            font-size: 12px;
        }}

        /* ===== KULLANILAN HISSLER ===== */
        .used-stocks {{
            display: flex;
            flex-wrap: wrap;
            gap: 6px;
            padding: 12px 20px;
        }}
        .used-tag {{
            background: #1a2535;
            color: #5a6a7a;
            padding: 3px 10px;
            border-radius: 4px;
            font-size: 12px;
            font-weight: 500;
        }}
        .used-tag.borsa {{ border-left: 2px solid #5a8aff; }}
        .used-tag.temettu {{ border-left: 2px solid #00e676; }}

        /* ===== PASTA GRAFIK ===== */
        .pie-wrap {{
            display: flex;
            align-items: center;
            gap: 32px;
            padding: 24px 20px;
            border-bottom: 1px solid #1e2a3a;
            flex-wrap: wrap;
        }}
        .pie-chart {{
            position: relative;
            width: 160px;
            height: 160px;
            flex-shrink: 0;
        }}
        .pie-chart svg {{
            transform: rotate(0deg);
        }}
        .pie-center {{
            position: absolute;
            top: 50%; left: 50%;
            transform: translate(-50%, -50%);
            text-align: center;
            pointer-events: none;
        }}
        .pie-center-num {{
            font-size: 26px;
            font-weight: 700;
            color: #f0f4f8;
            line-height: 1;
        }}
        .pie-center-lbl {{
            font-size: 10px;
            color: #5a6a7a;
            text-transform: uppercase;
            letter-spacing: 1px;
            margin-top: 2px;
        }}
        .pie-legend {{
            display: flex;
            flex-direction: column;
            gap: 10px;
            min-width: 240px;
        }}
        .pie-legend-item {{
            display: flex;
            align-items: center;
            gap: 10px;
            font-size: 13px;
        }}
        .pie-dot {{
            width: 12px;
            height: 12px;
            border-radius: 3px;
            flex-shrink: 0;
        }}
        .pie-label {{
            color: #8899aa;
            flex: 1;
        }}
        .pie-val {{
            color: #f0f4f8;
            font-weight: 600;
            font-variant-numeric: tabular-nums;
        }}
    </style>
</head>
<body>

    <!-- BASLIK -->
    <div class="header">
        <div class="header-left">
            <h1>Borsa Takip Paneli</h1>
            <p><span class="live-dot"></span>Son güncelleme: {datetime.now().strftime("%d.%m.%Y %H:%M")}</p>
        </div>
        <div class="header-right">
            <button class="btn" onclick="location.reload()">🔄 Yenile</button>
        </div>
    </div>

    <!-- ISTATISTIKLER -->
    <div class="stats-row">
        <div class="stat">
            <div class="stat-label">Toplam Takip</div>
            <div class="stat-value">{total_tracked}</div>
            <div class="stat-sub">hisse izleniyor</div>
        </div>
        <div class="stat">
            <div class="stat-label">Aktif</div>
            <div class="stat-value">{len(active_targets)}</div>
            <div class="stat-sub">bekleyen tahmin</div>
        </div>
        <div class="stat">
            <div class="stat-label">%1 Yakalanan</div>
            <div class="stat-value green">{hit_1pct_count}</div>
            <div class="stat-sub">erken hedef</div>
        </div>
        <div class="stat">
            <div class="stat-label">Ana Hedef</div>
            <div class="stat-value amber">{hit_target_count}</div>
            <div class="stat-sub">tam hedef</div>
        </div>
        <div class="stat">
            <div class="stat-label">Kazanma Oranı</div>
            <div class="stat-value {'green' if win_rate >= 50 else 'red' if checked else ''}">%{win_rate:.0f}</div>
            <div class="stat-sub">{len(wins)}/{len(checked)} tutan</div>
        </div>
    </div>
"""

    # ============================================================
    # TAKIP EDILEN HISSLER TABLOSU
    # ============================================================
    html += """
    <div class="table-section">
        <div class="table-header">
            <h2>📈 Takip Edilen Hisseler</h2>
            <span class="badge">Canlı Fiyatlar</span>
        </div>
"""

    if hedef_targets:
        html += """
        <table>
            <thead>
                <tr>
                    <th>Hisse</th>
                    <th>Alım Tarihi</th>
                    <th>Alış Fiyatı</th>
                    <th>Güncel Fiyat</th>
                    <th>Değişim</th>
                    <th>Hedef</th>
                    <th>Durum</th>
                </tr>
            </thead>
            <tbody>
"""

        # Tarihe gore ters sirala (en yeniler ustte)
        sorted_targets = sorted(
            hedef_targets,
            key=lambda x: x.get("registered_at", ""),
            reverse=True
        )

        for t in sorted_targets:
            ticker = t.get("ticker", "?")
            entry_price = t.get("entry_price", 0)
            target_price = t.get("target_price", 0)
            target_pct = t.get("target_pct", 3.0)
            entry_date = t.get("entry_date", "-")
            last_price = t.get("last_price", entry_price)
            last_return = t.get("last_return_pct", 0)
            status = t.get("status", "BEKLIYOR")
            tweet_type = t.get("tweet_type", "borsa")
            hit_1pct = t.get("hit_1pct", False)
            hit_target = t.get("hit_target", False)
            checked_at = t.get("checked_at", "")

            # Degisim renkleri
            if last_return > 0.01:
                change_class = "change-positive"
                change_arrow = "▲"
            elif last_return < -0.01:
                change_class = "change-negative"
                change_arrow = "▼"
            else:
                change_class = "change-neutral"
                change_arrow = "—"

            # Durum rozeti
            if hit_target:
                status_class = "status-hit-target"
                status_text = "HEDEF"
            elif hit_1pct:
                status_class = "status-hit1"
                status_text = "%1+"
            elif status == "SURE_DOLDU":
                status_class = "status-expired"
                status_text = "BİTTİ"
            elif status == "HEDEF_YAKALANDI":
                status_class = "status-hit-target"
                status_text = "HEDEF"
            else:
                status_class = "status-active"
                status_text = "AKTİF"

            # Hisse tipi
            type_label = "Temettü" if tweet_type == "temettu" else "Borsa"
            type_class = "temettu" if tweet_type == "temettu" else "borsa"

            # Son kontrol zamani
            if checked_at:
                try:
                    dt = datetime.fromisoformat(checked_at)
                    last_check = dt.strftime("%d.%m %H:%M")
                except Exception:
                    last_check = "-"
            else:
                last_check = "-"

            html += f"""                <tr>
                    <td>
                        <div class="ticker-cell">
                            <div class="ticker-icon">{ticker[:2]}</div>
                            <div>
                                <div class="ticker-name">${ticker}</div>
                                <div class="ticker-type">{type_label}</div>
                            </div>
                        </div>
                    </td>
                    <td class="price-cell">{entry_date}</td>
                    <td class="price-cell">${entry_price:,.2f}</td>
                    <td class="current-price">${last_price:,.2f}</td>
                    <td class="{change_class}">
                        {change_arrow} %{abs(last_return):.2f}
                    </td>
                    <td class="price-cell">
                        ${target_price:,.2f}
                        <span style="color:#5a6a7a; font-size:11px;">(%{target_pct})</span>
                    </td>
                    <td>
                        <span class="status-badge {status_class}">{status_text}</span>
                        <div style="font-size:10px; color:#4a5a6a; margin-top:2px;">{last_check}</div>
                    </td>
                </tr>
"""

        html += """
            </tbody>
        </table>
"""
    else:
        html += """
        <div class="empty-state">
            <div class="icon">📊</div>
            <p>Henüz hisse takibi başlamadı.</p>
            <p class="sub">İlk tweet üretildiğinde otomatik olarak burada görünecek.</p>
        </div>
"""

    html += """
    </div>
"""

    # ============================================================
    # HEDEF TUTANLAR - PASTA GRAFIK + TABLO
    # ============================================================
    hit_targets = [
        t for t in hedef_targets
        if t.get("hit_target") or t.get("status") == "HEDEF_YAKALANDI"
        or t.get("hit_1pct")
    ]
    # Ayni zamanda gerceklesen kayitlar
    realized_wins = [r for r in kazanma_data if r.get("realized")]

    # Pasta grafik verisi: tur bazli (Borsa / Temettu) tutan sayisi
    pie_borsa_hit = sum(
        1 for t in hedef_targets
        if (t.get("hit_target") or t.get("hit_1pct"))
        and t.get("tweet_type", "borsa") == "borsa"
    )
    pie_temettu_hit = sum(
        1 for t in hedef_targets
        if (t.get("hit_target") or t.get("hit_1pct"))
        and t.get("tweet_type") == "temettu"
    )
    pie_borsa_miss = sum(
        1 for t in hedef_targets
        if not (t.get("hit_target") or t.get("hit_1pct"))
        and t.get("tweet_type", "borsa") == "borsa"
    )
    pie_temettu_miss = sum(
        1 for t in hedef_targets
        if not (t.get("hit_target") or t.get("hit_1pct"))
        and t.get("tweet_type") == "temettu"
    )

    html += """
    <div class="table-section" id="tutanlar">
        <div class="table-header">
            <h2>🏆 Hedef Tutanlar</h2>
            <span class="badge">{hit_count} tutan</span>
        </div>
""".replace("{hit_count}", str(len(hit_targets)))

    # --- PASTA GRAFIK (inline SVG - harici bagimlilik yok) ---
    pie_total = pie_borsa_hit + pie_temettu_hit + pie_borsa_miss + pie_temettu_miss
    if pie_total > 0:
        def _pct(n):
            return (n / pie_total) * 100 if pie_total else 0

        # SVG doner dilimler
        import math as _m

        def _slice(start_pct, end_pct, color):
            if end_pct - start_pct >= 99.99:
                # Tam daire
                return (f'<circle cx="70" cy="70" r="60" fill="{color}" '
                        f'stroke="#0a0e17" stroke-width="2"/>')
            a0 = _m.radians(start_pct * 3.6 - 90)
            a1 = _m.radians(end_pct * 3.6 - 90)
            x0 = 70 + 60 * _m.cos(a0)
            y0 = 70 + 60 * _m.sin(a0)
            x1 = 70 + 60 * _m.cos(a1)
            y1 = 70 + 60 * _m.sin(a1)
            large = 1 if (end_pct - start_pct) > 50 else 0
            return (f'<path d="M70,70 L{x0:.2f},{y0:.2f} '
                    f'A60,60 0 {large} 1 {x1:.2f},{y1:.2f} Z" '
                    f'fill="{color}" stroke="#0a0e17" stroke-width="2"/>')

        slices = []
        legend_items = []
        cursor = 0.0
        pie_data = [
            ("Borsa - Tutan", pie_borsa_hit, "#00e676"),
            ("Temettü - Tutan", pie_temettu_hit, "#5a8aff"),
            ("Borsa - Tutmayan", pie_borsa_miss, "#ff5252"),
            ("Temettü - Tutmayan", pie_temettu_miss, "#ffab00"),
        ]
        for label, val, color in pie_data:
            if val <= 0:
                continue
            share = _pct(val)
            slices.append(_slice(cursor, cursor + share, color))
            legend_items.append(
                f'<div class="pie-legend-item">'
                f'<span class="pie-dot" style="background:{color}"></span>'
                f'<span class="pie-label">{label}</span>'
                f'<span class="pie-val">{val} (%{share:.0f})</span></div>'
            )
            cursor += share

        html += """
        <div class="pie-wrap">
            <div class="pie-chart">
                <svg viewBox="0 0 140 140" width="160" height="160">
""" + "\n".join(f"                    {s}" for s in slices) + """
                </svg>
                <div class="pie-center">
                    <div class="pie-center-num">{total}</div>
                    <div class="pie-center-lbl">toplam</div>
                </div>
            </div>
            <div class="pie-legend">
""" + "\n".join(f"                {li}" for li in legend_items) + """
            </div>
        </div>
""".replace("{total}", str(pie_total))

    # --- TUTANLAR TABLOSU ---
    if hit_targets:
        html += """
        <table>
            <thead>
                <tr>
                    <th>Hisse</th>
                    <th>Paylaşım Tarihi</th>
                    <th>Görevi</th>
                    <th>Giriş</th>
                    <th>Hedef</th>
                    <th>Gerçekleşen</th>
                    <th>Sonuç</th>
                </tr>
            </thead>
            <tbody>
"""
        for t in sorted(hit_targets, key=lambda x: x.get("registered_at", ""),
                        reverse=True):
            ticker = t.get("ticker", "?")
            tweet_type = t.get("tweet_type", "borsa")
            entry_date = t.get("entry_date", "-")
            registered_at = t.get("registered_at", "")
            entry_price = t.get("entry_price", 0)
            target_price = t.get("target_price", 0)
            last_price = t.get("last_price", entry_price)
            hit_target = t.get("hit_target", False)
            hit_1pct = t.get("hit_1pct", False)

            # Paylasim tarihi (kayit zamani)
            if registered_at:
                try:
                    share_date = datetime.fromisoformat(
                        registered_at.replace("Z", "")
                    ).strftime("%d.%m.%Y")
                except Exception:
                    share_date = entry_date
            else:
                share_date = entry_date

            type_label = "Temettü" if tweet_type == "temettu" else "Borsa"
            type_class = "temettu" if tweet_type == "temettu" else "borsa"

            if hit_target:
                mission = "%3 Ana Hedef"
                result_badge = '<span class="status-badge status-hit-target">TUTTU</span>'
                result_class = "change-positive"
            else:
                mission = "%1 Erken Hedef"
                result_badge = '<span class="status-badge status-hit1">TUTTU</span>'
                result_class = "change-positive"

            ret_pct = ((last_price - entry_price) / entry_price * 100
                       if entry_price else 0)

            html += f"""                <tr>
                    <td>
                        <div class="ticker-cell">
                            <div class="ticker-icon">{ticker[:2]}</div>
                            <div>
                                <div class="ticker-name">${ticker}</div>
                                <div class="ticker-type">{type_label}</div>
                            </div>
                        </div>
                    </td>
                    <td class="price-cell">{share_date}</td>
                    <td class="price-cell">{mission}</td>
                    <td class="price-cell">${entry_price:,.2f}</td>
                    <td class="price-cell">${target_price:,.2f}</td>
                    <td class="current-price">${last_price:,.2f}</td>
                    <td>
                        {result_badge}
                        <div class="{result_class}" style="font-size:11px; margin-top:2px;">
                            ▲ %{ret_pct:.2f}
                        </div>
                    </td>
                </tr>
"""
        html += """
            </tbody>
        </table>
"""
    else:
        html += """
        <div class="empty-state">
            <div class="icon">🎯</div>
            <p>Henüz hedef tutan tahmin yok.</p>
            <p class="sub">Hedefe ulaşan tahminler burada listelenecek.</p>
        </div>
"""

    html += """
    </div>
"""

    # ============================================================
    # HEDEF BILDIRIMLERI
    # ============================================================
    if hedef_alerts:
        html += """
    <div class="alerts-section">
        <div class="table-header">
            <h2>🎯 Hedef Bildirimleri</h2>
            <span class="badge">{len(hedef_alerts)} bildirim</span>
        </div>
"""
        for a in hedef_alerts:
            alert_type = a.get("type", "")
            ticker = a.get("ticker", "?")
            ret_pct = a.get("return_pct", 0)
            msg = a.get("message", "")
            time_str = a.get("time", "")

            if alert_type in ("HEDEF_YAKALANDI", "HEDEF_1_YUZDE"):
                icon = "🎯"
                icon_class = "win"
                pct_class = "change-positive"
            else:
                icon = "📈"
                icon_class = "info"
                pct_class = "change-positive"

            # Zaman kisalt
            if time_str:
                try:
                    dt = datetime.fromisoformat(time_str)
                    time_short = dt.strftime("%d.%m %H:%M")
                except Exception:
                    time_short = ""
            else:
                time_short = ""

            html += f"""        <div class="alert-item">
            <div class="alert-left">
                <div class="alert-icon {icon_class}">{icon}</div>
                <div class="alert-text">
                    <strong>${ticker}</strong> — {msg}
                    <div style="font-size:11px; color:#4a5a6a;">{time_short}</div>
                </div>
            </div>
            <div class="alert-pct {pct_class}">%{ret_pct:.2f}</div>
        </div>
"""
        html += """
    </div>
"""

    # ============================================================
    # SON GERCEKLESMELER + ISTATISTIKLER
    # ============================================================
    html += """
    <div class="history-grid">
"""

    # Son gerceklestirmeler
    html += """
        <div class="history-card">
            <h3>Son Gerçekleşen Tahminler</h3>
"""
    if recent_realized:
        for r in recent_realized[:6]:
            ticker = r.get("ticker", "?")
            status = r.get("status", "")
            entry = r.get("entry_price", 0)
            target = r.get("target_price", 0)
            actual = r.get("actual_price", 0)

            if status == "GERCEKLESTI":
                icon = "✅"
                result_class = "change-positive"
                result_text = "TUTTU"
            else:
                icon = "❌"
                result_class = "change-negative"
                result_text = "TUTMADI"

            html += f"""            <div class="history-item">
                <span style="color:#c0ccd8;">{icon} <strong>${ticker}</strong></span>
                <span class="{result_class}" style="font-size:12px;">{result_text}</span>
            </div>
"""
    else:
        html += """            <div class="empty-state" style="padding:20px;">
                <p style="font-size:13px;">Henüz gerçekleşen tahmin yok.</p>
            </div>
"""
    html += """
        </div>
"""

    # Kullanilan hisseler (bugun)
    today_str = datetime.now().strftime("%Y-%m-%d")
    bugun_borsa = kullanilan_borsa.get(today_str, [])
    bugun_temettu = kullanilan_temettu.get(today_str, [])

    html += """
        <div class="history-card">
            <h3>Bugün Kullanılan Hisseler</h3>
"""
    if bugun_borsa or bugun_temettu:
        html += '            <div class="used-stocks" style="padding:0;">\n'
        for t in bugun_borsa:
            html += f'                <span class="used-tag borsa">{t}</span>\n'
        for t in bugun_temettu:
            html += f'                <span class="used-tag temettu">{t}</span>\n'
        html += "            </div>\n"
    else:
        html += """            <div class="empty-state" style="padding:20px;">
                <p style="font-size:13px;">Bugün henüz hisse seçilmedi.</p>
            </div>
"""
    html += """
        </div>
"""

    html += """
    </div>
"""

    # ============================================================
    # GUNLUK OZETLER (sadece dosya linkleri)
    # ============================================================
    x_paylasim = cfg.BASE_DIR / "x_paylasim"
    ozet_files = []
    if x_paylasim.exists():
        for f in sorted(x_paylasim.glob("OZET_*.txt"), reverse=True)[:7]:
            stat = f.stat()
            ozet_files.append({
                "name": f.name,
                "path": str(f),
                "modified": datetime.fromtimestamp(stat.st_mtime).strftime("%d.%m.%Y %H:%M"),
            })

    if ozet_files:
        html += """
    <div class="table-section">
        <div class="table-header">
            <h2>📋 Günlük Özetler</h2>
        </div>
        <div class="used-stocks">
"""
        for f in ozet_files:
            html += f"""            <a href="file:///{f['path']}" target="_blank"
               style="background:#1a2535; color:#5a8aff; padding:6px 14px;
               border-radius:6px; text-decoration:none; font-size:13px;
               border-left:2px solid #5a8aff;">
               📄 {f['name']} <span style="color:#4a5a6a; font-size:11px;">{f['modified']}</span>
            </a>
"""
        html += """
        </div>
    </div>
"""

    # ============================================================
    # FOOTER
    # ============================================================
    html += f"""
    <div class="footer">
        Borsa Ajan Sistemi — Otomatik oluşturulmuştur. Yatırım tavsiyesi değildir.<br>
        Veri kaynağı: Yahoo Finance (API anahtarı gerektirmez)
    </div>

</body>
</html>"""

    # HTML dosyasini kaydet
    dashboard_path = DASHBOARD_DIR / "dashboard.html"
    dashboard_path.write_text(html, encoding="utf-8")

    logger.info("Dashboard uretildi: %s", dashboard_path)
    return str(dashboard_path)


def start_dashboard(port: int = 8888) -> str:
    """Dashboard'u baslatir ve URL dondurur."""
    html_path = generate_dashboard_html()

    class DashboardHandler(BaseHTTPRequestHandler):
        def do_GET(self):  # noqa: N802
            if self.path == "/" or self.path == "/index.html":
                content = Path(html_path).read_bytes()
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.end_headers()
                self.wfile.write(content)
            else:
                self.send_response(404)
                self.end_headers()

        def log_message(self, format, *args):  # noqa: A002
            pass

    try:
        server = HTTPServer(("127.0.0.1", port), DashboardHandler)
        url = f"http://127.0.0.1:{port}"
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        logger.info("Dashboard baslatildi: %s", url)
        return url
    except Exception as exc:  # noqa: BLE001
        logger.error("Dashboard baslatilamadi: %s", exc)
        return ""

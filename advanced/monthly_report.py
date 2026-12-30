"""
Aylik Performans Raporu (Monthly Performance Report)

Ay sonunda tum tahminlerin ozetini, kazanma oranini, portfoy durumunu
ve sektor analizini tek bir raporda toplar.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List

import logging

import config as cfg

logger = logging.getLogger(__name__)

REPORT_DIR = cfg.DATA_DIR / "aylik_raporlar"


class MonthlyReporter:
    """Aylik performans raporu ureticisi."""

    def __init__(self):
        REPORT_DIR.mkdir(parents=True, exist_ok=True)

    def generate(
        self,
        win_rate_stats: Dict[str, Any],
        portfolio_value: Dict[str, Any],
        sectors: List[Dict[str, Any]],
        currency_impact: Dict[str, Any],
    ) -> str:
        """Aylik raporu uretir ve dosyaya kaydeder. Rapor yonunu dondurur."""
        now = datetime.now()
        month_str = now.strftime("%Y-%m")
        today_str = now.strftime("%d.%m.%Y %H:%M")

        lines: List[str] = []
        lines.append("=" * 60)
        lines.append(f"AYLIK PERFORMANS RAPORU - {month_str}")
        lines.append(f"Olusturma: {today_str}")
        lines.append("=" * 60)
        lines.append("")

        # 1. Kazanma Orani
        lines.append("-" * 60)
        lines.append("1. KAZANMA ORANI")
        lines.append("-" * 60)
        lines.append(f"Toplam Tahmin:    {win_rate_stats.get('total_predictions', 0)}")
        lines.append(f"Kontrol Edilen:   {win_rate_stats.get('checked', 0)}")
        lines.append(f"Kazanan:          {win_rate_stats.get('wins', 0)}")
        lines.append(f"Kaybeden:         {win_rate_stats.get('losses', 0)}")
        lines.append(f"KAZANMA ORANI:    %{win_rate_stats.get('win_rate_percent', 0)}")
        lines.append(f"Bekleyen:         {win_rate_stats.get('pending', 0)}")
        lines.append("")

        # Kavram bazli
        by_concept = win_rate_stats.get("by_concept", {})
        if by_concept:
            lines.append("Kavram Bazli:")
            for concept, data in by_concept.items():
                total = data.get("total", 0)
                wins = data.get("wins", 0)
                rate = (wins / total * 100) if total > 0 else 0
                lines.append(f"  {concept}: {wins}/{total} (%{rate:.1f})")
            lines.append("")

        # 2. Portfoy Durumu
        lines.append("-" * 60)
        lines.append("2. PORTFOY DURUMU")
        lines.append("-" * 60)
        lines.append(f"Baslangic Sermayesi:  ${portfolio_value.get('initial_capital', 0):,.0f}")
        lines.append(f"Guncel Deger:         ${portfolio_value.get('total_value', 0):,.2f}")
        lines.append(f"Nakit:                ${portfolio_value.get('cash', 0):,.2f}")
        lines.append(f"K/Z:                  ${portfolio_value.get('total_pnl', 0):,.2f} "
                     f"(%{portfolio_value.get('total_pnl_percent', 0)})")
        lines.append("")

        holdings = portfolio_value.get("holdings", [])
        if holdings:
            lines.append("Pozisyonlar:")
            for h in holdings:
                yon = "+" if h.get("pnl", 0) >= 0 else ""
                lines.append(
                    f"  {h.get('ticker', '-')}: {h.get('shares', 0)} hisse | "
                    f"${h.get('current_price', 0):,.2f} | "
                    f"K/Z: {yon}{h.get('pnl', 0):.2f} ({yon}{h.get('pnl_percent', 0):.1f}%)"
                )
            lines.append("")

        # 3. Sektor Analizi
        lines.append("-" * 60)
        lines.append("3. SEKTOR ANALIZI (En Guclu 5)")
        lines.append("-" * 60)
        for s in sectors[:5]:
            yon = "+" if s.get("period_return_percent", 0) >= 0 else ""
            lines.append(
                f"  {s.get('rank', '-')}. {s.get('sector', '-')} "
                f"({s.get('etf', '-')}): "
                f"{yon}{s.get('period_return_percent', 0)}% | "
                f"Momentum: {yon}{s.get('momentum_5d_percent', 0)}%"
            )
        if sectors:
            best = sectors[0]
            lines.append(f"\n  En Guclu Sektor: {best.get('sector', '-')} "
                         f"({best.get('etf', '-')})")
        lines.append("")

        # 4. Kur Etkisi
        lines.append("-" * 60)
        lines.append("4. USD/TRY KUR ETKISI")
        lines.append("-" * 60)
        lines.append(f"Guncel Kur:           {currency_impact.get('current_rate', 0):.4f}")
        lines.append(f"Kur Degisimi:         %{currency_impact.get('rate_change_percent', 0)}")
        lines.append(f"Yatirim (USD):        ${currency_impact.get('investment_usd', 0):,.0f}")
        lines.append(f"Yatirim (TL):         {currency_impact.get('investment_try', 0):,.0f} TL")
        lines.append(f"USD Getirisi:         ${currency_impact.get('usd_return', 0):,.2f} "
                     f"(%{currency_impact.get('usd_return_percent', 0)})")
        lines.append(f"TL Getirisi:          {currency_impact.get('try_return', 0):,.2f} TL")
        lines.append(f"Toplam (yaklasik):    %{currency_impact.get('approx_total_return_percent', 0)}")
        lines.append("")

        # Ozet
        lines.append("=" * 60)
        lines.append("OZET")
        lines.append("=" * 60)
        win_rate = win_rate_stats.get("win_rate_percent", 0)
        pnl_pct = portfolio_value.get("total_pnl_percent", 0)
        lines.append(f"Kazanma Orani: %{win_rate}")
        lines.append(f"Portfoy Getirisi: %{pnl_pct}")
        lines.append(f"Kur Etkisi: %{currency_impact.get('rate_change_percent', 0)}")
        lines.append("")
        lines.append("Bu rapor otomatik olusturulmustur.")
        lines.append("Yatirim tavsiyesi degildir.")
        lines.append("=" * 60)

        # Kaydet
        report_text = "\n".join(lines)
        report_path = REPORT_DIR / f"aylik_rapor_{month_str}.txt"
        report_path.write_text(report_text, encoding="utf-8")

        logger.info("Aylik rapor kaydedildi: %s", report_path)
        return str(report_path)

    def format_for_tweet(self, report_path: str) -> str:
        """Raporu tweet metnine cevirir (ozet kismi)."""
        try:
            content = Path(report_path).read_text(encoding="utf-8")
        except Exception:  # noqa: BLE001
            return "Aylik rapor okunamadi."

        # Ozet kismini cek
        lines = content.splitlines()
        ozet_start = None
        for i, line in enumerate(lines):
            if line.strip() == "OZET":
                ozet_start = i
                break

        if ozet_start is None:
            return content[:500]

        ozet_lines = lines[ozet_start:]
        tweet = "\n".join(ozet_lines[:15])
        return tweet

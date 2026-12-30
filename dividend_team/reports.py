"""
Temettu Takimi - Gunluk Text Rapor Uretici

Kullanicidan gunluk olarak istenen text raporlarini hazirlar.
Bu raporlari kullanicilara hatirlatma olarak paylasilabilir.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional

import logging

from .agents.verification_agent import VerificationAgent
from .agents.leader_agent import DividendTeamLeader

logger = logging.getLogger(__name__)


class DividendDailyReport:
    """Gunluk text raporu uretir."""

    def __init__(self, verification: VerificationAgent, leader: DividendTeamLeader):
        self.verification = verification
        self.leader = leader
        self._x_template_agent: Optional[Any] = None
        self._realization_agent: Optional[Any] = None
        self._weekly_agent: Optional[Any] = None

    def generate_full_daily_text(self) -> str:
        """Kullanicidan istedigi gunluk tum text raporu."""
        lines: List[str] = []
        now = datetime.now()
        today_str = now.strftime("%d.%m.%Y %H:%M")

        lines.append("=" * 60)
        lines.append("TEMETTU GETIRISI AJAN TAKIMI - GUNLUK RAPOR")
        lines.append(f"Tarih: {today_str}")
        lines.append("=" * 60)
        lines.append("")

        # 1. Dogrulama raporu
        v_text = self.verification.get_daily_verification_text()
        lines.append(v_text)
        lines.append("")

        # 2. Baskani onay durumu
        leader_res = self.leader.last_result
        if leader_res:
            data = leader_res.data
            lines.append("-" * 60)
            lines.append("TEMETTU GRUBU BASKANI ONAYI")
            lines.append("-" * 60)
            lines.append(f"Durum: {'ONAYLANDI' if data.get('approved') else 'ONAYLANMADI'}")
            lines.append(f"Secilen Hisse: {data.get('top_pick', {}).get('ticker', '-')}")
            lines.append(f"Tahmin Basarisi: %{data.get('hit_rate_percent', 0):.1f}")
            lines.append(f"X Sablon Sayisi: {len(data.get('x_templates', []))}")
            lines.append("")

        # 3. Gerceklesme bildirimi (BU TARIHTE BU GERCEKLESTI)
        if self._realization_agent:
            real_text = self._realization_agent.get_realization_text()
            lines.append(real_text)
            lines.append("")

        # 4. Haftalik getiri analizi (1 HAFTALIK GETIRI)
        if self._weekly_agent:
            weekly_text = self._weekly_agent.get_weekly_text()
            lines.append(weekly_text)
            lines.append("")

        # 5. Simulasyon ozeti
        sim_res = self.leader.team[4].last_result if len(self.leader.team) > 4 else None
        if sim_res:
            sdata = sim_res.data
            lines.append("-" * 60)
            lines.append("YATIRIM SIMULASYON OZETI ($1000 Bazli)")
            lines.append("-" * 60)
            for s in sdata.get("scenarios", []):
                lines.append(
                    f"  {s.get('years_back', 0)}Y once: ${s.get('investment_usd', 0):,.0f} -> "
                    f"{s.get('shares_bought', 0)} hisse -> ${s.get('total_return_usd', 0):,.2f} getiri | "
                    f"Cekilirse: ${s.get('cash_if_withdrawn_usd', 0):,.2f}"
                )
            lines.append("")

        # 6. Vergi hesabi
        tax_res = self.leader.team[3].last_result if len(self.leader.team) > 3 else None
        if tax_res:
            tdata = tax_res.data
            lines.append("-" * 60)
            lines.append("VERGI HESABI (Turkiye - Brut/Net)")
            lines.append("-" * 60)
            lines.append(f"  Brut Temettu: ${tdata.get('gross_usd', 0):,.2f}")
            lines.append(f"  ABD Reteni (%15): ${tdata.get('us_withholding_usd', 0):,.2f}")
            lines.append(f"  Turkiye Vergi: ${tdata.get('turkish_tax_usd', 0):,.2f}")
            lines.append(f"  NET ELINIZDE: ${tdata.get('net_usd', 0):,.2f}")
            lines.append("")

        # 7. X platformu sablonlari (kopyala-yapıştır hazır)
        if self._x_template_agent:
            x_res = self._x_template_agent.last_result
            if x_res:
                lines.append("-" * 60)
                lines.append("X PLATFORMU ICIN HAZIR SABLONLAR (Kopyalayip paylasin)")
                lines.append("-" * 60)
                for i, tpl in enumerate(x_res.data.get("templates", []), 1):
                    lines.append(f"\n[SABLON {i}]")
                    lines.append(tpl)
                    lines.append("\n")
                lines.append("")

        lines.append("=" * 60)
        lines.append("RAPOR SONU")
        lines.append("=" * 60)

        return "\n".join(lines)

    def save_daily_text(self, content: str) -> str:
        from .config import REPORTS_DIR
        filename = "gunluk_rapor_" + datetime.now().strftime("%Y%m%d_%H%M%S") + ".txt"
        path = REPORTS_DIR / filename
        path.write_text(content, encoding="utf-8")
        logger.info("Gunluk rapor kaydedildi: %s", path)
        return str(path)

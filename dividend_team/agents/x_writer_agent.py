"""
X Writer Agent - X Platformu Icerigi

Is basinda:
- Temettu analizlerini X (Twitter) icin yazilar haline getirir
- 280 karakterlik postlar, hashtagler
- Gunluk hatirlatma metinleri
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional

import logging

from .base import BaseDividendAgent, DividendResult, DividendAgentStatus
from ..config import X_MAX_TWEET_LENGTH, X_HASHTAGS

logger = logging.getLogger(__name__)


class XWriterAgent(BaseDividendAgent):
    """X platformu icin temettu yatirim yazilari hazirlayan ajan."""

    def __init__(self, use_mock_data: bool = True):
        super().__init__("X Yazari Ajani", use_mock_data=use_mock_data)

    def _execute(self, context: Dict[str, Any]) -> DividendResult:
        leader_data = context.get("leader", {})
        sim_data = context.get("simulator", {})
        tax_data = context.get("tax", {})
        top_pick = leader_data.get("top_pick", {}) if isinstance(leader_data, dict) else {}
        scenarios = sim_data.get("scenarios", []) if isinstance(sim_data, dict) else []

        posts: List[str] = []

        # Post 1: Temettu hisse secimi
        if top_pick:
            posts.append(self._ticker_pick_post(top_pick))

        # Post 2: Simulasyon sonucu (2 yil)
        if scenarios:
            posts.append(self._simulation_post(scenarios[-1] if scenarios else {}))

        # Post 3: Vergi/net gelir hatirlatmasi
        if tax_data:
            posts.append(self._tax_reminder_post(tax_data))

        # Post 4: Gunluk hatirlatma
        posts.append(self._daily_reminder_post())

        summary = f"{len(posts)} adet X platformu postu olusturuldu."

        return DividendResult(
            agent_name=self.name,
            timestamp=datetime.now(),
            status=DividendAgentStatus.COMPLETED,
            data={
                "posts": posts,
                "post_count": len(posts),
                "hashtags": " ".join(X_HASHTAGS),
            },
            summary=summary,
            confidence=0.85,
            metadata={"platform": "X/Twitter"},
        )

    def _ticker_pick_post(self, pick: Dict[str, Any]) -> str:
        lines = [
            f"💰 Temettu Hisse: ${pick.get('ticker', '-')}",
            f"📊 Getiri: %{pick.get('dividend_yield', 0)}",
            f"📅 Temettu Buyumesi: {pick.get('dividend_growth_years', 0)} yil",
            f"💵 Fiyat: ${pick.get('current_price', pick.get('price_usd', 0)):,.2f}",
            "",
            "Duzgun secim, gunluk gelir icin.",
            "",
            " ".join(X_HASHTAGS),
        ]
        return "\n".join(lines)

    def _simulation_post(self, scenario: Dict[str, Any]) -> str:
        if not scenario:
            return "Simulasyon verisi yok."
        lines = [
            f"📈 {scenario.get('ticker', '-')} - 2 Yillik Simulasyon",
            f"📅 {scenario.get('start_date', '-')} -> {scenario.get('end_date', '-')}",
            f"💵 Yatirim: ${scenario.get('investment_usd', 0):,.0f}",
            f"📊 Hisse: {scenario.get('shares_bought', 0)} adet",
            f"💰 Suanki Deger: ${scenario.get('current_value_usd', 0):,.2f}",
            f"🎯 Toplam Getiri: ${scenario.get('total_return_usd', 0):,.2f} (%{scenario.get('total_return_pct', 0)})",
            f"💸 Cekilirse: ${scenario.get('cash_if_withdrawn_usd', 0):,.2f}",
            "",
            " ".join(X_HASHTAGS),
        ]
        return "\n".join(lines)

    def _tax_reminder_post(self, tax: Dict[str, Any]) -> str:
        lines = [
            "🇹🇷 Turkiye Vergi Hatirlatmasi:",
            f"Brüt Temettu: ${tax.get('gross_usd', 0):,.2f}",
            f"ABD Reteni (%15): ${tax.get('us_withholding_usd', 0):,.2f}",
            f"Tr Vergi: ${tax.get('turkish_tax_usd', 0):,.2f}",
            f"Net Elinizde: ${tax.get('net_usd', 0):,.2f}",
            "",
            "Vergi sonrasi net geliriniz bu kadar.",
            "",
            " ".join(X_HASHTAGS),
        ]
        return "\n".join(lines)

    def _daily_reminder_post(self) -> str:
        today = datetime.now().strftime("%d.%m.%Y")
        lines = [
            f"☀️ Gunluk Temettu Hatirlatmasi - {today}",
            "Temettu getirisi saglikli hisseleri takip etmeyi unutmayin.",
            "Duzgun secimle gunluk pasif gelir kazanabilirsiniz.",
            "",
            " ".join(X_HASHTAGS),
        ]
        return "\n".join(lines)

    def get_all_posts(self) -> List[str]:
        res = self.last_result
        return res.data.get("posts", []) if res else []

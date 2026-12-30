"""
Weekly Return Agent - 1 Haftalik Getiri Analizi

Is basinda:
- 1 hafta once paylasilan hisseleri alir
- "1 hafta once $1000 yatsaydik su an ne olurdu?" hesaplar
- Haftalik olarak paylasilabilir analiz uretir
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any, Dict, List

import logging

from .base import BaseDividendAgent, DividendResult, DividendAgentStatus

logger = logging.getLogger(__name__)


class WeeklyReturnAgent(BaseDividendAgent):
    """1 haftalik getiri analizi yapan ajan."""

    def __init__(self, use_mock_data: bool = True):
        super().__init__("Haftalik Getiri Ajani", use_mock_data=use_mock_data)

    def _execute(self, context: Dict[str, Any]) -> DividendResult:
        # Onceki hafta paylasilan hisseler (scout'dan veya context'den)
        weekly_picks = self._get_weekly_picks()
        current_prices = self._get_current_prices()

        today = datetime.now()
        one_week_ago = today - timedelta(days=7)

        weekly_analysis: List[Dict[str, Any]] = []

        for pick in weekly_picks:
            ticker = pick.get("ticker", "-")
            price_week_ago = pick.get("current_price", pick.get("price_usd", 0))
            current_price = current_prices.get(ticker, price_week_ago)

            # $1000 yatirim senaryosu
            investment = 1000.0
            shares_if_bought = round(investment / price_week_ago, 2)
            current_value = round(shares_if_bought * current_price, 2)
            weekly_return_usd = round(current_value - investment, 2)
            weekly_return_pct = round((weekly_return_usd / investment) * 100, 2)

            weekly_analysis.append({
                "ticker": ticker,
                "name": pick.get("name", "-"),
                "one_week_ago_date": one_week_ago.strftime("%d.%m.%Y"),
                "current_date": today.strftime("%d.%m.%Y"),
                "price_one_week_ago": price_week_ago,
                "current_price": current_price,
                "investment_usd": investment,
                "shares_if_bought_week_ago": shares_if_bought,
                "current_value_if_bought_week_ago": current_value,
                "weekly_return_usd": weekly_return_usd,
                "weekly_return_pct": weekly_return_pct,
            })

        has_weekly = len(weekly_analysis) > 0

        summary = (
            f"Haftalik getiri analizi: {len(weekly_analysis)} hisse | "
            f"Ortalama getiri: %{sum(w['weekly_return_pct'] for w in weekly_analysis) / len(weekly_analysis) if weekly_analysis else 0:.2f}"
        )

        return DividendResult(
            agent_name=self.name,
            timestamp=datetime.now(),
            status=DividendAgentStatus.COMPLETED,
            data={
                "weekly_analysis": weekly_analysis,
                "has_weekly": has_weekly,
                "today": today.strftime("%d.%m.%Y"),
                "one_week_ago": one_week_ago.strftime("%d.%m.%Y"),
                "count": len(weekly_analysis),
            },
            summary=summary,
            confidence=0.78,
            metadata={"analysis_type": "weekly_return"},
        )

    def _get_weekly_picks(self) -> List[Dict[str, Any]]:
        if self.use_mock_data:
            return [
                {"ticker": "JNJ", "name": "Johnson & Johnson", "price_usd": 164.50},
                {"ticker": "PG", "name": "Procter & Gamble", "price_usd": 153.20},
                {"ticker": "KO", "name": "Coca-Cola", "price_usd": 62.40},
                {"ticker": "PEP", "name": "PepsiCo", "price_usd": 170.10},
            ]
        return []

    def _get_current_prices(self) -> Dict[str, float]:
        if self.use_mock_data:
            # Simulate small price changes over 1 week
            import random
            random.seed(42)
            return {
                "JNJ": round(164.50 * (1 + random.uniform(-0.03, 0.03)), 2),
                "PG": round(153.20 * (1 + random.uniform(-0.03, 0.03)), 2),
                "KO": round(62.40 * (1 + random.uniform(-0.03, 0.03)), 2),
                "PEP": round(170.10 * (1 + random.uniform(-0.03, 0.03)), 2),
            }
        return {}

    def get_weekly_text(self) -> str:
        """Kullanici icin haftalik getiri texti."""
        res = self.last_result
        if res is None:
            return "Haftalik getiri ajani henuz calistirilmadi."

        data = res.data
        lines: List[str] = []
        lines.append("═══════════════════════════════════════════")
        lines.append("📊 1 HAFTALIK GETIRI ANALIZI ($1000 Bazli)")
        lines.append(f"Dönem: {data.get('one_week_ago', '-')} -> {data.get('today', '-')}")
        lines.append("═══════════════════════════════════════════")
        lines.append("")

        for w in data.get("weekly_analysis", []):
            yon = "📈" if w.get("weekly_return_pct", 0) >= 0 else "📉"
            lines.append(f"{yon} ${w.get('ticker', '-')} ({w.get('name', '-')})")
            lines.append(f"  1 Hafta Once: ${w.get('price_one_week_ago', 0):,.2f}")
            lines.append(f"  Simdi: ${w.get('current_price', 0):,.2f}")
            lines.append(f"  $1000 Yatirim: {w.get('shares_if_bought_week_ago', 0)} hisse")
            lines.append(f"  Suanki Deger: ${w.get('current_value_if_bought_week_ago', 0):,.2f}")
            lines.append(f"  1 Haftalik Getiri: ${w.get('weekly_return_usd', 0):,.2f} (%{w.get('weekly_return_pct', 0)})")
            lines.append("")

        lines.append("Eger 1 hafta once bu hisseleri $1000 ile almistaysak su an ne olurdu?")
        lines.append("")
        lines.append("═══════════════════════════════════════════")
        return "\n".join(lines)

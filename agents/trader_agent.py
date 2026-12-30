"""
İşlemci / İnsider Ajanı

Borsadaki traderların (içeriden bilgililerin) giriş-çıkış işlemlerini inceler.
Alım-satım yoğunluğunu ve trendini analiz eder.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional

import logging

from .base_agent import AnalysisResult, BaseAgent
import config as cfg

logger = logging.getLogger(__name__)


class TraderAgent(BaseAgent):
    """Trader / insider işlemlerini analiz eden ajan."""

    def __init__(self, use_mock_data: bool = True):
        super().__init__("Islemci Ajanı", use_mock_data=use_mock_data)

    def _execute(self, context: Optional[Dict[str, Any]] = None) -> AnalysisResult:
        if self.use_mock_data:
            trades = self._mock_trades()
        else:
            trades = self._fetch_live_trades()

        total_buy = sum(t["amount"] for t in trades if t["type"] == "BUY")
        total_sell = sum(t["amount"] for t in trades if t["type"] == "SELL")
        net_flow = total_buy - total_sell

        flow_trend = "ALIM_YOGUNU" if net_flow > 0 else "SATIS_YOGUNU"
        confidence = min(0.90, 0.5 + abs(net_flow) / 1_000_000)

        summary = (
            f"Islemci Akisi: Alim ${total_buy:,.0f} | Satis ${total_sell:,.0f} | "
            f"Net {flow_trend.replace('_', ' ')}"
        )

        return AnalysisResult(
            agent_name=self.name,
            timestamp=datetime.now(),
            data={
                "trades": trades,
                "total_buy": total_buy,
                "total_sell": total_sell,
                "net_flow": net_flow,
                "trend": flow_trend,
            },
            summary=summary,
            confidence=round(confidence, 2),
            metadata={"source": "mock" if self.use_mock_data else "sec/insider"},
        )

    def _mock_trades(self) -> List[Dict[str, Any]]:
        import random

        random.seed(42)
        traders = ["Citadel", "Vanguard", "BlackRock", "Goldman Sachs", "JP Morgan"]
        trades = []
        for _ in range(12):
            t = {
                "firm": random.choice(traders),
                "type": random.choice(["BUY", "SELL"]),
                "amount": round(random.uniform(100_000, 5_000_000), 2),
                "ticker": random.choice(list(cfg.NASDAQ_SYMBOLS.keys())),
            }
            trades.append(t)
        return trades

    def _fetch_live_trades(self) -> List[Dict[str, Any]]:
        # SEC Form 4 / insider trading veri kaynağı buraya gelecek
        return []

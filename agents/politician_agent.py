"""
Siyasetçi Ajanı

Siyasetçilerin hisse alım-satımını (finansal beyanları) takip eder ve
hangileri neyi aldı/sattığını inceleyen ajan.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional

import logging

from .base_agent import AnalysisResult, BaseAgent
import config as cfg

logger = logging.getLogger(__name__)


class PoliticianAgent(BaseAgent):
    """Siyasetçi hisse işlemlerini analiz eden ajan."""

    def __init__(self, use_mock_data: bool = True):
        super().__init__("Siyasetci Ajanı", use_mock_data=use_mock_data)

    def _execute(self, context: Optional[Dict[str, Any]] = None) -> AnalysisResult:
        if self.use_mock_data:
            trades = self._mock_politician_trades()
        else:
            trades = self._fetch_live_politician_trades()

        buys = [t for t in trades if t["type"] == "BUY"]
        sells = [t for t in trades if t["type"] == "SELL"]

        top_buy = max(buys, key=lambda x: x["amount"]) if buys else None
        top_sell = max(sells, key=lambda x: x["amount"]) if sells else None

        summary_parts = []
        if top_buy:
            summary_parts.append(
                f"En buyuk alim: {top_buy['name']} -> {top_buy['ticker']} "
                f"(${top_buy['amount']:,.0f})"
            )
        if top_sell:
            summary_parts.append(
                f"En buyuk satis: {top_sell['name']} -> {top_sell['ticker']} "
                f"(${top_sell['amount']:,.0f})"
            )

        summary = "Siyasetci Islemleri: " + " | ".join(summary_parts)

        return AnalysisResult(
            agent_name=self.name,
            timestamp=datetime.now(),
            data={
                "trades": trades,
                "buys": buys,
                "sells": sells,
                "top_buy": top_buy,
                "top_sell": top_sell,
            },
            summary=summary,
            confidence=0.75,
            metadata={"source": "mock" if self.use_mock_data else "senate/house disclosures"},
        )

    def _mock_politician_trades(self) -> List[Dict[str, Any]]:
        return [
            {
                "name": "Senator A",
                "party": "Parti X",
                "ticker": "NVDA",
                "type": "BUY",
                "amount": 150_000,
                "date": "2024-03-10",
            },
            {
                "name": "Representatif B",
                "party": "Parti Y",
                "ticker": "AAPL",
                "type": "SELL",
                "amount": 85_000,
                "date": "2024-03-12",
            },
            {
                "name": "Senator C",
                "party": "Parti X",
                "ticker": "MSFT",
                "type": "BUY",
                "amount": 200_000,
                "date": "2024-03-14",
            },
            {
                "name": "Representatif D",
                "party": "Parti Y",
                "ticker": "TSLA",
                "type": "BUY",
                "amount": 60_000,
                "date": "2024-03-15",
            },
        ]

    def _fetch_live_politician_trades(self) -> List[Dict[str, Any]]:
        # ABD Senat/Temsilciler Meclisi finansal beyanları buraya gelecek
        return []

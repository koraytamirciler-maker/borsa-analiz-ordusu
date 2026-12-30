"""
Emtia / Gıda Ajanı

Un, mısır, soya gibi gıda ve temel emtiaları analiz eden ajan.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, Optional

import logging

from .base_agent import AnalysisResult, BaseAgent
import config as cfg

logger = logging.getLogger(__name__)


class CommodityAgent(BaseAgent):
    """Emtia ve gıda fiyatlarını analiz eden ajan."""

    def __init__(self, use_mock_data: bool = True):
        super().__init__("Emtia Ajanı", use_mock_data=use_mock_data)

    def _execute(self, context: Optional[Dict[str, Any]] = None) -> AnalysisResult:
        if self.use_mock_data:
            prices = self._mock_commodity_prices()
        else:
            prices = self._fetch_live_commodity_prices()

        lines = []
        for name, info in prices.items():
            change = info.get("change_percent", 0)
            arrow = "▲" if change >= 0 else "▼"
            lines.append(f"{name}: {info.get('price', 0):,.2f} {arrow} %{change:+.2f}")

        summary = "Emtia/Gida Ozeti: " + " | ".join(lines)

        return AnalysisResult(
            agent_name=self.name,
            timestamp=datetime.now(),
            data={"commodities": prices},
            summary=summary,
            confidence=0.80,
            metadata={"source": "mock" if self.use_mock_data else "cme/cbot"},
        )

    def _mock_commodity_prices(self) -> Dict[str, Any]:
        import random

        random.seed(7)
        base_prices = {
            "Un (Wheat)": 650,
            "Misir (Corn)": 480,
            "Soya (Soybeans)": 1250,
            "Altin (Gold)": 2350,
            "Petrol (Oil)": 82,
        }
        data = {}
        for name, base in base_prices.items():
            change = round(random.uniform(-3.0, 3.0), 2)
            price = round(base * (1 + change / 100), 2)
            data[name] = {
                "price": price,
                "change_percent": change,
                "unit": "bushel" if name in ("Un (Wheat)", "Misir (Corn)", "Soya (Soybeans)") else "ounce/barrel",
            }
        return data

    def _fetch_live_commodity_prices(self) -> Dict[str, Any]:
        import yfinance as yf

        data = {}
        for name, ticker in cfg.COMMODITY_SYMBOLS.items():
            tk = yf.Ticker(ticker)
            hist = tk.history(period="5d")
            if hist.empty:
                continue
            last_close = float(hist["Close"].iloc[-1])
            prev_close = float(hist["Close"].iloc[0])
            change_pct = ((last_close - prev_close) / prev_close) * 100
            data[name] = {
                "price": round(last_close, 2),
                "change_percent": round(change_pct, 2),
                "ticker": ticker,
            }
        return data

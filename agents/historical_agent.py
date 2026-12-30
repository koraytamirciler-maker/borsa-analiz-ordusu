"""
Tarihsel Analiz Ajanı

Geçmiş yılların borsa analizlerini ay, gün ve dönem dönemde analiz eder.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional

import logging

from .base_agent import AnalysisResult, BaseAgent
import config as cfg

logger = logging.getLogger(__name__)


class HistoricalAgent(BaseAgent):
    """Geçmiş yılları ay/gün/dönem bazında analiz eden ajan."""

    def __init__(self, use_mock_data: bool = True):
        super().__init__("Tarihsel Ajanı", use_mock_data=use_mock_data)

    def _execute(self, context: Optional[Dict[str, Any]] = None) -> AnalysisResult:
        if self.use_mock_data:
            history = self._mock_history()
        else:
            history = self._fetch_history()

        # Ay bazlı ortalama getiri
        monthly = self._aggregate_by_month(history)
        # Gün bazlı (haftanın günleri)
        daily = self._aggregate_by_weekday(history)
        # Dönem bazlı (çeyrek)
        quarterly = self._aggregate_by_quarter(history)

        summary = (
            f"Tarihsel Analiz: {len(history)} günlük veri işlendi. "
            f"En iyi ay: {max(monthly, key=monthly.get, default='-')} | "
            f"En iyi çeyrek: {max(quarterly, key=quarterly.get, default='-')}"
        )

        return AnalysisResult(
            agent_name=self.name,
            timestamp=datetime.now(),
            data={
                "history_count": len(history),
                "monthly_avg": monthly,
                "weekday_avg": daily,
                "quarterly_avg": quarterly,
            },
            summary=summary,
            confidence=0.82,
            metadata={"source": "mock" if self.use_mock_data else "yfinance history"},
        )

    def _mock_history(self) -> List[Dict[str, Any]]:
        import random

        random.seed(123)
        data = []
        base = datetime(2020, 1, 1)
        price = 150.0
        for i in range(1000):
            date = base + timedelta(days=i)
            change = random.uniform(-0.03, 0.03)
            price = round(price * (1 + change), 2)
            data.append({"date": date.strftime("%Y-%m-%d"), "close": price})
        return data

    def _fetch_history(self) -> List[Dict[str, Any]]:
        import yfinance as yf

        tk = yf.Ticker("^IXIC")
        hist = tk.history(period="5y")
        data = []
        for idx, row in hist.iterrows():
            data.append({"date": idx.strftime("%Y-%m-%d"), "close": float(row["Close"])})
        return data

    def _aggregate_by_month(self, history: List[Dict[str, Any]]) -> Dict[str, float]:
        from collections import defaultdict

        monthly: Dict[str, List[float]] = defaultdict(list)
        for item in history:
            dt = datetime.strptime(item["date"], "%Y-%m-%d")
            key = dt.strftime("%Y-%m")
            monthly[key].append(item["close"])
        return {k: round(sum(v) / len(v), 2) for k, v in monthly.items()}

    def _aggregate_by_weekday(self, history: List[Dict[str, Any]]) -> Dict[str, float]:
        from collections import defaultdict

        weekday: Dict[str, List[float]] = defaultdict(list)
        for item in history:
            dt = datetime.strptime(item["date"], "%Y-%m-%d")
            key = dt.strftime("%A")
            weekday[key].append(item["close"])
        return {k: round(sum(v) / len(v), 2) for k, v in weekday.items()}

    def _aggregate_by_quarter(self, history: List[Dict[str, Any]]) -> Dict[str, float]:
        from collections import defaultdict

        quarterly: Dict[str, List[float]] = defaultdict(list)
        for item in history:
            dt = datetime.strptime(item["date"], "%Y-%m-%d")
            q = (dt.month - 1) // 3 + 1
            key = f"{dt.year}-Q{q}"
            quarterly[key].append(item["close"])
        return {k: round(sum(v) / len(v), 2) for k, v in quarterly.items()}

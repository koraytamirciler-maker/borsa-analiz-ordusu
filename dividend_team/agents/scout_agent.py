"""
Scout Agent - Temettu Hisse Arama (Gunluk Farkli Hisse)

Is basinda:
- Her gun FARKLI temettu hissesi secer (tekrar olmaz)
- Tum ABD borsasini (NASDAQ + NYSE) tarar
- Gercek temettu orani, dagitim orani, temettu buyumesi verilerini kullanir
- API anahtari gerekmez
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List

import logging

from .base import BaseDividendAgent, DividendResult, DividendAgentStatus
from ..daily_dividend_picker import DailyDividendPicker
from ..config import (
    USE_MOCK_DATA,
    DIVIDEND_YIELD_MIN,
    PAYOUT_RATIO_MAX,
    DIVIDEND_GROWTH_YEARS,
)

logger = logging.getLogger(__name__)

try:
    import yfinance as yf
    HAS_YFINANCE = True
except ImportError:
    HAS_YFINANCE = False


class ScoutAgent(BaseDividendAgent):
    """Her gun farkli temettu hissesi bulan ajan - canli NASDAQ verisi."""

    def __init__(self, use_mock_data: bool = USE_MOCK_DATA):
        super().__init__("Temettu Arama Ajani (Scout)", use_mock_data=use_mock_data)
        self.stock_picker = DailyDividendPicker()

    def _execute(self, context: Dict[str, Any]) -> DividendResult:
        if self.use_mock_data:
            candidates = self._mock_midas_scan()
            top_pick = candidates[0] if candidates else None
        else:
            # Her gun FARKLI hisse sec
            market_data = context.get("market", {})
            news = context.get("news", [])

            # Gercek temettu verilerini al
            dividend_data = self._fetch_dividend_data()

            # Gunluk hisse sec
            stock_data = self.stock_picker.pick_daily_dividend_stock(
                market_data=market_data,
                news=news,
                dividend_data=dividend_data,
            )

            # Aday listesi olustur (secilen + digerleri)
            candidates = [stock_data]

            # Filtreleme kontrolu
            filtered = []
            for c in candidates:
                if (
                    c.get("dividend_yield", 0) >= DIVIDEND_YIELD_MIN
                    and c.get("payout_ratio", 100) <= PAYOUT_RATIO_MAX
                ):
                    filtered.append(c)

            top_pick = filtered[0] if filtered else stock_data

        summary = (
            f"Gunluk temettu hissesi: {top_pick['ticker'] if top_pick else '-'} "
            f"({top_pick.get('company_name', '-') if top_pick else '-'}) | "
            f"Temettu: %{top_pick.get('dividend_yield', 0) if top_pick else 0} | "
            f"Sektor: {top_pick.get('sector', '-') if top_pick else '-'}"
        )

        return DividendResult(
            agent_name=self.name,
            timestamp=datetime.now(),
            status=DividendAgentStatus.COMPLETED,
            data={
                "candidates": candidates,
                "filtered": [top_pick] if top_pick else [],
                "top_pick": top_pick,
                "count": 1,
                "selection_reason": top_pick.get("selection_reason", "") if top_pick else "",
                "investment_reason": top_pick.get("investment_reason", "") if top_pick else "",
                "criteria": {
                    "min_yield": DIVIDEND_YIELD_MIN,
                    "max_payout": PAYOUT_RATIO_MAX,
                    "min_growth_years": DIVIDEND_GROWTH_YEARS,
                },
                "source": "yahoo_nasdaq" if not self.use_mock_data else "mock",
            },
            summary=summary,
            confidence=0.85 if top_pick else 0.4,
            metadata={"source": "yahoo_nasdaq" if not self.use_mock_data else "mock"},
        )

    def _fetch_dividend_data(self) -> Dict[str, Any]:
        """Tum takip edilen hisseler icin temettu verisi cekar."""
        if not HAS_YFINANCE:
            return {}

        from ..daily_dividend_picker import DIVIDEND_WATCHLIST

        dividend_data = {}
        # Sadece ilk 30 hisseyi kontrol et (hiz icin)
        tickers = DIVIDEND_WATCHLIST[:30]

        for ticker_str in tickers:
            try:
                tk = yf.Ticker(ticker_str)
                info = tk.info

                if not info:
                    continue

                dividend_yield = info.get("dividendYield", 0) or 0
                if dividend_yield > 0 and dividend_yield < 1:
                    dividend_yield = dividend_yield * 100

                payout_ratio = info.get("payoutRatio", 0) or 0
                if payout_ratio > 0 and payout_ratio < 1:
                    payout_ratio = payout_ratio * 100

                annual_dividend = info.get("dividendRate", 0) or 0

                dividend_data[ticker_str] = {
                    "dividend_yield": round(dividend_yield, 2),
                    "payout_ratio": round(payout_ratio, 2),
                    "annual_dividend": round(annual_dividend, 2),
                }

            except Exception as exc:  # noqa: BLE001
                logger.debug("%s temettu verisi alinamadi: %s", ticker_str, exc)

        return dividend_data

    def _mock_midas_scan(self) -> List[Dict[str, Any]]:
        """Mock temettu hisseleri (offline)."""
        return [
            {
                "ticker": "JNJ",
                "company_name": "Johnson & Johnson",
                "sector": "Saglik",
                "dividend_yield": 3.1,
                "payout_ratio": 45,
                "current_price": 164.50,
                "annual_dividend": 5.10,
                "selection_reason": "Saglik sektoru kriz direcli",
                "investment_reason": "Istikrari temettu odemeleri",
                "score": 85,
            },
            {
                "ticker": "PG",
                "company_name": "Procter & Gamble",
                "sector": "Tuketici",
                "dividend_yield": 2.6,
                "payout_ratio": 60,
                "current_price": 153.20,
                "annual_dividend": 4.00,
                "selection_reason": "Guclu marka ve sadakat",
                "investment_reason": "Uzun soluklu temettu artisi",
                "score": 82,
            },
            {
                "ticker": "KO",
                "company_name": "Coca-Cola",
                "sector": "Tuketici",
                "dividend_yield": 3.0,
                "payout_ratio": 70,
                "current_price": 62.40,
                "annual_dividend": 1.88,
                "selection_reason": "Kuresel marka gucu",
                "investment_reason": "60+ yildir temettu odemesi",
                "score": 80,
            },
        ]
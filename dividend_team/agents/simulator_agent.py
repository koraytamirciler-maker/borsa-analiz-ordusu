"""
Simulator Agent - Yatirim Senaryolari (Canli NASDAQ Verisi)

Is basinda:
- Hangi zaman diliminde yatirim yapilirse ne zamana kadar ne kadar hisse
- Dolar bazli getiri
- Cekilirse kac dolar kalir, elinde temettu geliri
- 2 yila kadar geri donuk gercek fiyat verisiyle hesaplama
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any, Dict, List

import logging

from .base import BaseDividendAgent, DividendResult, DividendAgentStatus
from ..config import (
    USE_MOCK_DATA,
    SIMULATION_YEARS_BACK,
    DEFAULT_INVESTMENT_USD,
)

logger = logging.getLogger(__name__)

try:
    import yfinance as yf
    HAS_YFINANCE = True
except ImportError:
    HAS_YFINANCE = False


class SimulatorAgent(BaseDividendAgent):
    """Yatirim senaryolari hesaplayan ajan - canli NASDAQ verisi."""

    def __init__(self, use_mock_data: bool = USE_MOCK_DATA):
        super().__init__("Simulasyon Ajani", use_mock_data=use_mock_data)

    def _execute(self, context: Dict[str, Any]) -> DividendResult:
        ticker = context.get("ticker", "JNJ")
        current_price = context.get("price_usd", 164.50)
        annual_dividend = context.get("annual_dividend_usd", 5.10)
        net_dividend_per_share = context.get("net_dividend_usd_per_share", 4.00)
        investment_usd = context.get("investment_usd", DEFAULT_INVESTMENT_USD)

        if self.use_mock_data or not HAS_YFINANCE:
            scenarios = self._mock_scenarios(ticker, current_price, annual_dividend, net_dividend_per_share, investment_usd)
        else:
            scenarios = self._fetch_real_scenarios(ticker, current_price, annual_dividend, net_dividend_per_share, investment_usd)

        summary = (
            f"{ticker} | 2Y senaryo: {scenarios[1]['shares_bought']} hisse | "
            f"Toplam getiri: ${scenarios[1]['total_return_usd']:,.2f} "
            f"(%{scenarios[1]['total_return_pct']}) | "
            f"Cekilirse: ${scenarios[1]['cash_if_withdrawn_usd']:,.2f}"
        )

        return DividendResult(
            agent_name=self.name,
            timestamp=datetime.now(),
            status=DividendAgentStatus.COMPLETED,
            data={
                "ticker": ticker,
                "investment_usd": investment_usd,
                "scenarios": scenarios,
                "current_price": current_price,
                "annual_dividend": annual_dividend,
                "net_dividend_per_share": net_dividend_per_share,
                "source": "yahoo_nasdaq" if not self.use_mock_data else "mock",
            },
            summary=summary,
            confidence=0.85,
            metadata={"currency": "USD"},
        )

    # ------------------------------------------------------------------
    # CANLI VERI: Yahoo Finance gecmis fiyatlarla simulasyon
    # ------------------------------------------------------------------
    def _fetch_real_scenarios(
        self,
        ticker: str,
        current_price: float,
        annual_dividend: float,
        net_dividend_per_share: float,
        investment_usd: float,
    ) -> List[Dict[str, Any]]:
        scenarios: List[Dict[str, Any]] = []
        try:
            tk = yf.Ticker(ticker)
            hist = tk.history(period="5y")
            if hist.empty:
                return self._mock_scenarios(ticker, current_price, annual_dividend, net_dividend_per_share, investment_usd)
        except Exception as exc:  # noqa: BLE001
            logger.error("Gecmis fiyat alinamadi: %s", exc)
            return self._mock_scenarios(ticker, current_price, annual_dividend, net_dividend_per_share, investment_usd)

        for years_back in [1, 2]:
            try:
                if len(hist) >= years_back * 252:
                    historical_price = float(hist["Close"].iloc[-years_back * 252])
                elif len(hist) > 0:
                    historical_price = float(hist["Close"].iloc[0])
                else:
                    historical_price = current_price
            except Exception:
                historical_price = current_price

            if historical_price <= 0:
                historical_price = max(current_price, 1.0)

            shares_bought = round(investment_usd / historical_price, 2)
            current_value = round(shares_bought * current_price, 2)
            price_gain_usd = round(current_value - investment_usd, 2)

            annual_dividend_income = round(shares_bought * net_dividend_per_share, 2)
            total_dividend_over_years = round(annual_dividend_income * years_back, 2)

            total_return_usd = round(price_gain_usd + total_dividend_over_years, 2)
            total_return_pct = round((total_return_usd / investment_usd) * 100, 2)

            cash_if_withdrawn = round(current_value + total_dividend_over_years, 2)

            start_date = (datetime.now() - timedelta(days=365 * years_back)).strftime("%d.%m.%Y")
            end_date = datetime.now().strftime("%d.%m.%Y")

            scenarios.append({
                "years_back": years_back,
                "start_date": start_date,
                "end_date": end_date,
                "historical_price_usd": round(historical_price, 2),
                "current_price_usd": round(current_price, 2),
                "investment_usd": investment_usd,
                "shares_bought": shares_bought,
                "current_value_usd": current_value,
                "price_gain_usd": price_gain_usd,
                "annual_dividend_income_usd": annual_dividend_income,
                "total_dividend_usd": total_dividend_over_years,
                "total_return_usd": total_return_usd,
                "total_return_pct": total_return_pct,
                "cash_if_withdrawn_usd": cash_if_withdrawn,
                "ticker": ticker,
            })

        return scenarios

    def _mock_scenarios(
        self,
        ticker: str,
        current_price: float,
        annual_dividend: float,
        net_dividend_per_share: float,
        investment_usd: float,
    ) -> List[Dict[str, Any]]:
        scenarios: List[Dict[str, Any]] = []
        for years_back in [1, 2]:
            historical_price = round(current_price * (1 - 0.08 * years_back), 2)
            if historical_price <= 0:
                historical_price = max(current_price, 1.0)

            shares_bought = round(investment_usd / historical_price, 2)
            current_value = round(shares_bought * current_price, 2)
            price_gain_usd = round(current_value - investment_usd, 2)

            annual_dividend_income = round(shares_bought * net_dividend_per_share, 2)
            total_dividend_over_years = round(annual_dividend_income * years_back, 2)

            total_return_usd = round(price_gain_usd + total_dividend_over_years, 2)
            total_return_pct = round((total_return_usd / investment_usd) * 100, 2)

            cash_if_withdrawn = round(current_value + total_dividend_over_years, 2)

            start_date = (datetime.now() - timedelta(days=365 * years_back)).strftime("%d.%m.%Y")
            end_date = datetime.now().strftime("%d.%m.%Y")

            scenarios.append({
                "years_back": years_back,
                "start_date": start_date,
                "end_date": end_date,
                "historical_price_usd": historical_price,
                "current_price_usd": current_price,
                "investment_usd": investment_usd,
                "shares_bought": shares_bought,
                "current_value_usd": current_value,
                "price_gain_usd": price_gain_usd,
                "annual_dividend_income_usd": annual_dividend_income,
                "total_dividend_usd": total_dividend_over_years,
                "total_return_usd": total_return_usd,
                "total_return_pct": total_return_pct,
                "cash_if_withdrawn_usd": cash_if_withdrawn,
                "ticker": ticker,
            })
        return scenarios
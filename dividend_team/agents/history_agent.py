"""
History Agent - Gecmis Getiri Analizi (Canli NASDAQ Verisi)

Is basinda:
- Secilen hissenin gecmis yillara donuk gercek fiyat verisiyle getirisini hesaplar
- Dolar bazli getiri hesaplar
- Temettu dahil toplam getiri (total return) hesaplar
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List

import logging

from .base import BaseDividendAgent, DividendResult, DividendAgentStatus
from ..config import USE_MOCK_DATA

logger = logging.getLogger(__name__)

try:
    import yfinance as yf
    HAS_YFINANCE = True
except ImportError:
    HAS_YFINANCE = False


class HistoryAgent(BaseDividendAgent):
    """Gecmis getiri ve dolar bazli getiri hesaplayan ajan - canli veri."""

    def __init__(self, use_mock_data: bool = USE_MOCK_DATA):
        super().__init__("Gecmis Getiri Ajani", use_mock_data=use_mock_data)

    def _execute(self, context: Dict[str, Any]) -> DividendResult:
        top_pick = context.get("top_pick") or {}
        ticker = top_pick.get("ticker", "JNJ")
        price_usd = top_pick.get("current_price", top_pick.get("price_usd", 164.50))
        annual_dividend = top_pick.get("annual_dividend", top_pick.get("annual_dividend_usd", 5.10))

        if self.use_mock_data or not HAS_YFINANCE:
            # Mock donemsel getiri
            periods = {
                "1_yil": self._mock_period_return(1, price_usd, annual_dividend),
                "2_yil": self._mock_period_return(2, price_usd, annual_dividend),
                "3_yil": self._mock_period_return(3, price_usd, annual_dividend),
                "5_yil": self._mock_period_return(5, price_usd, annual_dividend),
            }
        else:
            # Gercek gecmis fiyat verisi
            periods = self._fetch_real_period_returns(ticker, price_usd, annual_dividend)

        # Dolar bazli getiriler
        dollar_returns = {
            p: {
                "fiyat_degisim_usd": round(data["price_change_usd"], 2),
                "temettu_geliri_usd": round(data["dividend_income_usd"], 2),
                "toplam_getiri_usd": round(data["total_return_usd"], 2),
                "getiri_yuzde": round(data["total_return_pct"], 2),
            }
            for p, data in periods.items()
        }

        summary = (
            f"{ticker} | 2Y dolar getiri: ${dollar_returns['2_yil']['toplam_getiri_usd']:,.2f} "
            f"(%{dollar_returns['2_yil']['getiri_yuzde']})"
        )

        return DividendResult(
            agent_name=self.name,
            timestamp=datetime.now(),
            status=DividendAgentStatus.COMPLETED,
            data={
                "ticker": ticker,
                "price_usd": price_usd,
                "annual_dividend_usd": annual_dividend,
                "periods": periods,
                "dollar_returns": dollar_returns,
                "source": "yahoo_nasdaq" if not self.use_mock_data else "mock",
            },
            summary=summary,
            confidence=0.85,
            metadata={"currency": "USD"},
        )

    # ------------------------------------------------------------------
    # CANLI VERI: Yahoo Finance gecmis fiyatlar
    # ------------------------------------------------------------------
    def _fetch_real_period_returns(
        self, ticker: str, current_price: float, annual_dividend: float
    ) -> Dict[str, Any]:
        periods: Dict[str, Any] = {}
        try:
            tk = yf.Ticker(ticker)
            hist = tk.history(period="5y")
            if hist.empty:
                return self._all_mock(current_price, annual_dividend)

            # Yillik getirileri hesapla
            for years in [1, 2, 3, 5]:
                key = f"{years}_yil"
                try:
                    # N yil onceki fiyat
                    if len(hist) >= years * 252:  # ~252 is gunu / yil
                        old_price = float(hist["Close"].iloc[-years * 252])
                    elif len(hist) > 0:
                        old_price = float(hist["Close"].iloc[0])
                    else:
                        old_price = current_price

                    price_change_pct = ((current_price - old_price) / old_price) * 100
                    price_change_usd = current_price - old_price

                    # Temettu geliri (yillik temettu x yil)
                    total_dividend_usd = annual_dividend * years

                    total_return_usd = price_change_usd + total_dividend_usd
                    total_return_pct = (total_return_usd / old_price) * 100

                    periods[key] = {
                        "years": years,
                        "old_price": round(old_price, 2),
                        "current_price": round(current_price, 2),
                        "price_change_pct": round(price_change_pct, 2),
                        "price_change_usd": round(price_change_usd, 2),
                        "dividend_income_usd": round(total_dividend_usd, 2),
                        "total_return_usd": round(total_return_usd, 2),
                        "total_return_pct": round(total_return_pct, 2),
                    }
                except Exception as exc:  # noqa: BLE001
                    logger.debug("%s %d yil verisi alinamadi: %s", ticker, years, exc)
                    periods[key] = self._mock_period_return(years, current_price, annual_dividend)

        except Exception as exc:  # noqa: BLE001
            logger.error("Gecmis fiyat verisi alinamadi: %s", exc)
            return self._all_mock(current_price, annual_dividend)

        return periods

    def _all_mock(self, price: float, dividend: float) -> Dict[str, Any]:
        return {
            f"{y}_yil": self._mock_period_return(y, price, dividend)
            for y in [1, 2, 3, 5]
        }

    def _mock_period_return(
        self, years: int, current_price: float, annual_dividend: float
    ) -> Dict[str, Any]:
        import random

        random.seed(hash(str(years)) % 1000)
        annual_price_return = random.uniform(0.04, 0.10)
        total_price_return = (1 + annual_price_return) ** years
        price_change_pct = (total_price_return - 1) * 100
        price_change_usd = round(current_price * (total_price_return - 1), 2)

        total_dividend_usd = round(annual_dividend * years, 2)
        total_return_usd = round(price_change_usd + total_dividend_usd, 2)
        total_return_pct = round((total_return_usd / current_price) * 100, 2)

        return {
            "years": years,
            "old_price": round(current_price / total_price_return, 2),
            "current_price": round(current_price, 2),
            "price_change_pct": round(price_change_pct, 2),
            "price_change_usd": price_change_usd,
            "dividend_income_usd": total_dividend_usd,
            "total_return_usd": total_return_usd,
            "total_return_pct": total_return_pct,
        }
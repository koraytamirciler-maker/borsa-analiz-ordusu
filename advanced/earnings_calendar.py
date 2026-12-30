"""
Earnings Takvimi (Earnings Calendar)

Yaklasan sirket kar aciklamalarini takip eder.
Canli NASDAQ verisi (yfinance) kullanir.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any, Dict, List

import logging

logger = logging.getLogger(__name__)

try:
    import yfinance as yf
    HAS_YFINANCE = True
except ImportError:
    HAS_YFINANCE = False

# Takip edilen hisseler
TRACKED_TICKERS = [
    "AAPL", "MSFT", "GOOGL", "AMZN", "TSLA",
    "NVDA", "META", "JNJ", "PG", "KO",
    "PEP", "VZ", "XOM", "CVX", "IBM",
]


class EarningsCalendar:
    """Yaklasan kar aciklamalari takip edicisi."""

    def __init__(self, use_mock_data: bool = False):
        self.use_mock_data = use_mock_data

    def get_upcoming(self, days_ahead: int = 30) -> List[Dict[str, Any]]:
        """Yaklasan N gun icindeki kar aciklamalarini listeler."""
        if self.use_mock_data or not HAS_YFINANCE:
            return self._mock_earnings(days_ahead)

        results: List[Dict[str, Any]] = []
        today = datetime.now().date()
        cutoff = today + timedelta(days=days_ahead)

        for ticker in TRACKED_TICKERS:
            try:
                tk = yf.Ticker(ticker)
                calendar = tk.calendar

                if calendar is None or calendar.empty:
                    continue

                # Earnings tarihi
                earnings_dates = tk.earnings_dates
                if earnings_dates is None:
                    continue

                for idx, row in earnings_dates.iterrows():
                    earnings_date = idx.date() if hasattr(idx, "date") else None
                    if earnings_date is None:
                        continue

                    if today <= earnings_date <= cutoff:
                        estimated = row.get("EPS Estimate", None)
                        reported = row.get("Reported EPS", None)
                        surprise = row.get("Surprise(%)", None)

                        results.append({
                            "ticker": ticker,
                            "date": earnings_date.strftime("%d.%m.%Y"),
                            "days_until": (earnings_date - today).days,
                            "estimated_eps": float(estimated) if estimated else None,
                            "reported_eps": float(reported) if reported else None,
                            "surprise_percent": float(surprise) if surprise else None,
                        })

            except Exception as exc:  # noqa: BLE001
                logger.debug("Earnings %s alinamadi: %s", ticker, exc)

        results.sort(key=lambda x: x.get("days_until", 999))
        return results

    def format_for_tweet(self, earnings: List[Dict[str, Any]]) -> str:
        """Earnings takvimini tweet metnine cevirir."""
        lines = []
        lines.append("YAKLASAN KAR ACIKLAMALARI")
        lines.append("")
        for e in earnings[:8]:
            gun = e.get("days_until", 0)
            if gun == 0:
                zaman = "BUGUN"
            elif gun == 1:
                zaman = "YARIN"
            else:
                zaman = f"{gun} gun sonra"
            lines.append(f"  ${e.get('ticker', '-')} - {e.get('date', '-')} ({zaman})")
        lines.append("")
        lines.append("Earnings oncesi/sonrasi hareketlilik olabilir.")
        lines.append("#Earnings #Borsa #Yatirim")
        return "\n".join(lines)

    def _mock_earnings(self, days_ahead: int) -> List[Dict[str, Any]]:
        import random
        random.seed(42)
        results = []
        today = datetime.now().date()
        for ticker in TRACKED_TICKERS[:8]:
            days = random.randint(1, days_ahead)
            date = today + timedelta(days=days)
            results.append({
                "ticker": ticker,
                "date": date.strftime("%d.%m.%Y"),
                "days_until": days,
                "estimated_eps": round(random.uniform(0.5, 3.0), 2),
                "reported_eps": None,
                "surprise_percent": None,
            })
        results.sort(key=lambda x: x["days_until"])
        return results

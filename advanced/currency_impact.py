"""
USD/TRY Kur Etkisi (Currency Impact)

Turk yatirimcisi icin dolar bazli getirinin TL karsiligini hesaplar.
Canli kur verisi (yfinance USDTRY=X) kullanir.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict

import logging

logger = logging.getLogger(__name__)

try:
    import yfinance as yf
    HAS_YFINANCE = True
except ImportError:
    HAS_YFINANCE = False


class CurrencyImpact:
    """USD/TRY kur etkisi hesaplayici."""

    def __init__(self, use_mock_data: bool = False):
        self.use_mock_data = use_mock_data

    def get_current_rate(self) -> float:
        """Guncel USD/TRY kurunu alir."""
        if self.use_mock_data or not HAS_YFINANCE:
            return 34.0
        try:
            tk = yf.Ticker("TRY=X")  # USD/TRY
            hist = tk.history(period="1d")
            if not hist.empty:
                return float(hist["Close"].iloc[-1])
        except Exception as exc:  # noqa: BLE001
            logger.error("Kur verisi alinamadi: %s", exc)
        return 34.0

    def get_rate_history(self, days: int = 30) -> Dict[str, Any]:
        """Gecmis kur verileri."""
        if self.use_mock_data or not HAS_YFINANCE:
            return {"current": 34.0, "change_percent": 0.0, "history": []}
        try:
            tk = yf.Ticker("TRY=X")
            hist = tk.history(period=f"{days}d")
            if hist.empty:
                return {"current": 34.0, "change_percent": 0.0, "history": []}

            current = float(hist["Close"].iloc[-1])
            first = float(hist["Close"].iloc[0])
            change_pct = ((current - first) / first) * 100 if first > 0 else 0

            history = []
            for idx, row in hist.iterrows():
                history.append({
                    "date": idx.strftime("%d.%m.%Y"),
                    "rate": round(float(row["Close"]), 4),
                })

            return {
                "current": round(current, 4),
                "change_percent": round(change_pct, 2),
                "history": history,
            }
        except Exception as exc:  # noqa: BLE001
            logger.error("Kur gecmisi alinamadi: %s", exc)
            return {"current": 34.0, "change_percent": 0.0, "history": []}

    def convert(
        self,
        usd_amount: float,
        rate: float = None,
    ) -> Dict[str, Any]:
        """USD tutarini TL'ye cevirir ve getiri analizi yapar."""
        if rate is None:
            rate = self.get_current_rate()

        tl_amount = usd_amount * rate

        return {
            "usd_amount": round(usd_amount, 2),
            "try_amount": round(tl_amount, 2),
            "rate": round(rate, 4),
            "timestamp": datetime.now().isoformat(),
        }

    def analyze_impact(
        self,
        usd_return: float,
        investment_usd: float,
        holding_days: int = 365,
    ) -> Dict[str, Any]:
        """
        Dolar bazli getirinin TL karsiligini ve kur etkisini analiz eder.
        """
        rate_data = self.get_rate_history(max(holding_days, 30))
        current_rate = rate_data["current"]
        rate_change = rate_data["change_percent"]

        # TL bazli getiri
        tl_return = usd_return * current_rate

        # Kur etkisi: USD kazanci + kur degisimi etkisi
        # Basit hesap: USD getirisi %X, kur degisimi %Y ise toplam ~ X+Y
        usd_return_pct = (usd_return / investment_usd * 100) if investment_usd > 0 else 0
        approx_total_return_pct = usd_return_pct + rate_change

        return {
            "usd_return": round(usd_return, 2),
            "usd_return_percent": round(usd_return_pct, 2),
            "try_return": round(tl_return, 2),
            "current_rate": current_rate,
            "rate_change_percent": rate_change,
            "approx_total_return_percent": round(approx_total_return_pct, 2),
            "investment_usd": investment_usd,
            "investment_try": round(investment_usd * current_rate, 2),
        }

    def format_for_tweet(self, impact: Dict[str, Any]) -> str:
        """Kur etkisini tweet metnine cevirir."""
        lines = []
        lines.append("USD/TRY KUR ETKISI")
        lines.append(f"Yatirim: ${impact.get('investment_usd', 0):,.0f} "
                     f"(= {impact.get('investment_try', 0):,.0f} TL)")
        lines.append(f"Guncel Kur: {impact.get('current_rate', 0):.4f}")
        lines.append(f"Kur Degisimi: %{impact.get('rate_change_percent', 0)}")
        lines.append("")
        lines.append(f"USD Getirisi: ${impact.get('usd_return', 0):,.2f} "
                     f"(%{impact.get('usd_return_percent', 0)})")
        lines.append(f"TL Getirisi: {impact.get('try_return', 0):,.2f} TL")
        lines.append(f"TOPLAM (yaklasik): %{impact.get('approx_total_return_percent', 0)}")
        lines.append("")
        lines.append("Kur degisimi getiriyi etkiler.")
        lines.append("#DolarKuru #USDTRY #Yatirim")
        return "\n".join(lines)

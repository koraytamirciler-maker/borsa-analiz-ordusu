"""
Risk Metrikleri (Risk Metrics)

Volatilite, maksimum dusus (drawdown), Sharpe benzeri risk analizi.
Canli NASDAQ verisiyle hesaplar.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List

import logging

logger = logging.getLogger(__name__)

try:
    import yfinance as yf
    import numpy as np
    HAS_YFINANCE = True
except ImportError:
    HAS_YFINANCE = False


class RiskMetrics:
    """Risk metrikleri hesaplayici."""

    def __init__(self, use_mock_data: bool = False):
        self.use_mock_data = use_mock_data

    def analyze(self, ticker: str, period: str = "1y") -> Dict[str, Any]:
        """Bir hisse icin risk metriklerini hesaplar."""
        if self.use_mock_data or not HAS_YFINANCE:
            return self._mock_risk(ticker)

        try:
            tk = yf.Ticker(ticker)
            hist = tk.history(period=period)
            if hist.empty or len(hist) < 30:
                return self._mock_risk(ticker)
        except Exception as exc:  # noqa: BLE001
            logger.error("Risk verisi alinamadi %s: %s", ticker, exc)
            return self._mock_risk(ticker)

        close = hist["Close"]
        returns = close.pct_change().dropna()

        # Yillik volatilite
        annual_volatility = float(returns.std() * np.sqrt(252) * 100)

        # Maksimum dusus (drawdown)
        cumulative = (1 + returns).cumprod()
        rolling_max = cumulative.cummax()
        drawdown = (cumulative - rolling_max) / rolling_max
        max_drawdown = float(drawdown.min() * 100)

        # Yillik getiri
        total_return = (close.iloc[-1] / close.iloc[0] - 1) * 100
        years = len(hist) / 252
        annual_return = ((1 + total_return / 100) ** (1 / years) - 1) * 100 if years > 0 else 0

        # Sharpe benzeri (risksiz oran ~4.5% USD)
        risk_free_rate = 4.5
        sharpe = (annual_return - risk_free_rate) / annual_volatility if annual_volatility > 0 else 0

        # Risk seviyesi
        if annual_volatility < 15:
            risk_level = "DUSUK"
        elif annual_volatility < 25:
            risk_level = "ORTA"
        elif annual_volatility < 40:
            risk_level = "YUKSEK"
        else:
            risk_level = "COK YUKSEK"

        return {
            "ticker": ticker,
            "annual_volatility_percent": round(annual_volatility, 2),
            "max_drawdown_percent": round(max_drawdown, 2),
            "annual_return_percent": round(annual_return, 2),
            "sharpe_ratio": round(sharpe, 2),
            "risk_level": risk_level,
            "data_points": len(hist),
            "period": period,
            "source": "yahoo_nasdaq",
            "timestamp": datetime.now().isoformat(),
        }

    def _mock_risk(self, ticker: str) -> Dict[str, Any]:
        import random
        random.seed(hash(ticker) % 1000)
        vol = round(random.uniform(10, 45), 2)
        if vol < 15:
            level = "DUSUK"
        elif vol < 25:
            level = "ORTA"
        elif vol < 40:
            level = "YUKSEK"
        else:
            level = "COK YUKSEK"
        return {
            "ticker": ticker,
            "annual_volatility_percent": vol,
            "max_drawdown_percent": round(-random.uniform(5, 30), 2),
            "annual_return_percent": round(random.uniform(-10, 25), 2),
            "sharpe_ratio": round(random.uniform(-0.5, 2.0), 2),
            "risk_level": level,
            "data_points": 252,
            "period": "1y",
            "source": "mock",
            "timestamp": datetime.now().isoformat(),
        }

    def format_for_tweet(self, risk: Dict[str, Any]) -> str:
        """Risk analizini tweet metnine cevirir."""
        lines = []
        lines.append(f"RISK ANALIZI: ${risk.get('ticker', '-')}")
        lines.append(f"Volatilite: %{risk.get('annual_volatility_percent', 0)}")
        lines.append(f"Maks Dusus: %{risk.get('max_drawdown_percent', 0)}")
        lines.append(f"Yillik Getiri: %{risk.get('annual_return_percent', 0)}")
        lines.append(f"Sharpe: {risk.get('sharpe_ratio', 0)}")
        lines.append(f"Risk Seviyesi: {risk.get('risk_level', '-')}")
        lines.append("")
        lines.append("Risk metrikleri gecmis verilere dayanir.")
        lines.append("#RiskAnalizi #Borsa #Yatirim")
        return "\n".join(lines)

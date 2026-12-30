"""
Teknik Gostergeler (Technical Indicators)

RSI, MACD, Hareketli Ortalama (SMA/EMA), Bollinger Bantlari.
Canli NASDAQ verisiyle (yfinance) hesaplar, API anahtari gerekmez.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional

import logging

logger = logging.getLogger(__name__)

try:
    import yfinance as yf
    import pandas as pd
    import numpy as np
    HAS_YFINANCE = True
except ImportError:
    HAS_YFINANCE = False


class TechnicalIndicators:
    """Teknik gosterge hesaplayici - canli veri."""

    def __init__(self, use_mock_data: bool = False):
        self.use_mock_data = use_mock_data

    def analyze(self, ticker: str) -> Dict[str, Any]:
        """
        Bir hisse icin tum teknik gostergeleri hesaplar.
        Sonuc: sinyal (AL/SAT/TUT), gosterge degerleri, aciklama.
        """
        if self.use_mock_data or not HAS_YFINANCE:
            return self._mock_analysis(ticker)

        try:
            tk = yf.Ticker(ticker)
            hist = tk.history(period="6mo", interval="1d")
            if hist.empty or len(hist) < 30:
                return self._mock_analysis(ticker)
        except Exception as exc:  # noqa: BLE001
            logger.error("Teknik veri alinamadi %s: %s", ticker, exc)
            return self._mock_analysis(ticker)

        close = hist["Close"]
        high = hist["High"]
        low = hist["Low"]

        # Gostergeleri hesapla
        rsi = self._rsi(close, period=14)
        macd_line, signal_line, histogram = self._macd(close)
        sma_20 = close.rolling(window=20).mean().iloc[-1]
        sma_50 = close.rolling(window=50).mean().iloc[-1]
        ema_12 = close.ewm(span=12, adjust=False).mean().iloc[-1]
        current_price = float(close.iloc[-1])

        # Bollinger Bantlari
        bb_mid = sma_20
        bb_std = close.rolling(window=20).std().iloc[-1]
        bb_upper = bb_mid + 2 * bb_std
        bb_lower = bb_mid - 2 * bb_std

        # Sinyal uret
        signals = []
        if rsi < 30:
            signals.append("RSI asiri satim bolgesinde (alim firsati)")
        elif rsi > 70:
            signals.append("RSI asiri alim bolgesinde (dikkat)")

        if macd_line > signal_line:
            signals.append("MACD pozitif yon (yukselis isareti)")
        else:
            signals.append("MACD negatif yon (dusus isareti)")

        if current_price > sma_20:
            signals.append("Fiyat 20 gunluk ortalamanin uzerinde")
        else:
            signals.append("Fiyat 20 gunluk ortalamanin altinda")

        if current_price < bb_lower:
            signals.append("Fiyat alt Bollinger bandinda (asiri satim)")
        elif current_price > bb_upper:
            signals.append("Fiyat ust Bollinger bandinda (asiri alim)")

        # Genel sinyal
        buy_count = sum(
            1 for s in signals
            if any(w in s.lower() for w in ["alim", "pozitif", "uzerinde"])
        )
        sell_count = sum(
            1 for s in signals
            if any(w in s.lower() for w in ["dikkat", "negatif", "altinda", "dusus"])
        )

        if buy_count > sell_count:
            overall = "AL"
        elif sell_count > buy_count:
            overall = "SAT"
        else:
            overall = "TUT"

        return {
            "ticker": ticker,
            "current_price": round(current_price, 2),
            "rsi": round(rsi, 2),
            "macd": round(macd_line, 4),
            "macd_signal": round(signal_line, 4),
            "macd_histogram": round(histogram, 4),
            "sma_20": round(sma_20, 2),
            "sma_50": round(sma_50, 2),
            "ema_12": round(ema_12, 2),
            "bollinger_upper": round(bb_upper, 2),
            "bollinger_lower": round(bb_lower, 2),
            "overall_signal": overall,
            "signals": signals,
            "data_points": len(hist),
            "source": "yahoo_nasdaq",
            "timestamp": datetime.now().isoformat(),
        }

    def _rsi(self, close: "pd.Series", period: int = 14) -> float:
        delta = close.diff()
        gain = delta.where(delta > 0, 0.0).rolling(window=period).mean()
        loss = (-delta.where(delta < 0, 0.0)).rolling(window=period).mean()
        rs = gain / loss
        rsi = 100 - (100 / (1 + rs))
        return float(rsi.iloc[-1])

    def _macd(
        self, close: "pd.Series", fast: int = 12, slow: int = 26, signal: int = 9
    ) -> tuple:
        ema_fast = close.ewm(span=fast, adjust=False).mean()
        ema_slow = close.ewm(span=slow, adjust=False).mean()
        macd_line = ema_fast - ema_slow
        signal_line = macd_line.ewm(span=signal, adjust=False).mean()
        histogram = macd_line - signal_line
        return (
            float(macd_line.iloc[-1]),
            float(signal_line.iloc[-1]),
            float(histogram.iloc[-1]),
        )

    def _mock_analysis(self, ticker: str) -> Dict[str, Any]:
        import random
        random.seed(hash(ticker) % 1000)
        return {
            "ticker": ticker,
            "current_price": 150.0,
            "rsi": round(random.uniform(30, 70), 2),
            "macd": round(random.uniform(-1, 1), 4),
            "macd_signal": round(random.uniform(-1, 1), 4),
            "macd_histogram": round(random.uniform(-0.5, 0.5), 4),
            "sma_20": 148.5,
            "sma_50": 145.0,
            "ema_12": 149.2,
            "bollinger_upper": 155.0,
            "bollinger_lower": 142.0,
            "overall_signal": random.choice(["AL", "TUT", "SAT"]),
            "signals": ["Mock analiz - gercek veri icin internet baglantisi gerekli"],
            "data_points": 120,
            "source": "mock",
            "timestamp": datetime.now().isoformat(),
        }

    def format_for_tweet(self, analysis: Dict[str, Any]) -> str:
        """Analizi tweet metnine cevirir."""
        lines = []
        lines.append(f"TEKNIK ANALIZ: ${analysis.get('ticker', '-')}")
        lines.append(f"Fiyat: ${analysis.get('current_price', 0):,.2f}")
        lines.append(f"RSI: {analysis.get('rsi', 0)}")
        lines.append(f"MACD: {analysis.get('macd', 0)}")
        lines.append(f"20G Ort: ${analysis.get('sma_20', 0):,.2f}")
        lines.append(f"Sinyal: {analysis.get('overall_signal', '-')}")
        for s in analysis.get("signals", [])[:3]:
            lines.append(f"  - {s}")
        return "\n".join(lines)

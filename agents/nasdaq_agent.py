"""
NASDAQ Ajani - Canli Borsa Verisi (API Anahtari Gerekmez)

Ucretsiz kaynaklar:
1. Stooq.com  - Gercek zamanli CSV verisi (API anahtari gerekmez)
2. Yahoo Finance (yfinance) - 15 dakika gecikmeli (API anahtari gerekmez)
3. Nasdaq.com - Yaklasik 1 dakika gecikmeli (API anahtari gerekmez)

Her kaynak basarisiz olursa bir sonrakine gecer.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, Optional

import logging

from .base_agent import AnalysisResult, BaseAgent
import config as cfg

logger = logging.getLogger(__name__)

try:
    import requests
    HAS_REQUESTS = True
except ImportError:
    HAS_REQUESTS = False

try:
    import yfinance as yf
    HAS_YFINANCE = True
except ImportError:
    HAS_YFINANCE = False


class NasdaqAgent(BaseAgent):
    """NASDAQ piyasasini analiz eden ajan - ucretsiz canli veri kaynaklari."""

    def __init__(self, use_mock_data: bool = True):
        super().__init__("NASDAQ Ajani", use_mock_data=use_mock_data)

    def _execute(self, context: Optional[Dict[str, Any]] = None) -> AnalysisResult:
        symbols = cfg.NASDAQ_SYMBOLS
        market_data: Dict[str, Any] = {}

        if self.use_mock_data:
            market_data = self._mock_market_data(symbols)
        else:
            market_data = self._fetch_free_realtime(symbols)

        # Ozet metni hazirla
        lines = []
        for sym, info in market_data.items():
            change = info.get("change_percent", 0)
            arrow = "▲" if change >= 0 else "▼"
            lines.append(
                f"{sym}: {info.get('price', 0):,.2f} {arrow} %{change:+.2f}"
            )
        summary = "NASDAQ Ozeti: " + " | ".join(lines)

        return AnalysisResult(
            agent_name=self.name,
            timestamp=datetime.now(),
            data={"market": market_data, "symbols": list(symbols.keys())},
            summary=summary,
            confidence=0.90 if market_data else 0.30,
            metadata={
                "source": "mock" if self.use_mock_data else "stooq/yahoo/nasdaq",
                "data_count": len(market_data),
            },
        )

    # ==================================================================
    # UCRETSIZ CANLI VERI KAYNAKLARI
    # ==================================================================

    def _fetch_free_realtime(self, symbols: Dict[str, str]) -> Dict[str, Any]:
        """
        Uc kaynak denemesi:
        1. Stooq (gercek zamanli)
        2. Yahoo Finance (15 dk)
        3. Nasdaq.com (1 dk)
        Basarisiz olan bir sonrakine gecer.
        """
        data = self._fetch_stooq(symbols)
        if data:
            logger.info("Veri Stooq'dan alindi (%d sembol).", len(data))
            return data

        data = self._fetch_yahoo(symbols)
        if data:
            logger.info("Veri Yahoo Finance'ten alindi (%d sembol).", len(data))
            return data

        data = self._fetch_nasdaq_com(symbols)
        if data:
            logger.info("Veri Nasdaq.com'dan alindi (%d sembol).", len(data))
            return data

        logger.warning("Tum ucretsiz kaynaklar basarisiz, mock veriye donuluyor.")
        return self._mock_market_data(symbols)

    # ------------------------------------------------------------------
    # KAYNAK 1: STOOQ.COM (Gercek zamanli, CSV, API anahtari YOK)
    # ------------------------------------------------------------------
    def _fetch_stooq(self, symbols: Dict[str, str]) -> Dict[str, Any]:
        if not HAS_REQUESTS:
            return {}

        # Stooq sembol donusumu: AAPL -> aapl.us, ^NDX -> ^ndx
        stooq_map = {}
        for key, ticker in symbols.items():
            if ticker.startswith("^"):
                stooq_map[key] = ticker.lower()
            else:
                stooq_map[key] = ticker.lower() + ".us"

        try:
            # Tek istekte tum sembolleri al (virgulle ayrilmis)
            stooq_tickers = ",".join(stooq_map.values())
            url = f"https://stooq.com/q/l/?s={stooq_tickers}&f=sd2t2ohlcv&h&e=csv"
            headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
            resp = requests.get(url, headers=headers, timeout=15)
            resp.raise_for_status()
        except Exception as exc:  # noqa: BLE001
            logger.error("Stooq hatasi: %s", exc)
            return {}

        data: Dict[str, Any] = {}
        lines = resp.text.strip().splitlines()
        # Ilk satir baslik: Symbol,Date,Time,Open,High,Low,Close,Volume
        for line in lines[1:]:
            parts = line.split(",")
            if len(parts) < 8:
                continue
            symbol_raw, date, time, o, h, l, close, vol = parts[:8]
            try:
                price = float(close)
                open_price = float(o)
            except ValueError:
                continue

            change_pct = 0.0
            if open_price > 0:
                change_pct = ((price - open_price) / open_price) * 100

            # Ticker'i orijinal formata cevir
            for key, stooq_sym in stooq_map.items():
                if stooq_sym == symbol_raw.lower().strip():
                    data[key] = {
                        "ticker": symbols[key],
                        "price": round(price, 2),
                        "change_percent": round(change_pct, 2),
                        "volume": int(float(vol)) if vol.isdigit() else 0,
                        "currency": "USD",
                        "source": "stooq",
                        "date": date.strip(),
                        "time": time.strip(),
                    }
                    break

        return data

    # ------------------------------------------------------------------
    # KAYNAK 2: YAHOO FINANCE (15 dk gecikme, API anahtari YOK)
    # ------------------------------------------------------------------
    def _fetch_yahoo(self, symbols: Dict[str, str]) -> Dict[str, Any]:
        if not HAS_YFINANCE:
            return {}

        data = {}
        for key, ticker in symbols.items():
            try:
                tk = yf.Ticker(ticker)
                hist = tk.history(period="1d", interval="1m")
                if hist.empty:
                    continue
                last = hist.iloc[-1]
                prev = hist.iloc[0]
                change_pct = ((last["Close"] - prev["Close"]) / prev["Close"]) * 100
                data[key] = {
                    "ticker": ticker,
                    "price": round(float(last["Close"]), 2),
                    "change_percent": round(change_pct, 2),
                    "volume": int(last["Volume"]),
                    "currency": "USD",
                    "source": "yahoo",
                }
            except Exception as exc:  # noqa: BLE001
                logger.debug("Yahoo %s hatasi: %s", ticker, exc)

        return data

    # ------------------------------------------------------------------
    # KAYNAK 3: NASDAQ.COM (Yaklasik 1 dk, API anahtari YOK)
    # ------------------------------------------------------------------
    def _fetch_nasdaq_com(self, symbols: Dict[str, str]) -> Dict[str, Any]:
        if not HAS_REQUESTS:
            return {}

        data = {}
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                          "AppleWebKit/537.36 (KHTML, like Gecko) "
                          "Chrome/120.0 Safari/537.36",
            "Accept": "application/json",
        }

        for key, ticker in symbols.items():
            if ticker.startswith("^"):
                continue  # Endeksler nasdaq.com quote API'de yok

            try:
                url = f"https://api.nasdaq.com/api/quote/{ticker}/info?assetclass=stocks"
                resp = requests.get(url, headers=headers, timeout=10)
                if resp.status_code != 200:
                    continue
                js = resp.json()
                info = js.get("data", {}).get("primaryData", {})
                if not info:
                    continue

                price = float(info.get("lastSalePrice", "0").replace("$", "").replace(",", ""))
                prev_close = float(info.get("previousClose", "0").replace("$", "").replace(",", ""))
                change_pct = 0.0
                if prev_close > 0:
                    change_pct = ((price - prev_close) / prev_close) * 100

                data[key] = {
                    "ticker": ticker,
                    "price": round(price, 2),
                    "change_percent": round(change_pct, 2),
                    "volume": int(info.get("totalTrades", "0").replace(",", "")) if info.get("totalTrades") else 0,
                    "currency": "USD",
                    "source": "nasdaq.com",
                }
            except Exception as exc:  # noqa: BLE001
                logger.debug("Nasdaq.com %s hatasi: %s", ticker, exc)

        return data

    # ------------------------------------------------------------------
    # MOCK VERI (Offline / tum kaynaklar basarisizsa)
    # ------------------------------------------------------------------
    def _mock_market_data(self, symbols: Dict[str, str]) -> Dict[str, Any]:
        import random

        random.seed(datetime.now().day)
        data = {}
        for key, ticker in symbols.items():
            base = {"^NDX": 16500, "^IXIC": 14200, "QQQ": 380}.get(ticker, 150)
            price = round(base * (1 + random.uniform(-0.03, 0.03)), 2)
            change = round(random.uniform(-2.5, 2.5), 2)
            volume = random.randint(50_000_000, 500_000_000)
            data[key] = {
                "ticker": ticker,
                "price": price,
                "change_percent": change,
                "volume": volume,
                "currency": "USD",
                "source": "mock",
            }
        return data
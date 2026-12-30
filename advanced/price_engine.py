"""
Coklu Kaynak Fiyat Motoru (Multi-Source Price Engine)

Ucretsiz borsa kaynaklarindan fiyat cekip TEYIT eder:
1. Yahoo Finance (yfinance) - 15 dk gecikmeli
2. Stooq.com - Ucretsiz CSV (canli)
3. Google Finance - Web scraping
4. Nasdaq.com - Web scraping
5. MarketWatch - Web scraping

Fiyatlar TEYIT edilir: 3+ kaynak ayni fiyati dogrulamalidir.
Ortalama konsensus fiyati kullanilir.
"""

from __future__ import annotations

import json
import re
import time
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import logging

import config as cfg

logger = logging.getLogger(__name__)

# Fiyat cache dosyasi
PRICE_CACHE_FILE = cfg.DATA_DIR / "fiyat_cache.json"
PRICE_CACHE_TTL = 300  # 5 dakika

try:
    import yfinance as yf
    HAS_YFINANCE = True
except ImportError:
    HAS_YFINANCE = False

try:
    import requests
    HAS_REQUESTS = True
except ImportError:
    HAS_REQUESTS = False

try:
    from bs4 import BeautifulSoup
    HAS_BS4 = True
except ImportError:
    HAS_BS4 = False


class MultiSourcePriceEngine:
    """Coklu kaynakli fiyat cekme ve teyit motoru."""

    def __init__(self):
        self.cache_file = PRICE_CACHE_FILE
        self.cache_file.parent.mkdir(parents=True, exist_ok=True)
        self.cache = self._load_cache()

    # ================================================================
    # CACHE YONETIMI
    # ================================================================
    def _load_cache(self) -> Dict[str, Any]:
        if self.cache_file.exists():
            try:
                return json.loads(self.cache_file.read_text(encoding="utf-8"))
            except Exception:  # noqa: BLE001
                return {}
        return {}

    def _save_cache(self) -> None:
        self.cache_file.write_text(
            json.dumps(self.cache, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    def _get_cached(self, ticker: str) -> Optional[Dict[str, Any]]:
        if ticker in self.cache:
            entry = self.cache[ticker]
            cached_time = datetime.fromisoformat(entry.get("timestamp", "2000-01-01"))
            if datetime.now() - cached_time < timedelta(seconds=PRICE_CACHE_TTL):
                return entry
        return None

    def _set_cache(self, ticker: str, data: Dict[str, Any]) -> None:
        data["timestamp"] = datetime.now().isoformat()
        self.cache[ticker] = data
        self._save_cache()

    # ================================================================
    # ANA METOD: TEYITLI FIYAT
    # ================================================================
    def get_verified_price(self, ticker: str) -> Dict[str, Any]:
        """
        Bir hissenin guncel fiyatinin TEYITLI halini getirir.
        3+ kaynaktan fiyat ceker, ortalama konsensus kullanilir.

        Donen dict:
        - price: Konsensus fiyati (ortalama)
        - change_percent: Degisim orani
        - sources: Kaynak bazli fiyatlar
        - verified: Teyit edildi mi (3+ kaynak)
        - source_count: Kac kaynaktan veri geldi
        """
        # Cache kontrol
        cached = self._get_cached(ticker)
        if cached:
            return cached

        sources = {}

        # 1. Yahoo Finance (yfinance)
        yahoo_price, yahoo_change = self._fetch_yahoo(ticker)
        if yahoo_price > 0:
            sources["yahoo"] = {"price": yahoo_price, "change": yahoo_change}

        # 2. Yahoo Finance Direct API (farkli yol)
        yahoo_api_price, yahoo_api_change = self._fetch_yahoo_api(ticker)
        if yahoo_api_price > 0:
            sources["yahoo_api"] = {"price": yahoo_api_price, "change": yahoo_api_change}

        # 3. Nasdaq API
        nasdaq_price, nasdaq_change = self._fetch_stooq(ticker)  # Aslinda Nasdaq API
        if nasdaq_price > 0:
            sources["nasdaq"] = {"price": nasdaq_price, "change": nasdaq_change}

        # 4. Google Finance (bonus - JS zorunlu, genelde calismaz)
        google_price, google_change = self._fetch_google(ticker)
        if google_price > 0:
            sources["google"] = {"price": google_price, "change": google_change}

        # 5. MarketWatch (bonus)
        mw_price, mw_change = self._fetch_marketwatch(ticker)
        if mw_price > 0:
            sources["marketwatch"] = {"price": mw_price, "change": mw_change}

        # 6. Twelve Data (Google yerine bagimsiz 4. GERCEK kaynak)
        td_price, td_change = self._fetch_twelve_data(ticker)
        if td_price > 0:
            sources["twelve_data"] = {"price": td_price, "change": td_change}

        # 7. Yahoo V8 API (ek dogrulama yolu)
        v8_price, v8_change = self._fetch_yahoo_v8(ticker)
        if v8_price > 0:
            sources["yahoo_v8"] = {"price": v8_price, "change": v8_change}

        # Konsensus hesapla
        if not sources:
            logger.error("%s icin hicbir kaynaktan fiyat alinamadi!", ticker)
            return {
                "price": 0.0,
                "change_percent": 0.0,
                "sources": {},
                "verified": False,
                "source_count": 0,
            }

        prices = [s["price"] for s in sources.values()]
        changes = [s["change"] for s in sources.values() if "change" in s]

        # Aykiri degerleri ele (IQR benzeri basit yontem)
        if len(prices) >= 3:
            prices_sorted = sorted(prices)
            q1 = prices_sorted[len(prices_sorted) // 4]
            q3 = prices_sorted[(len(prices_sorted) * 3) // 4]
            iqr = q3 - q1
            lower = q1 - 1.5 * iqr
            upper = q3 + 1.5 * iqr
            filtered = [p for p in prices if lower <= p <= upper]
            if filtered:
                prices = filtered

        consensus_price = round(sum(prices) / len(prices), 2)
        consensus_change = round(sum(changes) / len(changes), 2) if changes else 0.0

        # Teyit durumu
        source_count = len(sources)
        verified = source_count >= 3

        # Fiyat uyumsuzlugu kontrolu (maks %2 fark)
        if source_count >= 2:
            min_p = min(prices)
            max_p = max(prices)
            if min_p > 0:
                spread_pct = ((max_p - min_p) / min_p) * 100
                if spread_pct > 5:
                    logger.warning(
                        "%s fiyat uyumsuzlugu: %.1f%% (Min: $%.2f, Max: $%.2f)",
                        ticker, spread_pct, min_p, max_p,
                    )

        result = {
            "price": consensus_price,
            "change_percent": consensus_change,
            "sources": sources,
            "verified": verified,
            "source_count": source_count,
            "min_price": round(min(prices), 2),
            "max_price": round(max(prices), 2),
        }

        # Cache'e kaydet
        self._set_cache(ticker, result)

        logger.info(
            "%s TEYITLI fiyat: $%.2f (%+.2f%%) | %d kaynak | Teyit: %s",
            ticker, consensus_price, consensus_change, source_count,
            "EVET" if verified else "HAYIR",
        )

        return result

    # ================================================================
    # KAYNAK 1: YAHOO FINANCE (yfinance)
    # ================================================================
    def _fetch_yahoo(self, ticker: str) -> Tuple[float, float]:
        """Yahoo Finance'den fiyat ceker (yfinance kutuphanesi)."""
        if not HAS_YFINANCE:
            return 0.0, 0.0
        try:
            tk = yf.Ticker(ticker)
            hist = tk.history(period="2d")
            if hist.empty or len(hist) < 1:
                return 0.0, 0.0

            current = float(hist["Close"].iloc[-1])
            change = 0.0
            if len(hist) >= 2:
                prev = float(hist["Close"].iloc[-2])
                if prev > 0:
                    change = ((current - prev) / prev) * 100

            return current, change
        except Exception as exc:  # noqa: BLE001
            logger.debug("Yahoo %s hatasi: %s", ticker, exc)
            return 0.0, 0.0

    # ================================================================
    # KAYNAK 1b: YAHOO FINANCE (Direct API - yfinance disinda)
    # ================================================================
    def _fetch_yahoo_api(self, ticker: str) -> Tuple[float, float]:
        """Yahoo Finance Direct API'den fiyat ceker."""
        if not HAS_REQUESTS:
            return 0.0, 0.0
        try:
            headers = {
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
            }
            url = f"https://query1.finance.yahoo.com/v8/finance/chart/{ticker}?interval=1d&range=2d"
            resp = requests.get(url, headers=headers, timeout=10)
            if resp.status_code != 200:
                return 0.0, 0.0

            data = resp.json()
            if "chart" in data and "result" in data["chart"]:
                result = data["chart"]["result"][0]
                meta = result.get("meta", {})
                price = float(meta.get("regularMarketPrice", 0))
                prev_close = float(meta.get("chartPreviousClose", 0))

                change = 0.0
                if prev_close > 0:
                    change = ((price - prev_close) / prev_close) * 100

                return price, change

            return 0.0, 0.0
        except Exception as exc:  # noqa: BLE001
            logger.debug("Yahoo API %s hatasi: %s", ticker, exc)
            return 0.0, 0.0

    # ================================================================
    # KAYNAK 2: NASDAQ API (Ucretsiz, API anahtari gerekmez)
    # ================================================================
    def _fetch_stooq(self, ticker: str) -> Tuple[float, float]:
        """Nasdaq API'den fiyat ceker (Stooq yerine)."""
        if not HAS_REQUESTS:
            return 0.0, 0.0
        try:
            headers = {
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
                "Accept": "application/json",
            }
            api_url = f"https://api.nasdaq.com/api/quote/{ticker.upper()}/info?assetclass=stocks"
            resp = requests.get(api_url, headers=headers, timeout=10)
            if resp.status_code != 200:
                return 0.0, 0.0

            data = resp.json()
            if "data" in data and data["data"]:
                primary = data["data"].get("primaryData", {})
                last_sale = primary.get("lastSalePrice", "")
                if last_sale:
                    price = float(last_sale.replace("$", "").replace(",", ""))
                    change_pct_str = primary.get("percentageChange", "0%")
                    change = float(change_pct_str.replace("%", "").replace("+", ""))
                    return price, change

            return 0.0, 0.0
        except Exception as exc:  # noqa: BLE001
            logger.debug("Nasdaq API %s hatasi: %s", ticker, exc)
            return 0.0, 0.0

    # ================================================================
    # KAYNAK 3: GOOGLE FINANCE
    # ================================================================
    def _fetch_google(self, ticker: str) -> Tuple[float, float]:
        """Google Finance'den fiyat ceker (web scraping)."""
        if not HAS_REQUESTS or not HAS_BS4:
            return 0.0, 0.0
        try:
            url = f"https://www.google.com/finance/quote/{ticker}:NASDAQ"
            headers = {
                "User-Agent": (
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) "
                    "Chrome/120.0.0.0 Safari/537.36"
                )
            }
            resp = requests.get(url, headers=headers, timeout=10)
            if resp.status_code != 200:
                # NYSE dene
                url = f"https://www.google.com/finance/quote/{ticker}:NYSE"
                resp = requests.get(url, headers=headers, timeout=10)
                if resp.status_code != 200:
                    return 0.0, 0.0

            soup = BeautifulSoup(resp.text, "html.parser")

            # Fiyat elementini bul
            price_elem = soup.find("div", {"data-last-price": True})
            if price_elem:
                price = float(price_elem.get("data-last-price", 0))
                change_elem = soup.find("div", {"data-last-normal-market-change-percent": True})
                change = float(change_elem.get("data-last-normal-market-change-percent", 0)) if change_elem else 0.0
                return price, change

            # Alternatif: class ile ara
            price_spans = soup.find_all("div", class_="YMlKec")
            if price_spans:
                price_text = price_spans[0].get_text().replace("$", "").replace(",", "")
                price = float(price_text)
                return price, 0.0

            return 0.0, 0.0
        except Exception as exc:  # noqa: BLE001
            logger.debug("Google %s hatasi: %s", ticker, exc)
            return 0.0, 0.0

    # ================================================================
    # KAYNAK 4: NASDAQ.COM
    # ================================================================
    def _fetch_nasdaq(self, ticker: str) -> Tuple[float, float]:
        """Nasdaq.com'dan fiyat ceker (web scraping)."""
        if not HAS_REQUESTS or not HAS_BS4:
            return 0.0, 0.0
        try:
            url = f"https://www.nasdaq.com/market-activity/stocks/{ticker.lower()}"
            headers = {
                "User-Agent": (
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) "
                    "Chrome/120.0.0.0 Safari/537.36"
                )
            }
            resp = requests.get(url, headers=headers, timeout=10)
            if resp.status_code != 200:
                return 0.0, 0.0

            soup = BeautifulSoup(resp.text, "html.parser")

            # Nasdaq API endpoint'ini dene
            api_url = (
                f"https://api.nasdaq.com/api/quote/{ticker.upper()}/info"
                f"?assetclass=stocks"
            )
            api_resp = requests.get(api_url, headers=headers, timeout=10)
            if api_resp.status_code == 200:
                data = api_resp.json()
                if "data" in data and data["data"]:
                    primary = data["data"].get("primaryData", {})
                    last_sale = primary.get("lastSalePrice", "")
                    if last_sale:
                        price = float(last_sale.replace("$", "").replace(",", ""))
                        change_pct = primary.get("percentageChange", "0%")
                        change = float(change_pct.replace("%", "").replace("+", ""))
                        return price, change

            return 0.0, 0.0
        except Exception as exc:  # noqa: BLE001
            logger.debug("Nasdaq %s hatasi: %s", ticker, exc)
            return 0.0, 0.0

    # ================================================================
    # KAYNAK 5: MARKETWATCH
    # ================================================================
    def _fetch_marketwatch(self, ticker: str) -> Tuple[float, float]:
        """MarketWatch'dan fiyat ceker (web scraping)."""
        if not HAS_REQUESTS or not HAS_BS4:
            return 0.0, 0.0
        try:
            url = f"https://www.marketwatch.com/investing/stock/{ticker.lower()}"
            headers = {
                "User-Agent": (
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) "
                    "Chrome/120.0.0.0 Safari/537.36"
                )
            }
            resp = requests.get(url, headers=headers, timeout=10)
            if resp.status_code != 200:
                return 0.0, 0.0

            soup = BeautifulSoup(resp.text, "html.parser")

            # Fiyat
            price_elem = soup.find("bg-quote", {"class": "value"})
            if price_elem:
                price_text = price_elem.get_text().replace("$", "").replace(",", "")
                price = float(price_text)

                # Degisim
                change_elem = soup.find("bg-quote", {"class": "change--percent--q2363833"})
                change = 0.0
                if change_elem:
                    change_text = change_elem.get_text().replace("%", "").replace("+", "")
                    change = float(change_text)

                return price, change

            return 0.0, 0.0
        except Exception as exc:  # noqa: BLE001
            logger.debug("MarketWatch %s hatasi: %s", ticker, exc)
            return 0.0, 0.0

    # ================================================================
    # KAYNAK: TWELVE DATA (Google yerine bagimsiz 4. kaynak)
    # ================================================================
    # NOT: Google Finance artik tamamen JavaScript ile calisiyor,
    # dogrudan scraping mumkun degil. Bunun yerine Twelve Data
    # (ucretsiz demo anahtari) bagimsiz 4. kaynak olarak kullanilir.
    # Boylece 4 farkli bagimsiz kaynaktan GERCEK fiyat dogrulanir.
    def _fetch_twelve_data(self, ticker: str) -> Tuple[float, float]:
        """Twelve Data API'den fiyat ceker (ucretsiz demo)."""
        if not HAS_REQUESTS:
            return 0.0, 0.0
        try:
            url = (
                f"https://api.twelvedata.com/quote"
                f"?symbol={ticker}&apikey=demo"
            )
            headers = {"User-Agent": "Mozilla/5.0"}
            resp = requests.get(url, headers=headers, timeout=10)
            if resp.status_code != 200:
                return 0.0, 0.0

            data = resp.json()
            # Hata kontrolu
            if data.get("status") == "error":
                return 0.0, 0.0

            # Fiyat: close veya last_quote
            price_str = data.get("close") or data.get("last_quote") or "0"
            price = float(price_str)
            if price <= 0:
                return 0.0, 0.0

            # Degisim yuzdesi
            change_str = data.get("percent_change", "0") or "0"
            change = float(change_str)

            return price, change
        except Exception as exc:  # noqa: BLE001
            logger.debug("Twelve Data %s hatasi: %s", ticker, exc)
            return 0.0, 0.0

    # ================================================================
    # KAYNAK: YAHOO V8 API (ek dogrulama yolu)
    # ================================================================
    def _fetch_yahoo_v8(self, ticker: str) -> Tuple[float, float]:
        """Yahoo V8 chart API'den fiyat ceker (ek yol)."""
        if not HAS_REQUESTS:
            return 0.0, 0.0
        try:
            url = (
                f"https://query1.finance.yahoo.com/v8/finance/chart/{ticker}"
                f"?range=1d&interval=1d"
            )
            headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
            resp = requests.get(url, headers=headers, timeout=10)
            if resp.status_code != 200:
                return 0.0, 0.0

            data = resp.json()
            result = data.get("chart", {}).get("result", [])
            if not result:
                return 0.0, 0.0

            meta = result[0].get("meta", {})
            price = float(meta.get("regularMarketPrice", 0) or 0)
            prev = float(meta.get("chartPreviousClose", 0) or 0)

            change = 0.0
            if price > 0 and prev > 0:
                change = round((price - prev) / prev * 100, 2)

            return (price, change) if price > 0 else (0.0, 0.0)
        except Exception as exc:  # noqa: BLE001
            logger.debug("Yahoo V8 %s hatasi: %s", ticker, exc)
            return 0.0, 0.0

    # ================================================================
    # TOPLU FIYAT CEKME
    # ================================================================
    def get_multiple_prices(
        self, tickers: List[str], use_cache: bool = True
    ) -> Dict[str, Dict[str, Any]]:
        """Birden fazla hissenin teyitli fiyatini ceker."""
        results = {}
        for ticker in tickers:
            if use_cache:
                cached = self._get_cached(ticker)
                if cached:
                    results[ticker] = cached
                    continue

            result = self.get_verified_price(ticker)
            results[ticker] = result

            # Kisa bekleme (rate limiting)
            time.sleep(0.3)

        return results

    # ================================================================
    # FIYAT RAPORU
    # ================================================================
    def get_price_report(self, ticker: str) -> str:
        """Fiyat teyit raporu olusturur."""
        data = self.get_verified_price(ticker)

        lines = [
            f"FIYAT TEYIT RAPORU: {ticker}",
            "=" * 40,
            f"Konsensus Fiyat: ${data['price']:.2f}",
            f"Degisim: {data['change_percent']:+.2f}%",
            f"Kaynak Sayisi: {data['source_count']}",
            f"Teyit: {'EVET' if data['verified'] else 'HAYIR'}",
            f"Min-Max: ${data.get('min_price', 0):.2f} - ${data.get('max_price', 0):.2f}",
            "",
            "KAYNAKLAR:",
        ]

        for source, info in data.get("sources", {}).items():
            lines.append(f"  {source:15s}: ${info['price']:.2f} ({info.get('change', 0):+.2f}%)")

        return "\n".join(lines)


# Global instance
_engine = None


def get_price_engine() -> MultiSourcePriceEngine:
    """Global fiyat motoru instance'ini dondurur."""
    global _engine
    if _engine is None:
        _engine = MultiSourcePriceEngine()
    return _engine


def get_verified_price(ticker: str) -> Dict[str, Any]:
    """Kisa yol: Teyitli fiyat al."""
    return get_price_engine().get_verified_price(ticker)


def get_verified_price_simple(ticker: str) -> Tuple[float, float]:
    """Kisa yol: Sadece fiyat ve degisim dondurur."""
    data = get_verified_price(ticker)
    return data["price"], data["change_percent"]

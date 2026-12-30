"""
NASDAQ Tam Tarama Ajanı (NASDAQ Dividend Scanner)

NEDEN BU AJAN OLUSTURULDU?
---------------------------------
Onceki sistemde temettu hisseleri EL LE listesinden seciliyordu
(DIVIDEND_WATCHLIST) ve skorlama yukuksel getirili saglik hisselerini
one cikariyordu. Sonuc: her gun saglik sektorunden hisse geliyordu.

Bu ajan:
1. NASDAQ + NYSE'den genis bir hisse evrenini tarar
2. DUZENLI temettu odeyenleri (5+ yil kesintisiz) filtreler
3. SEKTOR DENGESI saglar - ayni sektor art arda secilmez
4. Getiri, dagitim orani, istikrar ve volatilite ile skorlar
5. Sonucu dosyaya kaydeder ki gelistirme dongusu ogrensin

API anahtari gerektirmez (yfinance + ucretsiz kaynaklar).
"""

from __future__ import annotations

import json
import random
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional

import logging

import config as cfg

logger = logging.getLogger(__name__)

try:
    import yfinance as yf
    HAS_YFINANCE = True
except ImportError:
    HAS_YFINANCE = False

# ================================================================
# TARAMA EVRENI (NASDAQ + NYSE - sektor dengeli)
# ================================================================
# Not: Onceki DIVIDEND_WATCHLIST'ten farkli olarak HER SEKTORDEN
# esit sayida aday var. Boylece saglik baskinligi kirilir.
SCAN_UNIVERSE: Dict[str, List[str]] = {
    "Saglik": [
        "JNJ", "PFE", "MRK", "ABBV", "BMY", "AMGN", "GILD",
        "UNH", "CVS", "CI", "HUM", "MDT", "SYK", "ZTS", "BSX",
    ],
    "Tuketici": [
        "PG", "KO", "PEP", "MO", "PM", "CL", "KMB", "GIS",
        "HSY", "MCD", "SYY", "KHC", "TGT", "WMT", "KR", "ADM",
    ],
    "Iletisim": [
        "VZ", "T", "CMCSA", "DIS", "WBD",
    ],
    "Enerji": [
        "XOM", "CVX", "COP", "PSX", "VLO", "MPC", "OKE", "WMB",
        "EPD", "ET", "SLB",
    ],
    "Finans": [
        "JPM", "BAC", "GS", "MS", "WFC", "USB", "PNC", "TFC",
        "BLK", "SCHW", "AXP", "C",
    ],
    "Sanayi": [
        "CAT", "DE", "HON", "GE", "LMT", "RTX", "UNP", "CSX",
        "NSC", "FDX", "UPS", "MMM", "EMR", "ITW", "SWK",
    ],
    "Kamu Hizmeti": [
        "NEE", "DUK", "SO", "D", "AEP", "EXC", "XEL", "WEC",
        "ES", "AWK", "ATO", "CMS", "PPL", "FE",
    ],
    "Gayrimenkul": [
        "O", "PLD", "AMT", "EQIX", "SPG", "PSA", "WELL",
        "DLR", "CCI", "IRM", "SBAC", "EXR", "VICI", "ADC",
    ],
    "Gida": [
        "ADM", "BG", "SJM", "CAG", "TSN", "HRL", "USFD",
        "PFGC", "CHEF", "LW",
    ],
    "Teknoloji": [
        "IBM", "CSCO", "TXN", "AVGO", "QCOM", "MRVL", "ADI",
        "MCHP", "NXPI", "ORCL", "HPQ", "XRX", "GLW",
    ],
    "Telekom": [
        "TMUS", "CHTR", "LUMN",
    ],
    "Malzeme": [
        "APD", "LIN", "SHW", "ECL", "FCX", "NEM", "NUE", "DOW",
    ],
}


class NasdaqDividendScanner:
    """NASDAQ + NYSE tam tarama - duzenli temettu odemecileri bulur."""

    def __init__(self):
        self.cache_file = cfg.DATA_DIR / "temettu_tarama.json"
        self.cache_file.parent.mkdir(parents=True, exist_ok=True)
        self._cache: Optional[Dict[str, Any]] = None

    # ------------------------------------------------------------------
    # ANA TARAMA
    # ------------------------------------------------------------------
    def scan(
        self,
        min_yield: float = 1.5,
        max_payout: float = 85,
        min_years: int = 5,
        use_cache: bool = True,
        cache_hours: int = 12,
    ) -> List[Dict[str, Any]]:
        """
        Tum evreni tarar, duzenli temettu odemecilerini dondurur.

        Donen liste elemanlari:
        - ticker, company, sector
        - dividend_yield, annual_dividend, payout_ratio
        - years_paid (kac yildir odeme yapiyor)
        - score (0-100)
        """
        if not HAS_YFINANCE:
            logger.warning("yfinance yok, tarama yapilamadi.")
            return []

        # Onceden taranmissa ve tazeyse kullan
        if use_cache and self._cache_is_fresh(cache_hours):
            cached = self._load_cache()
            if cached:
                logger.info(
                    "Temettu taramasi onbelleginden: %d hisse",
                    len(cached.get("results", [])),
                )
                return cached.get("results", [])

        results = []
        now = datetime.now()

        for sector, tickers in SCAN_UNIVERSE.items():
            for ticker in tickers:
                try:
                    data = self._analyze_ticker(
                        ticker, sector, min_yield, max_payout, min_years
                    )
                    if data:
                        results.append(data)
                except Exception as exc:  # noqa: BLE001
                    logger.debug("%s taranamadi: %s", ticker, exc)

        # Skora gore sirala
        results.sort(key=lambda x: x.get("score", 0), reverse=True)

        # Sonucu kaydet
        self._save_cache({
            "scanned_at": now.isoformat(),
            "count": len(results),
            "results": results,
        })

        logger.info(
            "NASDAQ tam tarama: %d duzenli temettu odemecisi bulundu",
            len(results),
        )
        return results

    def _analyze_ticker(
        self,
        ticker: str,
        sector: str,
        min_yield: float,
        max_payout: float,
        min_years: int,
    ) -> Optional[Dict[str, Any]]:
        """Tek hisseyi analiz eder - duzenli odemeci mi diye bakar."""
        try:
            tk = yf.Ticker(ticker)
            info = tk.info or {}

            # Temettu verileri
            annual_div = float(info.get("dividendRate", 0) or 0)
            if annual_div <= 0:
                return None  # Temettu odemiyor

            price = float(
                info.get("currentPrice")
                or info.get("regularMarketPrice")
                or 0
            )
            if price <= 0:
                return None

            # Getiri: yillik temettu / fiyat (Yahoo birimi guvenilmez)
            div_yield = (annual_div / price) * 100
            if div_yield < min_yield or div_yield > 25:
                return None

            # Dagitim orani
            payout = float(info.get("payoutRatio", 0) or 0)
            if 0 < payout <= 1:
                payout = payout * 100
            if payout <= 0 or payout > max_payout:
                return None

            # Duzenli odeme gecmisi
            years_paid = self._count_dividend_years(tk, min_years)
            if years_paid < min_years:
                return None

            # Skor
            score = self._score(
                div_yield=div_yield,
                payout=payout,
                years_paid=years_paid,
                price=price,
                ticker=ticker,
            )

            return {
                "ticker": ticker,
                "company": info.get("longName") or info.get("shortName") or ticker,
                "sector": sector,
                "price": round(price, 2),
                "dividend_yield": round(div_yield, 2),
                "annual_dividend": round(annual_div, 2),
                "payout_ratio": round(payout, 1),
                "years_paid": years_paid,
                "score": round(score, 1),
                "scanned_at": datetime.now().isoformat(),
            }

        except Exception as exc:  # noqa: BLE001
            logger.debug("%s analiz hatasi: %s", ticker, exc)
            return None

    def _count_dividend_years(self, tk, min_years: int) -> int:
        """Kac yildir kesintisiz temettu odendigini sayar."""
        try:
            divs = tk.dividends
            if divs is None or len(divs) == 0:
                return 0

            years = set()
            for idx in divs.index:
                years.add(idx.year)

            if not years:
                return 0

            # Kesintisiz yil sayisi (bugunden geriye dogru)
            current_year = datetime.now().year
            streak = 0
            for y in range(current_year, current_year - min_years - 5, -1):
                if y in years:
                    streak += 1
                else:
                    # Son yil henuz olmamis olabilir (odeme yapilmadi)
                    if y == current_year:
                        continue
                    break
            return streak

        except Exception:  # noqa: BLE001
            return 0

    def _score(
        self,
        div_yield: float,
        payout: float,
        years_paid: int,
        price: float,
        ticker: str,
    ) -> float:
        """0-100 arasi skor - dusuk risk ve duzenlilik oncelikli."""
        score = 40.0

        # Getiri (ideal: %2.5 - %6)
        if 2.5 <= div_yield <= 6.0:
            score += 22
        elif 1.5 <= div_yield < 2.5:
            score += 14
        elif 6.0 < div_yield <= 9.0:
            score += 10  # Yuksek ama riskli olabilir
        else:
            score += 4

        # Dagitim orani (ideal: %30 - %65)
        if 30 <= payout <= 65:
            score += 18
        elif 65 < payout <= 80:
            score += 8
        elif payout < 30:
            score += 10  # Cok guvenli ama dusuk getiri

        # Odeme gecmisi
        if years_paid >= 20:
            score += 20  # "Dividend Aristocrat"
        elif years_paid >= 10:
            score += 15
        elif years_paid >= 5:
            score += 10

        # Dusuk fiyat = erisilebilir (kucuk yatirimci icin)
        if price < 50:
            score += 4

        # Rastgele cesitlilik (her gun farkli secim)
        score += random.uniform(-3, 3)

        return max(0, min(100, score))

    # ------------------------------------------------------------------
    # SEKTOR DENGESI
    # ------------------------------------------------------------------
    def pick_diverse(
        self,
        results: List[Dict[str, Any]],
        last_sector: Optional[str] = None,
        last_tickers: Optional[List[str]] = None,
        top_n: int = 8,
    ) -> List[Dict[str, Any]]:
        """
        Sektor dengeli aday listesi olusturur.
        - Son kullanilan sektor harice
        - Son kullanilan hisseler harice
        - Her sektorden en fazla 1 aday
        """
        last_tickers = set(last_tickers or [])
        picked = []
        used_sectors = set()

        # Once en yuksek skorlulardan basla
        for r in results:
            if len(picked) >= top_n:
                break
            if r["ticker"] in last_tickers:
                continue
            if r["sector"] == last_sector:
                continue
            if r["sector"] in used_sectors:
                continue
            picked.append(r)
            used_sectors.add(r["sector"])

        # Hala yeterli yoksa kisitlari gevset
        if len(picked) < 3:
            for r in results:
                if len(picked) >= top_n:
                    break
                if r["ticker"] in last_tickers:
                    continue
                if r not in picked:
                    picked.append(r)

        return picked

    def get_last_sector(self) -> Optional[str]:
        """Son secilen sektor - tekrar ayni sektor secilmemesi icin."""
        data = self._load_cache()
        history_file = cfg.DATA_DIR / "sektor_gecmisi.json"
        if history_file.exists():
            try:
                hist = json.loads(history_file.read_text(encoding="utf-8"))
                if hist:
                    return hist[-1].get("sector")
            except Exception:  # noqa: BLE001
                return None
        return None

    def record_sector(self, sector: str) -> None:
        """Secilen sektorunu gecmise kaydeder."""
        history_file = cfg.DATA_DIR / "sektor_gecmisi.json"
        try:
            hist = []
            if history_file.exists():
                hist = json.loads(history_file.read_text(encoding="utf-8"))
            hist.append({
                "sector": sector,
                "date": datetime.now().strftime("%Y-%m-%d"),
            })
            # Son 60 kayit tut
            hist = hist[-60:]
            history_file.write_text(
                json.dumps(hist, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
        except Exception as exc:  # noqa: BLE001
            logger.debug("Sektor gecmisi kaydedilemedi: %s", exc)

    # ------------------------------------------------------------------
    # ONBELLEK
    # ------------------------------------------------------------------
    def _cache_is_fresh(self, hours: int) -> bool:
        if not self.cache_file.exists():
            return False
        try:
            data = json.loads(self.cache_file.read_text(encoding="utf-8"))
            scanned_at = datetime.fromisoformat(data.get("scanned_at", "2000-01-01"))
            return (datetime.now() - scanned_at) < timedelta(hours=hours)
        except Exception:  # noqa: BLE001
            return False

    def _load_cache(self) -> Dict[str, Any]:
        if self.cache_file.exists():
            try:
                return json.loads(self.cache_file.read_text(encoding="utf-8"))
            except Exception:  # noqa: BLE001
                return {}
        return {}

    def _save_cache(self, data: Dict[str, Any]) -> None:
        try:
            self.cache_file.write_text(
                json.dumps(data, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
        except Exception as exc:  # noqa: BLE001
            logger.debug("Tarama onbellegi kaydedilemedi: %s", exc)


# Global instance
_scanner: Optional[NasdaqDividendScanner] = None


def get_scanner() -> NasdaqDividendScanner:
    """Global tarayici instance'ini dondurur."""
    global _scanner
    if _scanner is None:
        _scanner = NasdaqDividendScanner()
    return _scanner

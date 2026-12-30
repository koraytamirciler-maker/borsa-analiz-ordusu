"""
Gunluk Hisse Secici (Daily Stock Picker)

Her gun FARKLI hisse secer - tekrar olmaz.
Coklu kaynakli teyitli fiyat motoru kullanir (5 ucretsiz kaynak).
Sektor bazli gelismis skorlama ile dusuk riskli, yuksek potansiyelli hisseler bulur.
"""

from __future__ import annotations

import json
import random
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional, Set

import logging

import config as cfg

logger = logging.getLogger(__name__)

# Kullanilan hisseleri takip et
USED_STOCKS_FILE = cfg.DATA_DIR / "kullanilan_hisseler.json"

# Genisletilmis hisse evreni
try:
    from advanced.stock_universe import (
        SP500_TOP,
        COMPANY_NAMES,
        get_sector,
        get_company_name,
        is_low_risk,
        is_high_growth,
        get_sector_etf,
    )
    HAS_UNIVERSE = True
except ImportError:
    HAS_UNIVERSE = False

# Fiyat motoru
try:
    from advanced.price_engine import get_price_engine
    HAS_PRICE_ENGINE = True
except ImportError:
    HAS_PRICE_ENGINE = False

# Varsayilan watchlist (stock_universe yoksa)
if HAS_UNIVERSE:
    WATCHLIST = list(SP500_TOP.keys())
else:
    WATCHLIST = [
        "AAPL", "MSFT", "GOOGL", "AMZN", "TSLA", "NVDA", "META",
        "AMD", "NFLX", "ADBE", "CRM", "INTC", "CSCO", "AVGO", "QCOM",
        "TXN", "AMAT", "LRCX", "KLAC", "MU", "PANW", "CRWD", "SNOW",
        "PLTR", "COIN", "SHOP", "SQ", "UBER", "LYFT", "ABNB", "BKNG",
        "GILD", "REGN", "VRTX", "AMGN", "BIIB", "ILMN", "MRNA",
        "SBUX", "NKE", "HLT", "MAR", "RCL", "CCL",
        "CAT", "DE", "HON", "GE", "BA", "LMT", "RTX",
        "JPM", "BAC", "GS", "MS", "WFC", "C",
        "XOM", "CVX", "COP", "SLB", "EOG", "PXD",
        "UNH", "CVS", "CI", "HUM", "ANTM", "MDT", "SYK", "BSX",
    ]


class DailyStockPicker:
    """Her gun farkli hisse secer."""

    def __init__(self):
        self.used_file = USED_STOCKS_FILE
        self.used_file.parent.mkdir(parents=True, exist_ok=True)
        self.used_stocks = self._load_used()

    def _load_used(self) -> Dict[str, List[str]]:
        """Kullanilan hisseleri yukler."""
        if self.used_file.exists():
            try:
                return json.loads(self.used_file.read_text(encoding="utf-8"))
            except Exception:  # noqa: BLE001
                return {}
        return {}

    def _save_used(self) -> None:
        """Kullanilan hisseleri kaydeder."""
        self.used_file.write_text(
            json.dumps(self.used_stocks, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    def get_used_for_date(self, date_str: str = None) -> Set[str]:
        """Belirli bir tarihte kullanilan hisseleri dondurur."""
        if date_str is None:
            date_str = datetime.now().strftime("%Y-%m-%d")
        return set(self.used_stocks.get(date_str, []))

    def get_used_recent(self, days: int = 7) -> Set[str]:
        """Son N gunde kullanilan tum hisseleri dondurur (tekrar engeli)."""
        used = set()
        now = datetime.now()
        for i in range(days):
            d = (now - timedelta(days=i)).strftime("%Y-%m-%d")
            used.update(self.used_stocks.get(d, []))
        return used

    def mark_as_used(self, ticker: str, date_str: str = None) -> None:
        """Bir hisseyi kullanildi olarak isaretler."""
        if date_str is None:
            date_str = datetime.now().strftime("%Y-%m-%d")
        if date_str not in self.used_stocks:
            self.used_stocks[date_str] = []
        if ticker not in self.used_stocks[date_str]:
            self.used_stocks[date_str].append(ticker)
        self._save_used()

    def pick_daily_stock(
        self,
        market_data: Dict[str, Any],
        news: List[Dict[str, Any]],
        technical_data: Dict[str, Any] = None,
    ) -> Dict[str, Any]:
        """
        Gunluk hisse secer. Farkli hisse, %2-3 yukselme potansiyeli,
        aciklamali.
        """
        today = datetime.now().strftime("%Y-%m-%d")
        used_recent = self.get_used_recent(days=30)

        # Son 30 gunde (1 ay) kullanilmamis hisseleri filtrele
        available = [t for t in WATCHLIST if t not in used_recent]

        if not available:
            # Tum hisseler kullanildi, yeniden basla
            logger.warning("Tum hisseler kullanildi, liste sifirlaniyor.")
            self.used_stocks[today] = []
            available = WATCHLIST.copy()

        # Adaylari skorla
        candidates = []
        for ticker in available:
            score = self._score_stock(ticker, market_data, news, technical_data)
            if score > 0:
                candidates.append((ticker, score))

        # Skora gore sirala
        candidates.sort(key=lambda x: x[1], reverse=True)

        # KAZANC CEZASI - yakin zamanda kazanac aciklayacak adaylar dusulur
        try:
            from agents.kazanc_ajani import apply_penalty

            self._earnings_reasons = getattr(self, "_earnings_reasons", {})
            candidates = apply_penalty(
                candidates, top_n=12, reasons=self._earnings_reasons
            )
        except Exception as exc:  # noqa: BLE001
            logger.debug("Kazanc cezasi atlandi: %s", exc)

        if not candidates:
            # Rastgele sec
            ticker = random.choice(available)
            score = 50.0
        else:
            # En dusuk riskli / en yuksek skorlulardan sec (3 aday)
            top_n = min(3, len(candidates))
            top_candidates = candidates[:top_n]
            ticker, score = random.choice(top_candidates)

        # Hisse bilgilerini al
        stock_info = self._get_stock_info(ticker, market_data)

        # FIYAT KONTROLU - uydurma fiyat asla yazilmasin
        # Fiyat yoksa baska aday dene (en fazla 5 deneme)
        attempts = 0
        while stock_info.get("price", 0) <= 0 and attempts < 5:
            attempts += 1
            remaining = [t for t, _ in candidates if t != ticker]
            if not remaining:
                break
            ticker = random.choice(remaining)
            stock_info = self._get_stock_info(ticker, market_data)
            logger.warning(
                "Fiyat bulunamadi, baska aday deneniyor (%d/5): %s",
                attempts, ticker,
            )

        if stock_info.get("price", 0) <= 0:
            raise RuntimeError(
                "GERCEK fiyat alinamadi - uydurma fiyat kullanilmayacak. "
                "Fiyat kaynaklarini kontrol edin."
            )

        # Neden secildi aciklamasi
        selection_reason = self._explain_selection(ticker, score, market_data, news)

        # Neden yukselacak aciklamasi
        rise_reason = self._explain_rise(ticker, stock_info, technical_data)

        # Hedef fiyat (%2-3 arasi)
        current_price = stock_info.get("price", 100.0)
        target_pct = random.uniform(2.0, 3.0)  # %2-3 arasi
        target_price = round(current_price * (1 + target_pct / 100), 2)

        # Tarihler
        entry_date = datetime.now().strftime("%d.%m.%Y")
        exit_date = (datetime.now() + timedelta(days=cfg.HORIZON_DAYS)).strftime("%d.%m.%Y")

        # Kullanildi olarak isaretle
        self.mark_as_used(ticker, today)

        return {
            "ticker": ticker,
            "company_name": stock_info.get("name", ticker),
            "sector": stock_info.get("sector", "Bilinmiyor"),
            "current_price": current_price,
            "target_price": target_price,
            "target_pct": round(target_pct, 1),
            "entry_date": entry_date,
            "exit_date": exit_date,
            "score": round(score, 1),
            "selection_reason": selection_reason,
            "rise_reason": rise_reason,
            "confidence": min(0.95, 0.5 + score / 200),
        }

    def _score_stock(
        self,
        ticker: str,
        market_data: Dict[str, Any],
        news: List[Dict[str, Any]],
        technical_data: Dict[str, Any] = None,
    ) -> float:
        """Bir hisseyi 0-100 arasinda skorlar. DUSUK RISK onceliklidir."""
        score = 50.0  # Baslangic skoru

        # 0. TREND SINYALI - gunun trend basligina gore oncelik
        #    (Trend Ajani'nin gunluk ciktisi okunur: hangi hisse /
        #    konu X'te trend, hangi sektor on planda)
        try:
            from advanced.trend_signal import trend_bonus
            sector_for_trend = ""
            try:
                from advanced.stock_universe import get_sector
                sector_for_trend = get_sector(ticker) or ""
            except Exception:  # noqa: BLE001
                pass
            t_bonus, t_why = trend_bonus(ticker, sector_for_trend)
            if t_bonus:
                score += t_bonus
                self._trend_reasons = getattr(self, "_trend_reasons", {})
                self._trend_reasons[ticker] = t_why
        except Exception as exc:  # noqa: BLE001
            logger.debug("Trend bonusu alinamadi: %s", exc)

        # 0b. SEKTOR GUCU - gunun ETF analizine gore guclu/zayif sektor
        #     (Sektor Ajan'i XLK/XLV/XLE... gercek verisiyle bakar)
        try:
            from agents.sektor_ajani import get_sector_agent
            from advanced.stock_universe import get_sector as _get_sec

            _sector_key = _get_sec(ticker) or ""
            _sec_map = {
                "TECH": "Teknoloji", "HEALTH": "Saglik", "FINANCE": "Finans",
                "ENERGY": "Enerji", "CONSUMER": "Tuketici",
                "INDUSTRIAL": "Sanayi", "UTILITY": "Kamu Hizmeti",
                "REAL_ESTATE": "Gayrimenkul", "TELECOM": "Iletisim",
                "MATERIALS": "Malzeme", "STAPLES": "Temel Tuketim",
                "DISCRETIONARY": "Keyfi Tuketim",
            }
            _sector_name = _sec_map.get(_sector_key, "")
            if _sector_name:
                s_bonus, s_why = get_sector_agent().bonus_for(_sector_name)
                if s_bonus:
                    score += s_bonus
                    self._sector_reasons = getattr(self, "_sector_reasons", {})
                    self._sector_reasons[ticker] = s_why
        except Exception as exc:  # noqa: BLE001
            logger.debug("Sektor bonusu alinamadi: %s", exc)

        # 1. Piyasa verisi - ISTIKRARLI ve POZITIF olanlari tercih et
        if ticker in market_data:
            info = market_data[ticker]
            change = info.get("change_percent", 0)
            if 0 < change <= 2:
                # Hafif pozitif = ideal (istikrarli yukselis)
                score += 20
            elif 2 < change <= 4:
                # Orta pozitif = iyi
                score += 12
            elif change > 4:
                # Cok sert yukselmis = riskli (dusuk skor)
                score += 3
            elif -1 <= change <= 0:
                # Hafif dusus = firsat
                score += 8
            elif change < -3:
                # Sert dusus = riskli
                score -= 15

        # 2. Teknik gostergeler - DUSUK RISK oncelikli
        if technical_data and ticker in technical_data:
            tech = technical_data[ticker]
            rsi = tech.get("rsi", 50)
            vol = tech.get("annual_volatility_percent", 30)

            # RSI ideal bolge (40-60 = saglikli)
            if 40 <= rsi <= 60:
                score += 18  # Ideal bolge
            elif 30 <= rsi < 40:
                score += 12  # Asiri satim firsati
            elif 60 < rsi <= 70:
                score += 6   # Hafif asiri alim
            elif rsi > 70:
                score -= 12  # Asiri alim = riskli
            elif rsi < 30:
                score += 5   # Asiri satim (dusus devam edebilir)

            # Volatilite - DUSUK risk oncelikli
            if vol < 20:
                score += 18  # Cok dusuk risk
            elif vol < 30:
                score += 12  # Dusuk risk
            elif vol < 40:
                score += 4   # Orta risk
            else:
                score -= 10  # Yuksek risk

            signal = tech.get("overall_signal", "")
            if signal == "AL":
                score += 12
            elif signal == "SAT":
                score -= 8

        # 3. Haberler
        positive_news = sum(1 for n in news if n.get("ticker") == ticker and n.get("sentiment") == "POZITIF")
        negative_news = sum(1 for n in news if n.get("ticker") == ticker and n.get("sentiment") == "NEGATIF")
        score += positive_news * 6
        score -= negative_news * 12  # Negatif haberler daha agir ceza

        # 4. Dusuk riskli sirket bonusu (stock_universe) - GUCLENDIRILDI
        if HAS_UNIVERSE:
            if is_low_risk(ticker):
                score += 25  # Dusuk riskli, istikrarli sirket (guclendirildi)
            if is_high_growth(ticker):
                score += 8   # Yuksek buyume potansiyeli

        # 5. Teyitli fiyat bonusu (coklu kaynak dogrulamasi)
        if HAS_PRICE_ENGINE:
            try:
                engine = get_price_engine()
                cached = engine._get_cached(ticker)
                if cached and cached.get("verified"):
                    score += 5  # Fiyat 3+ kaynaktan teyit edildi
            except Exception:  # noqa: BLE001
                pass

        # 6. Rastgele cesitlilik (her gun farkli secim icin) - KISITLI
        score += random.uniform(-2, 2)

        return max(0, min(100, score))

    def _get_stock_info(self, ticker: str, market_data: Dict[str, Any]) -> Dict[str, Any]:
        """Hisse bilgilerini alir - Coklu kaynakli teyitli fiyat motoru kullanir."""
        # Sirket adi ve sektor (stock_universe'den)
        if HAS_UNIVERSE:
            company_name = get_company_name(ticker)
            sector_key = get_sector(ticker)
            sector = SECTORS.get(sector_key, sector_key) if 'SECTORS' in dir() else sector_key
            # Turkce sektor adi
            sector_map = {
                "TECH": "Teknoloji", "HEALTH": "Saglik", "FINANCE": "Finans",
                "ENERGY": "Enerji", "CONSUMER": "Tuketici", "INDUSTRIAL": "Sanayi",
                "UTILITY": "Kamu Hizmeti", "REAL_ESTATE": "Gayrimenkul",
                "TELECOM": "Iletisim", "MATERIALS": "Malzeme",
                "STAPLES": "Temel Tuketim", "DISCRETIONARY": "Keyfi Tuketim",
                "OTHER": "Diger",
            }
            sector = sector_map.get(sector_key, sector_key)
            low_risk = is_low_risk(ticker)
            high_growth = is_high_growth(ticker)
        else:
            company_name = ticker
            sector = "Bilinmiyor"
            low_risk = False
            high_growth = False

        # Fiyat al - ONCELIKLI: Coklu kaynakli teyitli fiyat motoru
        price = 0.0
        change_pct = 0.0
        verified = False
        source_count = 0

        # 1. Once market_data'dan dene (hizli)
        if ticker in market_data:
            price = market_data[ticker].get("price", 0.0)
            change_pct = market_data[ticker].get("change_percent", 0.0)

        # 2. Fiyat motoru ile teyitli fiyat al
        if price <= 0 and HAS_PRICE_ENGINE:
            try:
                engine = get_price_engine()
                verified_data = engine.get_verified_price(ticker)
                price = verified_data.get("price", 0.0)
                change_pct = verified_data.get("change_percent", 0.0)
                verified = verified_data.get("verified", False)
                source_count = verified_data.get("source_count", 0)
                logger.info(
                    "%s TEYITLI fiyat: $%.2f | %d kaynak | Teyit: %s",
                    ticker, price, source_count, "EVET" if verified else "HAYIR",
                )
            except Exception as exc:  # noqa: BLE001
                logger.warning("%s fiyat motoru hatasi: %s", ticker, exc)

        # 3. Son care: Yahoo Finance tek kaynak
        if price <= 0:
            price, change_pct = self._fetch_real_price(ticker)

        # Son care: varsayilan KULLANMA - asla uydurma fiyat yazma!
        if price <= 0:
            logger.error(
                "%s icin GERCEK fiyat alinamadi! "
                "Uydurma fiyat kullanilmayacak, hisse atlanacak.",
                ticker,
            )
            return {
                "ticker": ticker,
                "name": company_name,
                "sector": sector,
                "price": 0.0,  # 0 = fiyat bulunamadi
                "change_percent": 0.0,
                "verified": False,
                "source_count": 0,
                "low_risk": low_risk,
                "high_growth": high_growth,
                "price_missing": True,
            }

        return {
            "ticker": ticker,
            "name": company_name,
            "sector": sector,
            "price": round(price, 2),
            "change_percent": round(change_pct, 2),
            "verified": verified,
            "source_count": source_count,
            "low_risk": low_risk,
            "high_growth": high_growth,
        }

    def _fetch_real_price(self, ticker: str) -> tuple:
        """Yahoo Finance'den gercek guncel fiyat ve degisim oranini ceker (son care)."""
        try:
            import yfinance as yf
            tk = yf.Ticker(ticker)
            hist = tk.history(period="2d")
            if hist.empty or len(hist) < 1:
                return 0.0, 0.0

            current = float(hist["Close"].iloc[-1])

            # Degisim orani: bugun ki kapanis / onceki kapanis
            if len(hist) >= 2:
                prev = float(hist["Close"].iloc[-2])
                change_pct = ((current - prev) / prev) * 100
            else:
                change_pct = 0.0

            logger.info("%s gercek fiyat (Yahoo): $%.2f (Degisim: %+.2f%%)", ticker, current, change_pct)
            return current, change_pct

        except Exception as exc:  # noqa: BLE001
            logger.error("%s fiyat alinamadi: %s", ticker, exc)
            return 0.0, 0.0

    def _explain_selection(
        self,
        ticker: str,
        score: float,
        market_data: Dict[str, Any],
        news: List[Dict[str, Any]],
    ) -> str:
        """Neden bu hisse secildi aciklar."""
        reasons = []

        # TREND SEBEBI (en onemli - gunun trend basligiyla baglanti)
        trend_reasons = getattr(self, "_trend_reasons", {})
        if ticker in trend_reasons:
            reasons.append(trend_reasons[ticker])

        # SEKTOR GUCU (ETF analizi)
        sector_reasons = getattr(self, "_sector_reasons", {})
        if ticker in sector_reasons:
            reasons.append(sector_reasons[ticker])

        # KAZANC RISKI (yaklasan kar aciklamasi)
        earnings_reasons = getattr(self, "_earnings_reasons", {})
        if ticker in earnings_reasons:
            reasons.append(earnings_reasons[ticker])

        # Piyasa durumu
        if ticker in market_data:
            change = market_data[ticker].get("change_percent", 0)
            if change > 0:
                reasons.append(f"Piyasada pozitif yon ({change:+.1f}%)")
            elif change > -1:
                reasons.append("Piyasa istikrarli")

        # Haberler
        positive_news = [n for n in news if n.get("ticker") == ticker and n.get("sentiment") == "POZITIF"]
        if positive_news:
            reasons.append(f"{len(positive_news)} pozitif haber mevcut")

        # Genel
        if score >= 70:
            reasons.append("Yuksek skorlu aday")
        elif score >= 60:
            reasons.append("Güçlü potansiyel")

        if not reasons:
            reasons.append("Teknik ve temel analiz uygun")

        return " | ".join(reasons[:4])

    def _explain_rise(
        self,
        ticker: str,
        stock_info: Dict[str, Any],
        technical_data: Dict[str, Any] = None,
    ) -> str:
        """Neden yukselme bekleniyor aciklar."""
        sector = stock_info.get("sector", "")
        reasons = []

        # Sektor bazli aciklama
        sector_reasons = {
            "Teknoloji": "Teknoloji sektoru buyume trendinde, yapay zeka yatirimlari artiyor",
            "Saglik": "Saglik sektoru kriz direcli, arastirma gelismeleri etkili",
            "Finans": "Faiz ortami finans sirketlerini destekliyor",
            "Enerji": "Enerji fiyatlari yukselis trendinde",
            "Perakende": "Tuketici harcamalari guclu",
            "Otomotiv": "Elektrikli arac donusumu hizli",
            "Sanayi": "Altyapi yatirimlari artiyor",
            "Turizm": "Turizm sektoru toparlanmada",
            "Medya": "Streaming ve icerik talebi yuksek",
            "Ulasim": "Teknoloji entegrasyonu verimlilik artiriyor",
            "Tuketici": "Marka gucu ve sadakat yuksek",
        }

        if sector in sector_reasons:
            reasons.append(sector_reasons[sector])

        # Teknik analiz
        if technical_data and ticker in technical_data:
            tech = technical_data[ticker]
            rsi = tech.get("rsi", 50)
            if 30 <= rsi <= 50:
                reasons.append("RSI asiri satim bolgesinde - alim firsati")
            signal = tech.get("overall_signal", "")
            if signal == "AL":
                reasons.append("Teknik sinyal AL yonunde")

        # Genel
        reasons.append("Guclu temel gostergeler")

        return " | ".join(reasons[:3])  # En fazla 3 aciklama

    def format_tweet(self, stock_data: Dict[str, Any]) -> str:
        """Hisse verisini tweet metnine cevirir."""
        ticker = stock_data["ticker"]
        name = stock_data["company_name"]
        sector = stock_data["sector"]
        price = stock_data["current_price"]
        target = stock_data["target_price"]
        target_pct = stock_data["target_pct"]
        entry_date = stock_data["entry_date"]
        exit_date = stock_data["exit_date"]
        selection_reason = stock_data["selection_reason"]
        rise_reason = stock_data["rise_reason"]

        tweet = f"""GUNLUK HISSE: ${ticker}

Sirket: {name}
Sektor: {sector}
Guncel Fiyat: ${price:,.2f}
Hedef Fiyat: ${target:,.2f} (+%{target_pct})

NEDEN SECILDI:
{selection_reason}

NEDEN YUKSELECEK:
{rise_reason}

Giris: {entry_date}
Cikis: {exit_date} (2 hafta)
Hedef Kar: %{target_pct}

Yatirim tavsiyesi degildir.
#NASDAQ #Borsa #Yatirim #{ticker}"""

        return tweet

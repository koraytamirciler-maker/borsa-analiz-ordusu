"""
Gunluk Temettu Hisse Secici (Daily Dividend Stock Picker)

Her gun FARKLI temettu hissesi secer - tekrar olmaz.
Tum ABD borsasini (NASDAQ + NYSE) tarar.
Tum ajanlar isini yapar: haberler, piyasa, temettu analizi.
"""

from __future__ import annotations

import json
import random
import sys
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional, Set

import logging

import config as cfg

logger = logging.getLogger(__name__)

# Kullanilan temettu hisselerini takip et
USED_DIVIDEND_FILE = cfg.DATA_DIR / "kullanilan_temettu_hisseleri.json"

# Genis ABD borsasi - Temettu odakli (NASDAQ + NYSE)
# Yüksek temettu getirisi olan saglikli sirketler
DIVIDEND_WATCHLIST = [
    # Saglik
    "JNJ", "PFE", "MRK", "ABBV", "LLY", "BMY", "AMGN", "GILD",
    "UNH", "CVS", "CI", "HUM", "ANTM", "MDT", "SYK", "BSX",
    "ZTS", "ISRG", "EW", "HOLX", "DXCM", "ALGN",

    # Tuketici
    "PG", "KO", "PEP", "MO", "PM", "CL", "KMB", "GIS",
    "KHC", "SYY", "HSY", "MCD", "SBUX", "YUM", "CMG",
    "NKE", "SBUX", "TGT", "WMT", "COST", "KR",

    # Iletisim
    "VZ", "T", "CMCSA", "DIS", "NFLX", "WBD", "PARA",

    # Enerji
    "XOM", "CVX", "COP", "SLB", "EOG", "PXD", "PSX",
    "VLO", "MPC", "OKE", "WMB", "EPD", "ET",

    # Finans
    "JPM", "BAC", "GS", "MS", "WFC", "C", "USB",
    "PNC", "TFC", "BLK", "SCHW", "AXP", "V", "MA",

    # Sanayi
    "CAT", "DE", "HON", "GE", "BA", "LMT", "RTX",
    "UNP", "CSX", "NSC", "FDX", "UPS", "MMM", "EMR",

    # Kamu Hizmeti
    "NEE", "DUK", "SO", "D", "AEP", "EXC", "XEL",
    "WEC", "ES", "AWK", "ATO", "CMS",

    # Gayrimenkul (REIT)
    "O", "PLD", "AMT", "EQIX", "SPG", "PSA", "WELL",
    "DLR", "CCI", "IRM", "SBAC", "EXR", "VICI",

    # Telekom
    "TMUS", "CHTR", "LUMN",

    # Gida & Icecek
    "ADM", "BG", "SJM", "CAG", "TSN", "HRL", "SYY",
    "USFD", "PFGC", "CHEF",

    # Teknoloji (temettu odakli)
    "IBM", "CSCO", "TXN", "AVGO", "QCOM", "MRVL",
    "ADI", "MCHP", "NXPI", "SWKS", "QRVO",
]

# Temettu sektor haritasi
DIVIDEND_SECTORS = {
    # Saglik
    "JNJ": "Saglik", "PFE": "Saglik", "MRK": "Saglik", "ABBV": "Saglik",
    "LLY": "Saglik", "BMY": "Saglik", "AMGN": "Saglik", "GILD": "Saglik",
    "UNH": "Saglik", "CVS": "Saglik", "CI": "Saglik", "HUM": "Saglik",
    "ANTM": "Saglik", "MDT": "Saglik", "SYK": "Saglik", "BSX": "Saglik",
    "ZTS": "Saglik", "ISRG": "Saglik", "EW": "Saglik", "HOLX": "Saglik",
    "DXCM": "Saglik", "ALGN": "Saglik",

    # Tuketici
    "PG": "Tuketici", "KO": "Tuketici", "PEP": "Tuketici", "MO": "Tuketici",
    "PM": "Tuketici", "CL": "Tuketici", "KMB": "Tuketici", "GIS": "Tuketici",
    "KHC": "Tuketici", "SYY": "Tuketici", "HSY": "Tuketici", "MCD": "Tuketici",
    "SBUX": "Tuketici", "YUM": "Tuketici", "CMG": "Tuketici", "NKE": "Tuketici",
    "TGT": "Tuketici", "WMT": "Tuketici", "COST": "Tuketici", "KR": "Tuketici",

    # Iletisim
    "VZ": "Iletisim", "T": "Iletisim", "CMCSA": "Iletisim", "DIS": "Iletisim",
    "NFLX": "Iletisim", "WBD": "Iletisim", "PARA": "Iletisim",

    # Enerji
    "XOM": "Enerji", "CVX": "Enerji", "COP": "Enerji", "SLB": "Enerji",
    "EOG": "Enerji", "PXD": "Enerji", "PSX": "Enerji", "VLO": "Enerji",
    "MPC": "Enerji", "OKE": "Enerji", "WMB": "Enerji", "EPD": "Enerji",
    "ET": "Enerji",

    # Finans
    "JPM": "Finans", "BAC": "Finans", "GS": "Finans", "MS": "Finans",
    "WFC": "Finans", "C": "Finans", "USB": "Finans", "PNC": "Finans",
    "TFC": "Finans", "BLK": "Finans", "SCHW": "Finans", "AXP": "Finans",
    "V": "Finans", "MA": "Finans",

    # Sanayi
    "CAT": "Sanayi", "DE": "Sanayi", "HON": "Sanayi", "GE": "Sanayi",
    "BA": "Sanayi", "LMT": "Sanayi", "RTX": "Sanayi", "UNP": "Sanayi",
    "CSX": "Sanayi", "NSC": "Sanayi", "FDX": "Sanayi", "UPS": "Sanayi",
    "MMM": "Sanayi", "EMR": "Sanayi",

    # Kamu Hizmeti
    "NEE": "Kamu Hizmeti", "DUK": "Kamu Hizmeti", "SO": "Kamu Hizmeti",
    "D": "Kamu Hizmeti", "AEP": "Kamu Hizmeti", "EXC": "Kamu Hizmeti",
    "XEL": "Kamu Hizmeti", "WEC": "Kamu Hizmeti", "ES": "Kamu Hizmeti",
    "AWK": "Kamu Hizmeti", "ATO": "Kamu Hizmeti", "CMS": "Kamu Hizmeti",

    # Gayrimenkul
    "O": "Gayrimenkul", "PLD": "Gayrimenkul", "AMT": "Gayrimenkul",
    "EQIX": "Gayrimenkul", "SPG": "Gayrimenkul", "PSA": "Gayrimenkul",
    "WELL": "Gayrimenkul", "DLR": "Gayrimenkul", "CCI": "Gayrimenkul",
    "IRM": "Gayrimenkul", "SBAC": "Gayrimenkul", "EXR": "Gayrimenkul",
    "VICI": "Gayrimenkul",

    # Telekom
    "TMUS": "Telekom", "CHTR": "Telekom", "LUMN": "Telekom",

    # Gida
    "ADM": "Gida", "BG": "Gida", "SJM": "Gida", "CAG": "Gida",
    "TSN": "Gida", "HRL": "Gida", "USFD": "Gida", "PFGC": "Gida",
    "CHEF": "Gida",

    # Teknoloji
    "IBM": "Teknoloji", "CSCO": "Teknoloji", "TXN": "Teknoloji",
    "AVGO": "Teknoloji", "QCOM": "Teknoloji", "MRVL": "Teknoloji",
    "ADI": "Teknoloji", "MCHP": "Teknoloji", "NXPI": "Teknoloji",
    "SWKS": "Teknoloji", "QRVO": "Teknoloji",
}

# Sirket adlari
DIVIDEND_COMPANY_NAMES = {
    "JNJ": "Johnson & Johnson", "PFE": "Pfizer Inc.", "MRK": "Merck & Co.",
    "ABBV": "AbbVie Inc.", "LLY": "Eli Lilly", "BMY": "Bristol-Myers Squibb",
    "AMGN": "Amgen Inc.", "GILD": "Gilead Sciences", "UNH": "UnitedHealth Group",
    "CVS": "CVS Health", "CI": "Cigna Group", "HUM": "Humana Inc.",
    "ANTM": "Anthem Inc.", "MDT": "Medtronic plc", "SYK": "Stryker Corp.",
    "BSX": "Boston Scientific", "ZTS": "Zoetis Inc.", "ISRG": "Intuitive Surgical",
    "EW": "Edwards Lifesciences", "HOLX": "Hologic Inc.", "DXCM": "DexCom Inc.",
    "ALGN": "Align Technology",
    "PG": "Procter & Gamble", "KO": "Coca-Cola", "PEP": "PepsiCo",
    "MO": "Altria Group", "PM": "Philip Morris", "CL": "Colgate-Palmolive",
    "KMB": "Kimberly-Clark", "GIS": "General Mills", "KHC": "Kraft Heinz",
    "SYY": "Sysco Corp.", "HSY": "Hershey Company", "MCD": "McDonald's",
    "SBUX": "Starbucks", "YUM": "Yum Brands", "CMG": "Chipotle Mexican Grill",
    "NKE": "Nike Inc.", "TGT": "Target Corp.", "WMT": "Walmart Inc.",
    "COST": "Costco Wholesale", "KR": "Kroger Co.",
    "VZ": "Verizon Communications", "T": "AT&T Inc.", "CMCSA": "Comcast Corp.",
    "DIS": "Walt Disney", "NFLX": "Netflix Inc.", "WBD": "Warner Bros Discovery",
    "PARA": "Paramount Global",
    "XOM": "ExxonMobil", "CVX": "Chevron", "COP": "ConocoPhillips",
    "SLB": "Schlumberger", "EOG": "EOG Resources", "PXD": "Pioneer Natural Resources",
    "PSX": "Phillips 66", "VLO": "Valero Energy", "MPC": "Marathon Petroleum",
    "OKE": "ONEOK Inc.", "WMB": "Williams Companies", "EPD": "Enterprise Products",
    "ET": "Energy Transfer",
    "JPM": "JPMorgan Chase", "BAC": "Bank of America", "GS": "Goldman Sachs",
    "MS": "Morgan Stanley", "WFC": "Wells Fargo", "C": "Citigroup",
    "USB": "U.S. Bancorp", "PNC": "PNC Financial", "TFC": "Truist Financial",
    "BLK": "BlackRock Inc.", "SCHW": "Charles Schwab", "AXP": "American Express",
    "V": "Visa Inc.", "MA": "Mastercard Inc.",
    "CAT": "Caterpillar Inc.", "DE": "Deere & Company", "HON": "Honeywell",
    "GE": "General Electric", "BA": "Boeing Company", "LMT": "Lockheed Martin",
    "RTX": "RTX Corporation", "UNP": "Union Pacific", "CSX": "CSX Corp.",
    "NSC": "Norfolk Southern", "FDX": "FedEx Corp.", "UPS": "United Parcel Service",
    "MMM": "3M Company", "EMR": "Emerson Electric",
    "NEE": "NextEra Energy", "DUK": "Duke Energy", "SO": "Southern Company",
    "D": "Dominion Energy", "AEP": "American Electric Power", "EXC": "Exelon Corp.",
    "XEL": "Xcel Energy", "WEC": "WEC Energy Group", "ES": "Eversource Energy",
    "AWK": "American Water Works", "ATO": "Atmos Energy", "CMS": "CMS Energy",
    "O": "Realty Income", "PLD": "Prologis Inc.", "AMT": "American Tower",
    "EQIX": "Equinix Inc.", "SPG": "Simon Property Group", "PSA": "Public Storage",
    "WELL": "Welltower Inc.", "DLR": "Digital Realty Trust", "CCI": "Crown Castle",
    "IRM": "Iron Mountain", "SBAC": "SBAC Tower", "EXR": "Extra Space Storage",
    "VICI": "VICI Properties",
    "TMUS": "T-Mobile US", "CHTR": "Charter Communications", "LUMN": "Lumen Technologies",
    "ADM": "Archer-Daniels-Midland", "BG": "Bunge Limited", "SJM": "J.M. Smucker",
    "CAG": "Conagra Brands", "TSN": "Tyson Foods", "HRL": "Hormel Foods",
    "USFD": "US Foods", "PFGC": "Performance Food Group", "CHEF": "Chefs' Warehouse",
    "IBM": "IBM Corporation", "CSCO": "Cisco Systems", "TXN": "Texas Instruments",
    "AVGO": "Broadcom Inc.", "QCOM": "Qualcomm Inc.", "MRVL": "Marvell Technology",
    "ADI": "Analog Devices", "MCHP": "Microchip Technology", "NXPI": "NXP Semiconductors",
    "SWKS": "Skyworks Solutions", "QRVO": "Qorvo Inc.",
}


class DailyDividendPicker:
    """Her gun farkli temettu hissesi secer."""

    def __init__(self):
        self.used_file = USED_DIVIDEND_FILE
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
        """Son N gunde kullanilan tum temettu hisselerini dondurur (tekrar engeli)."""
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
        # Sevk edilen sektorunu gecmise kaydet (rotasyon icin)
        sector = DIVIDEND_SECTORS.get(ticker)
        if sector:
            self._record_sector(sector)

    # ------------------------------------------------------------------
    # SEKTOR ROTASYONU YARDIMCILARI
    # ------------------------------------------------------------------
    def _get_sector_history(self) -> List[Dict[str, Any]]:
        """Sektor gecmisini okur."""
        path = cfg.DATA_DIR / "sektor_gecmisi.json"
        if path.exists():
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
                if isinstance(data, list):
                    return data
            except Exception:  # noqa: BLE001
                return []
        return []

    def _record_sector(self, sector: str) -> None:
        """Secilen sektorunu gecmise ekler."""
        path = cfg.DATA_DIR / "sektor_gecmisi.json"
        try:
            hist = self._get_sector_history()
            hist.append({
                "sector": sector,
                "date": datetime.now().strftime("%Y-%m-%d"),
                "source": "temettu",
            })
            hist = hist[-90:]  # Son 90 kayit
            path.write_text(
                json.dumps(hist, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
        except Exception as exc:  # noqa: BLE001
            logger.debug("Sektor gecmisi kaydedilemedi: %s", exc)

    def _get_last_sector(self) -> Optional[str]:
        """Son secilen sektorunu dondurur."""
        hist = self._get_sector_history()
        # Sadece temettu kayitlarina bak
        for entry in reversed(hist):
            if entry.get("source") == "temettu":
                return entry.get("sector")
        return None

    def _get_recent_sectors(self, days: int = 3) -> set:
        """Son N gunde kullanilan sektorleri dondurur."""
        hist = self._get_sector_history()
        recent = set()
        cutoff = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d")
        for entry in hist:
            if entry.get("date", "") >= cutoff:
                s = entry.get("sector")
                if s:
                    recent.add(s)
        return recent

    def _get_universe(self) -> List[str]:
        """
        Aday evrenini olusturur.

        Kaynak 1: Sabit DIVIDEND_WATCHLIST (her zaman hazir)
        Kaynak 2: NASDAQ Tarama Ajani (92+ duzenli temettu odemecisi)

        Tarama ajani 12 saatlik onbellekle calisir; onbellek tazeyse
        aninda doner. Taze degilse arka planda (90 sn timeout) yeniden
        tarar, yetismezse eski onbellegi veya sabit listeyi kullanir.
        Boylece acilis asla kilitlenmez.
        """
        cached = getattr(self, "_universe_cache", None)
        if cached:
            return cached

        universe: List[str] = list(DIVIDEND_WATCHLIST)
        extra_sectors: Dict[str, str] = {}

        try:
            from advanced.nasdaq_dividend_scanner import get_scanner

            scanner = get_scanner()
            results = self._scan_with_timeout(scanner, timeout=90)

            for r in results:
                t = r.get("ticker", "")
                if not t:
                    continue
                if t not in universe:
                    universe.append(t)
                sec = r.get("sector", "")
                if sec:
                    extra_sectors[t] = sec

            # Yeni hisseleri sektor haritasina ekle (rotasyon calissin)
            for t, s in extra_sectors.items():
                DIVIDEND_SECTORS.setdefault(t, s)

            logger.info(
                "Evren: %d hisse (sabit %d + tarama %d)",
                len(universe), len(DIVIDEND_WATCHLIST),
                len(universe) - len(DIVIDEND_WATCHLIST),
            )
        except Exception as exc:  # noqa: BLE001
            logger.warning(
                "Tarama ajani kullanilamadi, sabit listeyle devam: %s", exc
            )

        self._universe_cache = universe
        return universe

    @staticmethod
    def _scan_with_timeout(scanner, timeout: int = 90) -> List[Dict[str, Any]]:
        """Taramayi timeout ile calistirir; otelemekten kacinir."""
        import threading

        # Onbellek tazeyse zaten aninda doner
        try:
            if scanner._cache_is_fresh(12):
                return scanner.scan(use_cache=True, cache_hours=12)
        except Exception:  # noqa: BLE001
            pass

        box: Dict[str, Any] = {"res": None}

        def _run() -> None:
            try:
                box["res"] = scanner.scan(use_cache=True, cache_hours=12)
            except Exception as exc:  # noqa: BLE001
                logger.debug("Tarama hatasi: %s", exc)

        th = threading.Thread(target=_run, daemon=True)
        th.start()
        th.join(timeout)

        if box["res"] is not None:
            return box["res"]

        # Yetismedi: eski onbellek varsa onu kullan
        try:
            stale = scanner._load_cache()
            if stale:
                logger.info("Tarama yetismadi, eski onbellek kullaniliyor.")
                return stale.get("results", [])
        except Exception:  # noqa: BLE001
            pass
        return []

    def pick_daily_dividend_stock(
        self,
        market_data: Dict[str, Any],
        news: List[Dict[str, Any]],
        dividend_data: Dict[str, Any] = None,
    ) -> Dict[str, Any]:
        """
        Gunluk temettu hissesi secer. Farkli hisse, tum borsa taranir.
        """
        today = datetime.now().strftime("%Y-%m-%d")
        used_recent = self.get_used_recent(days=30)

        # Evren: sabit liste + NASDAQ tarama ajani (92+ duzenli odemeci)
        universe = self._get_universe()

        # Son 30 gunde (1 ay) kullanilmamis hisseleri filtrele
        available = [t for t in universe if t not in used_recent]

        if not available:
            # Tum hisseler kullanildi, yeniden basla
            logger.warning("Tum temettu hisseleri kullanildi, liste sifirlaniyor.")
            self.used_stocks[today] = []
            available = universe.copy()

        # Duzenli temettu odemeyenleri cikar (son 5 yilda kesintisiz odeme)
        regular_payers = []
        for ticker in available:
            if self._is_regular_dividend_payer(ticker):
                regular_payers.append(ticker)
        if regular_payers:
            logger.info(
                "Duzenli temettu odemecisi: %d/%d hisse",
                len(regular_payers), len(available),
            )
            available = regular_payers

        # Adaylari skorla
        candidates = []
        for ticker in available:
            score = self._score_dividend_stock(ticker, market_data, news, dividend_data)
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
            # En yuksek skorlulardan sec (3 aday - daha belirleyici)
            top_n = min(3, len(candidates))
            top_candidates = candidates[:top_n]
            ticker, score = random.choice(top_candidates)

        # Hisse bilgilerini al
        stock_info = self._get_dividend_stock_info(ticker, market_data, dividend_data)

        # FIYAT / TEMETTU KONTROLU - uydurma veri asla yazilmasin
        attempts = 0
        while (
            stock_info.get("price", 0) <= 0
            or stock_info.get("annual_dividend", 0) <= 0
        ) and attempts < 5:
            attempts += 1
            remaining = [t for t, _ in candidates if t != ticker]
            if not remaining:
                break
            ticker = random.choice(remaining)
            score = dict(candidates).get(ticker, 50.0)
            stock_info = self._get_dividend_stock_info(
                ticker, market_data, dividend_data
            )
            logger.warning(
                "Veri bulunamadi, baska aday deneniyor (%d/5): %s",
                attempts, ticker,
            )

        if stock_info.get("price", 0) <= 0:
            raise RuntimeError(
                "GERCEK fiyat alinamadi - uydurma fiyat kullanilmayacak."
            )
        if stock_info.get("annual_dividend", 0) <= 0:
            raise RuntimeError(
                "GERCEK temettu verisi alinamadi - uydurma deger kullanilmayacak."
            )

        # Neden secildi aciklamasi
        selection_reason = self._explain_dividend_selection(ticker, score, market_data, news)

        # Neden iyi bir yatirim aciklamasi
        investment_reason = self._explain_investment(ticker, stock_info)

        # Kullanildi olarak isaretle
        self.mark_as_used(ticker, today)

        return {
            "ticker": ticker,
            "company_name": stock_info.get("name", ticker),
            "sector": stock_info.get("sector", "Bilinmiyor"),
            "current_price": stock_info.get("price", 100.0),
            "dividend_yield": stock_info.get("dividend_yield", 0),
            "annual_dividend": stock_info.get("annual_dividend", 0),
            "payout_ratio": stock_info.get("payout_ratio", 0),
            "score": round(score, 1),
            "selection_reason": selection_reason,
            "investment_reason": investment_reason,
            "confidence": min(0.95, 0.5 + score / 200),
        }

    def _score_dividend_stock(
        self,
        ticker: str,
        market_data: Dict[str, Any],
        news: List[Dict[str, Any]],
        dividend_data: Dict[str, Any] = None,
    ) -> float:
        """Bir temettu hissesini 0-100 arasinda skorlar."""
        score = 50.0  # Baslangic skoru

        # 0. TREND SINYALI - gunun trend basligina gore oncelik
        try:
            from advanced.trend_signal import trend_bonus
            t_bonus, t_why = trend_bonus(
                ticker, DIVIDEND_SECTORS.get(ticker, "")
            )
            if t_bonus:
                # Temettu hisseleri daha az trend odakli - bonusu kisitla
                score += min(t_bonus, 12)
                self._trend_reasons = getattr(self, "_trend_reasons", {})
                self._trend_reasons[ticker] = t_why
        except Exception as exc:  # noqa: BLE001
            logger.debug("Trend bonusu alinamadi: %s", exc)

        # 0c. SEKTOR GUCU - ETF analizine gore bonus
        try:
            from agents.sektor_ajani import get_sector_agent

            _sec = DIVIDEND_SECTORS.get(ticker, "")
            if _sec:
                s_bonus, s_why = get_sector_agent().bonus_for(_sec)
                if s_bonus:
                    score += s_bonus
                    self._sector_reasons = getattr(self, "_sector_reasons", {})
                    self._sector_reasons[ticker] = s_why
        except Exception as exc:  # noqa: BLE001
            logger.debug("Sektor bonusu alinamadi: %s", exc)

        # 0. SEKTOR DENGESI - ayni sektor art arda secilmesin
        #    (Saglik baskinligini kirar - otomatik sektor rotasyonu)
        last_sector = self._get_last_sector()
        current_sector = DIVIDEND_SECTORS.get(ticker, "")
        if last_sector and current_sector == last_sector:
            score -= 25  # Ayni sektor cezasi
        elif last_sector and current_sector != last_sector:
            score += 12  # Farkli sektor tesvigi

        # Son kullanilan sektorler (son 3 gun) - daha genis rotasyon
        recent_sectors = self._get_recent_sectors(days=3)
        if current_sector and current_sector in recent_sectors:
            score -= 10  # Son 3 gunde de kullanildi

        # 1. Piyasa verisi
        if ticker in market_data:
            info = market_data[ticker]
            change = info.get("change_percent", 0)
            if change > 0:
                score += min(15, change * 3)  # Pozitif degisim bonusu
            elif change < -3:
                score -= 10  # Sert dusus cezasi

        # 2. Temettu verileri
        if dividend_data and ticker in dividend_data:
            div_info = dividend_data[ticker]
            div_yield = div_info.get("dividend_yield", 0)
            payout_ratio = div_info.get("payout_ratio", 0)

            # Temettu getirisi bonusu
            if div_yield >= 3.0:
                score += 20
            elif div_yield >= 2.0:
                score += 15
            elif div_yield >= 1.0:
                score += 10

            # Dagitim orani cezasi (cok yuksek = riskli)
            if payout_ratio > 80:
                score -= 10
            elif payout_ratio > 65:
                score -= 5

        # 3. Haberler
        positive_news = sum(1 for n in news if n.get("ticker") == ticker and n.get("sentiment") == "POZITIF")
        negative_news = sum(1 for n in news if n.get("ticker") == ticker and n.get("sentiment") == "NEGATIF")
        score += positive_news * 8
        score -= negative_news * 10

        # 4. Duzenli temettu odemecisi bonusu (yuksek skor = guvenilir)
        if self._is_regular_dividend_payer(ticker):
            score += 15  # Kesintisiz odeme gecmisi

        # 5. Dusuk risk bonusu (dusuk volatilite tercih edilir)
        if ticker in market_data:
            # Fiyat istikrari - kucuk degisim = dusuk risk
            change = abs(market_data[ticker].get("change_percent", 0))
            if change < 1:
                score += 8   # Cok istikrarli
            elif change < 2:
                score += 4   # Istikrarli

        # 6. Rastgele cesitlilik (her gun farkli secim icin) - KISITLI
        score += random.uniform(-3, 3)

        return max(0, min(100, score))

    def _get_dividend_stock_info(
        self,
        ticker: str,
        market_data: Dict[str, Any],
        dividend_data: Dict[str, Any] = None,
    ) -> Dict[str, Any]:
        """Temettu hissesi bilgilerini alir - TEYITLI fiyat + gercek temettu."""
        # Piyasa verisinden fiyat al
        price = 0.0
        change_pct = 0.0
        if ticker in market_data:
            price = market_data[ticker].get("price", 0.0)
            change_pct = market_data[ticker].get("change_percent", 0.0)

        # Coklu kaynakli teyitli fiyat motoru ile fiyat al
        if price <= 0:
            price, change_pct = self._fetch_verified_price(ticker)

        # Son care: yfinance fallback
        if price <= 0:
            price, change_pct = self._fetch_real_price(ticker)

        # Son care: varsayilan KULLANMA - asla uydurma fiyat yazma!
        # Fiyat bulunamadiysa hisseyi atlama isareti koy
        if price <= 0:
            logger.error(
                "%s icin GERCEK fiyat alinamadi! "
                "Uydurma fiyat kullanilmayacak, hisse atlanacak.",
                ticker,
            )
            return {
                "ticker": ticker,
                "name": DIVIDEND_COMPANY_NAMES.get(ticker, ticker),
                "sector": DIVIDEND_SECTORS.get(ticker, "Bilinmiyor"),
                "price": 0.0,  # 0 = fiyat bulunamadi
                "change_percent": 0.0,
                "dividend_yield": 0.0,
                "annual_dividend": 0.0,
                "payout_ratio": 0.0,
                "price_missing": True,
            }

        # Temettu verileri - SADECE GERCEK veri, asla tahmin/uydurma yok
        div_yield = 0.0
        annual_div = 0.0
        payout = 0.0
        if dividend_data and ticker in dividend_data:
            div_info = dividend_data[ticker]
            div_yield = div_info.get("dividend_yield", 0)
            annual_div = div_info.get("annual_dividend", 0)
            payout = div_info.get("payout_ratio", 0)

        # Gercdek temettu verisini yfinance'den al
        if annual_div <= 0:
            real_div = self._fetch_real_dividend(ticker, price)
            if real_div["annual_dividend"] > 0:
                div_yield = real_div["dividend_yield"]
                annual_div = real_div["annual_dividend"]
                payout = real_div["payout_ratio"]

        # Hala veri yoksa - UYDURMA DEGER VERME, hisseyi isaretle
        if annual_div <= 0:
            logger.error(
                "%s icin GERCEK temettu verisi bulunamadi! "
                "Uydurma deger kullanilmayacak.",
                ticker,
            )
            return {
                "ticker": ticker,
                "name": DIVIDEND_COMPANY_NAMES.get(ticker, ticker),
                "sector": DIVIDEND_SECTORS.get(ticker, "Bilinmiyor"),
                "price": round(price, 2),
                "change_percent": round(change_pct, 2),
                "dividend_yield": 0.0,
                "annual_dividend": 0.0,
                "payout_ratio": 0.0,
                "dividend_missing": True,
            }

        return {
            "ticker": ticker,
            "name": DIVIDEND_COMPANY_NAMES.get(ticker, ticker),
            "sector": DIVIDEND_SECTORS.get(ticker, "Bilinmiyor"),
            "price": round(price, 2),
            "change_percent": round(change_pct, 2),
            "dividend_yield": div_yield,
            "annual_dividend": annual_div,
            "payout_ratio": payout,
        }

    def _fetch_verified_price(self, ticker: str) -> tuple:
        """Coklu kaynakli teyitli fiyat motorundan fiyat alir."""
        try:
            sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
            from advanced.price_engine import get_verified_price_simple

            price, change = get_verified_price_simple(ticker)
            if price > 0:
                logger.info(
                    "%s TEYITLI fiyat: $%.2f (Degisim: %+.2f%%)",
                    ticker, price, change,
                )
            return price, change
        except Exception as exc:  # noqa: BLE001
            logger.debug("Fiyat motoru %s hatasi: %s", ticker, exc)
            return 0.0, 0.0

    def _fetch_real_price(self, ticker: str) -> tuple:
        """Yahoo Finance'den gercek guncel fiyat ve degisim oranini ceker."""
        try:
            import yfinance as yf
            tk = yf.Ticker(ticker)
            hist = tk.history(period="2d")
            if hist.empty or len(hist) < 1:
                return 0.0, 0.0

            current = float(hist["Close"].iloc[-1])

            # Degisim orani
            if len(hist) >= 2:
                prev = float(hist["Close"].iloc[-2])
                change_pct = ((current - prev) / prev) * 100
            else:
                change_pct = 0.0

            logger.info("%s gercek fiyat: $%.2f (Degisim: %+.2f%%)", ticker, current, change_pct)
            return current, change_pct

        except Exception as exc:  # noqa: BLE001
            logger.error("%s fiyat alinamadi: %s", ticker, exc)
            return 0.0, 0.0

    def _fetch_real_dividend(self, ticker: str, price: float) -> Dict[str, Any]:
        """yfinance'den gercek temettu verilerini ceker."""
        try:
            import yfinance as yf
            tk = yf.Ticker(ticker)
            info = tk.info or {}

            div_yield = info.get("dividendYield", 0) or 0
            div_yield = round(float(div_yield), 2)

            annual_div = info.get("dividendRate", 0) or 0
            annual_div = round(float(annual_div), 2)

            # Guvenilir getiri orani: yillik temettu / fiyat * 100
            # Yahoo bazen yanlis birim dondurur, bu yuzden fiyattan hesapla
            if price > 0 and annual_div > 0:
                calc_yield = (annual_div / price) * 100
                if 0 < calc_yield < 20:
                    div_yield = round(calc_yield, 2)

            payout = info.get("payoutRatio", 0) or 0
            payout = round(float(payout) * 100, 1) if payout <= 1.0 else round(float(payout), 1)

            if div_yield > 0:
                logger.info(
                    "%s temettu: %%%.2f | Yillik: $%.2f | Dagitim: %%.1f",
                    ticker, div_yield, annual_div, payout,
                )

            return {
                "dividend_yield": div_yield,
                "annual_dividend": annual_div,
                "payout_ratio": payout,
            }
        except Exception as exc:  # noqa: BLE001
            logger.debug("Temettu verisi %s alinamadi: %s", ticker, exc)
            return {"dividend_yield": 0, "annual_dividend": 0, "payout_ratio": 0}

    def _is_regular_dividend_payer(self, ticker: str, min_years: int = 5) -> bool:
        """
        Sirketin duzenli temettu odemecisi olup olmadigini kontrol eder.
        Son N yilda her yilda en az 1 odeme varsa = duzenli odemeci.
        Ayrica en az 4 yillik odeme gecmisi ister (kesintisiz).
        """
        try:
            import yfinance as yf
            tk = yf.Ticker(ticker)
            divs = tk.dividends

            if divs is None or len(divs) == 0:
                return False

            # Son 6 yilin verisine bak
            cutoff = datetime.now().replace(
                year=datetime.now().year - 6,
            )
            try:
                recent = divs[divs.index >= cutoff.tz_localize(divs.index.tz)]
            except Exception:  # noqa: BLE001
                # Timezone uyusmazligi - yillik gruplamaya gec
                recent = divs

            # Yillik odeme sayisi
            if hasattr(recent, "index"):
                years_with_payment = set()
                for idx in recent.index:
                    years_with_payment.add(idx.year)
            else:
                return False

            # Son 6 yilda en az min_years yil odeme yapilmis olmali
            if len(years_with_payment) >= min_years:
                return True

            # Alternatif: yfinance info alanindan kontrol
            info = tk.info or {}
            # "dividendLastDate" veya "exDividendDate" son odeme tarihi
            last_div = info.get("lastDividendDate", 0) or 0
            if last_div > 0:
                last_date = datetime.fromtimestamp(last_div)
                # Son 1 yilda odeme yapildiysa = aktif odemeci
                if (datetime.now() - last_date).days < 365:
                    # Ve "dividendYield" > 0 ise duzenli sayilir
                    yield_val = info.get("dividendYield", 0) or 0
                    if yield_val > 0:
                        return True

            return False

        except Exception as exc:  # noqa: BLE001
            logger.debug("Temettu gecmisi %s kontrol edilemedi: %s", ticker, exc)
            # Hata durumunda muhafazakar davran: bilinmiyorsa gecir
            return True

    def _explain_dividend_selection(
        self,
        ticker: str,
        score: float,
        market_data: Dict[str, Any],
        news: List[Dict[str, Any]],
    ) -> str:
        """Neden bu temettu hissesi secildi aciklar."""
        reasons = []

        # TREND SEBEBI (gunun trend basligiyla baglanti)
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

        sector = DIVIDEND_SECTORS.get(ticker, "")

        # Sektor bazli aciklama
        sector_reasons = {
            "Saglik": "Saglik sektoru kriz direcli, istikrari temettu odemeleri",
            "Tuketici": "Tuketici sektorunde guclu marka ve sadakat",
            "Iletisim": "Iletisim sirketleri yuksek temettu odemeleriyle bilinir",
            "Enerji": "Enerji sirketleri istikrari nakit akisi saglar",
            "Finans": "Finans sirketleri duzenli temettu odemeleri",
            "Sanayi": "Sanayi sirketleri guclu nakit uretimi",
            "Kamu Hizmeti": "Kamu hizmeti sabit gelir ve guvenli temettu",
            "Gayrimenkul": "REIT'ler yasal olarak temettu odemek zorunda",
            "Telekom": "Telekom sirketleri yuksek temettu getirisi",
            "Gida": "Gida sektorunde istikrari talep",
            "Teknoloji": "Teknoloji sirketleri buyuyen temettu odemeleri",
        }

        if sector in sector_reasons:
            reasons.append(sector_reasons[sector])

        # Piyasa durumu
        if ticker in market_data:
            change = market_data[ticker].get("change_percent", 0)
            if change > 0:
                reasons.append(f"Piyasada pozitif yon ({change:+.1f}%)")

        # Genel
        if score >= 70:
            reasons.append("Yuksek skorlu temettu adayi")
        elif score >= 60:
            reasons.append("Guclu temettu potansiyeli")

        if not reasons:
            reasons.append("Saglikli temettu profili")

        return " | ".join(reasons)

    def _explain_investment(
        self,
        ticker: str,
        stock_info: Dict[str, Any],
    ) -> str:
        """Neden iyi bir yatirim oldugunu aciklar."""
        div_yield = stock_info.get("dividend_yield", 0)
        sector = stock_info.get("sector", "")
        payout = stock_info.get("payout_ratio", 0)

        reasons = []

        # Temettu getirisi aciklamasi
        if div_yield >= 4.0:
            reasons.append(f"Yuksek temettu getirisi (%{div_yield})")
        elif div_yield >= 2.5:
            reasons.append(f"Iyi temettu getirisi (%{div_yield})")
        else:
            reasons.append(f"Istikrari temettu (%{div_yield})")

        # Dagitim orani
        if payout <= 60:
            reasons.append("Saglikli dagitim orani")
        elif payout <= 75:
            reasons.append("Kabul edilebilir dagitim")

        # Sektor guvenilirligi
        safe_sectors = ["Saglik", "Tuketici", "Kamu Hizmeti", "Gida"]
        if sector in safe_sectors:
            reasons.append("Guvenli sektor")

        return " | ".join(reasons[:3])

    def format_dividend_tweet(self, stock_data: Dict[str, Any]) -> str:
        """Temettu hissesi verisini tweet metnine cevirir."""
        ticker = stock_data["ticker"]
        name = stock_data["company_name"]
        sector = stock_data["sector"]
        price = stock_data["current_price"]
        div_yield = stock_data["dividend_yield"]
        annual_div = stock_data["annual_dividend"]
        selection_reason = stock_data["selection_reason"]
        investment_reason = stock_data["investment_reason"]

        tweet = f"""GUNLUK TEMETTU HISSESİ: ${ticker}

Sirket: {name}
Sektor: {sector}
Guncel Fiyat: ${price:,.2f}
Temettu Getirisi: %{div_yield}
Yillik Temettu: ${annual_div:,.2f}/hisse

NEDEN SECILDI:
{selection_reason}

NEDEN IYI YATIRIM:
{investment_reason}

$1000 YATIRIM ILE:
Yillik Temettu Geliri: ${1000 * div_yield / 100:,.2f}
20 Yilda Toplam Temettu: ${1000 * div_yield / 100 * 20:,.2f}

Yatirim tavsiyesi degildir.
#Temettu #AmerikanHisse #DolarGetirisi #Yatirim #{ticker}"""

        return tweet

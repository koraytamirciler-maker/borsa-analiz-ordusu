"""
Kazanc Takvimi Ajanı (Earnings Risk Agent)

NEDEN OLUSTURULDU?
---------------------------------
`advanced/earnings_calendar.py` sadece 15 sabit hisseyi biliyordu ve
hicbir seciciye bagli degildi. Oysa bir hisse 3 gun sonra kazanac
aciklarsa fiyati sert oynar - bu bilgi secimde ve tweet'te olmali.

Bu ajan:
- VERILEN herhangi bir hisse icin yaklasan kazanac tarihini ceker
- 24 saatlik onbellek kullanir (ayni hisse tekrar sorgulanmaz)
- 3 gun icinde kazanc varsa SECIME CEZA verir (riskli zamanlama)
- Tweet'e uyari satiri yazar: "$X 3 gün sonra kazanç açıklıyor"

VERI: yfinance earnings_dates (gercek tarih, uydurma yok)
"""

from __future__ import annotations

import json
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import logging

# Dogrudan calistirildiginda kok dizini yola ekle
if __package__ in (None, ""):
    import sys as _sys

    _sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import config as cfg

logger = logging.getLogger(__name__)

CACHE_FILE = cfg.DATA_DIR / "kazanc_takvimi.json"
CACHE_HOURS = 24
LOOKAHEAD_DAYS = 30

# Ceza esikleri (gun)
PENALTY_3D = -15.0   # 3 gun icinde: guclu ceza
PENALTY_7D = -8.0    # 7 gun icinde: orta ceza
PENALTY_14D = -4.0   # 14 gun icinde: hafif ceza


class EarningsRiskAgent:
    """Yaklasan kazanac aciklamalarini risk olarak degerlendirir."""

    def __init__(self, lookahead_days: int = LOOKAHEAD_DAYS):
        self.lookahead_days = lookahead_days
        self.cache_file = CACHE_FILE
        self._memory: Optional[Dict[str, Any]] = None

    # ------------------------------------------------------------------
    # ONBELLEK
    # ------------------------------------------------------------------
    def _load(self) -> Dict[str, Any]:
        if self._memory is None:
            if self.cache_file.exists():
                try:
                    self._memory = json.loads(
                        self.cache_file.read_text(encoding="utf-8")
                    )
                except Exception:  # noqa: BLE001
                    self._memory = {}
            else:
                self._memory = {}
        return self._memory

    def _save(self) -> None:
        try:
            cfg.DATA_DIR.mkdir(parents=True, exist_ok=True)
            self.cache_file.write_text(
                json.dumps(self._load(), ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
        except Exception as exc:  # noqa: BLE001
            logger.debug("Kazanc onbellegi yazilamadi: %s", exc)

    @staticmethod
    def _fresh(entry: Dict[str, Any], hours: int = CACHE_HOURS) -> bool:
        try:
            ts = datetime.fromisoformat(entry.get("fetched_at", ""))
            return datetime.now() - ts < timedelta(hours=hours)
        except Exception:  # noqa: BLE001
            return False

    # ------------------------------------------------------------------
    # CEKIM
    # ------------------------------------------------------------------
    def fetch(self, tickers: List[str], force: bool = False) -> Dict[str, Any]:
        """
        Verilen hisselerin yaklasan kazanac tarihlerini ceker/onbellekler.

        Donen: {ticker: {"date": "dd.mm.yyyy", "days_until": int, ...}}
               Kazanci olmayan/eksik hisseler sozlukte YOKTUR.
        """
        cache = self._load()
        todo: List[str] = []
        for t in tickers:
            t = (t or "").upper()
            if not t:
                continue
            entry = cache.get(t)
            if force or entry is None or not self._fresh(entry):
                todo.append(t)

        if todo:
            try:
                import yfinance as yf
            except ImportError:
                logger.warning("yfinance yok, kazanc takvimi alinamadi.")
                return self._pick(tickers)

            today = datetime.now().date()
            cutoff = today + timedelta(days=self.lookahead_days)

            for t in todo:
                try:
                    tk = yf.Ticker(t)
                    dates = tk.earnings_dates
                    found: Optional[Dict[str, Any]] = None

                    if dates is not None and len(dates) > 0:
                        for idx in dates.index:
                            try:
                                d = idx.date() if hasattr(idx, "date") else None
                            except Exception:  # noqa: BLE001
                                d = None
                            if d is None:
                                continue
                            if today <= d <= cutoff:
                                found = {
                                    "date": d.strftime("%d.%m.%Y"),
                                    "days_until": (d - today).days,
                                }
                                break

                    cache[t] = {
                        "earnings": found,
                        "fetched_at": datetime.now().isoformat(
                            timespec="seconds"
                        ),
                        "checked_for_days": self.lookahead_days,
                    }
                except Exception as exc:  # noqa: BLE001
                    logger.debug("%s kazanc sorgulanamadi: %s", t, exc)
                    cache[t] = {
                        "earnings": None,
                        "fetched_at": datetime.now().isoformat(
                            timespec="seconds"
                        ),
                    }

            self._memory = cache
            self._save()

        return self._pick(tickers)

    def _pick(self, tickers: List[str]) -> Dict[str, Any]:
        cache = self._load()
        out: Dict[str, Any] = {}
        for t in tickers:
            t = (t or "").upper()
            entry = cache.get(t)
            if entry and entry.get("earnings"):
                out[t] = entry["earnings"]
        return out

    # ------------------------------------------------------------------
    # RISK
    # ------------------------------------------------------------------
    @staticmethod
    def _penalty_for(days: int) -> float:
        if days <= 3:
            return PENALTY_3D
        if days <= 7:
            return PENALTY_7D
        if days <= 14:
            return PENALTY_14D
        return 0.0

    def risk_for(self, ticker: str, upcoming: Dict[str, Any]) -> Tuple[float, str]:
        """Tek hisse icin (ceza, aciklama) dondurur."""
        t = (ticker or "").upper()
        info = upcoming.get(t)
        if not info:
            return 0.0, ""

        days = int(info.get("days_until", 999))
        date = info.get("date", "?")
        bonus = self._penalty_for(days)

        if days == 0:
            when = "BUGÜN"
        elif days == 1:
            when = "YARIN"
        else:
            when = f"{days} gün sonra"

        if bonus < 0:
            text = (
                f"⚠️ ${t} {when} kazanç açıklıyor ({date}) — "
                f"bu tarihte fiyat sert oynayabilir"
            )
        else:
            text = f"${t} kazanç açıklaması {when} ({date})"
        return bonus, text

    def line(self, tickers: List[str]) -> str:
        """Tweet/rapor icin uyari satiri."""
        try:
            upcoming = self.fetch(tickers)
        except Exception as exc:  # noqa: BLE001
            logger.debug("Kazanc satiri olusturulamadi: %s", exc)
            return ""
        if not upcoming:
            return ""
        parts = []
        for t, info in sorted(
            upcoming.items(), key=lambda x: x[1].get("days_until", 999)
        ):
            d = info.get("days_until", 999)
            when = "bugün" if d == 0 else ("yarın" if d == 1 else f"{d} gün sonra")
            parts.append(f"${t} ({when}, {info.get('date', '?')})")
        return "Yaklaşan kazanç açıklamaları: " + ", ".join(parts[:4])


def get_earnings_agent() -> EarningsRiskAgent:
    return EarningsRiskAgent()


def apply_penalty(
    candidates: List[Tuple[str, float]],
    top_n: int = 12,
    reasons: Optional[Dict[str, str]] = None,
) -> List[Tuple[str, float]]:
    """
    Aday listesine KAZANC CEZASI uygular.

    Neden uctan12? Cunku tum evreni (100+ hisse) sorgulamak yavas.
    En guclu 12 adayin kazanc tarihi kontrol edilir - secim oradan yapilir.

    Parametreler:
    - candidates: [(ticker, score)] sirali liste
    - top_n:      ceza icin kontrol edilecek aday sayisi
    - reasons:    {ticker: aciklama} - sebepler buraya yazilir (istege bagli)

    Donen: yeniden siralanmis [(ticker, score)]
    """
    if not candidates:
        return candidates

    if reasons is None:
        reasons = {}

    top = candidates[:top_n]
    try:
        agent = get_earnings_agent()
        upcoming = agent.fetch([t for t, _ in top])
    except Exception as exc:  # noqa: BLE001
        logger.debug("Kazanc cezasi atlandi: %s", exc)
        return candidates

    if not upcoming:
        return candidates

    adjusted: List[Tuple[str, float]] = []
    seen_top = {t for t, _ in top}

    for ticker, score in candidates:
        if ticker in seen_top:
            penalty, why = agent.risk_for(ticker, upcoming)
            if penalty:
                reasons[ticker] = why
                score = score + penalty
        adjusted.append((ticker, score))

    adjusted.sort(key=lambda x: x[1], reverse=True)
    return adjusted


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    a = get_earnings_agent()
    test = ["AAPL", "JPM", "XOM", "JNJ", "PG", "KO", "CVS", "BAC", "T"]
    up = a.fetch(test)
    print(f"Sorgulanan: {len(test)} | Yaklasan kazanc: {len(up)}")
    for t, info in sorted(up.items(), key=lambda x: x[1]["days_until"]):
        b, why = a.risk_for(t, up)
        print(f"  {t:6s} {info['date']} ({info['days_until']} gun) "
              f"ceza {b:+.1f} | {why}")
    print()
    print("SATIR:", a.line(test))

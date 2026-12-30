"""
Trend Sinyali Modulu (Trend Signal)

NEDEN OLUSTURULDU?
---------------------------------
Trend Ajani her gun gunun trend basligini buluyordu (GOOGL, YAPAY ZEKA,
FAIZ KARARI...) ama hisse SECICILERI bu trendi hic okumuyordu.
Sonuc: tweet'te "bugunun trendi GOOGL" deniyordu ama secilen hisse
trendle ilgisiz kaliyordu.

Bu modul:
1. trend_durumu.json'u okur (Trend Ajaninin gunluk ciktisi)
2. Trend olan hisseleri + olay konularini sektorlerle esler
3. Secicilere BONUS + "neden secildi" aciklamasi dondurur
4. Trend verisi tazeyse (24 saat) tam bonus, eskise dusuk bonus

Her iki secici (borsa + temettu) bu modulu kullanir.
"""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import logging

import config as cfg

logger = logging.getLogger(__name__)

# ================================================================
# OLAY -> SEKTOR ESLESMESI
# ================================================================
# Trend bir OLAY ise (HISSE degil), hangi sektorleri etkiler?
EVENT_SECTOR_MAP: Dict[str, List[str]] = {
    "YAPAY ZEKA": ["Teknoloji"],
    "FAIZ KARARI": ["Finans", "Gayrimenkul"],
    "KAZANC RAPORU": [],  # tum sektorler - ozel bonus yok
    "IPO": ["Finans"],
    "BIRLESME": ["Finans", "Sanayi"],
    "TEMETTU": [],  # temettu secicisine ozel bonus
    "GERI ALIM": ["Finans", "Teknoloji"],
    "SERT YUKSELIS": [],
    "SERT DUSUS": [],
    "YASAK/AMBARO": ["Enerji", "Teknoloji"],
}

# Trend anahtar kelimeleri -> sektor (esnek eslesme icin)
KEYWORD_SECTOR_MAP: Dict[str, List[str]] = {
    "yapay zeka": ["Teknoloji"],
    "ai": ["Teknoloji"],
    "artificial intelligence": ["Teknoloji"],
    "chip": ["Teknoloji"],
    "yarı iletken": ["Teknoloji"],
    "faiz": ["Finans"],
    "fed": ["Finans"],
    "rate cut": ["Finans"],
    "bank": ["Finans"],
    "banka": ["Finans"],
    "oil": ["Enerji"],
    "petrol": ["Enerji"],
    "enerji": ["Enerji"],
    "gas": ["Enerji"],
    "health": ["Saglik"],
    "saglik": ["Saglik"],
    "fda": ["Saglik"],
    "ilaç": ["Saglik"],
    "pharma": ["Saglik"],
    "retail": ["Tuketici"],
    "perakende": ["Tuketici"],
    "consumption": ["Tuketici"],
    "temettu": [],  # herkese acik
    "dividend": [],
    "reits": ["Gayrimenkul"],
    "ev": ["Gayrimenkul"],
    "mortgage": ["Gayrimenkul"],
    "defense": ["Sanayi"],
    "savunma": ["Sanayi"],
    "airline": ["Sanayi"],
    "havayolu": ["Sanayi"],
}


def _load_trend_state() -> Dict[str, Any]:
    """Trend Ajaninin son ciktisini okur."""
    path = cfg.DATA_DIR / "trend_durumu.json"
    if path.exists():
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except Exception as exc:  # noqa: BLE001
            logger.debug("Trend durumu okunamadi: %s", exc)
    return {}


def get_trend_signal() -> Dict[str, Any]:
    """
    Gunun trend sinyalini hazirlar.

    Donen dict:
    - trending_tickers: dict {ticker: mentions}  (kind=HISSE)
    - top_event: str  (kind=OLAY ise olay basligi, yoksa "")
    - all_events: list[str]  (tum olay trendleri)
    - fresh: bool  (24 saat icinde mi)
    - mentions_total: int
    """
    state = _load_trend_state()
    if not state:
        return {
            "trending_tickers": {},
            "top_event": "",
            "all_events": [],
            "fresh": False,
            "mentions_total": 0,
        }

    trending_tickers: Dict[str, int] = {}
    events: List[str] = []

    for t in state.get("trends", []):
        kind = t.get("kind", "")
        topic = str(t.get("topic", ""))
        mentions = int(t.get("mentions", 0))
        if kind == "HISSE":
            trending_tickers[topic.upper()] = mentions
        elif kind == "OLAY":
            events.append(topic)

    # Tazelik kontrolu (24 saat)
    fresh = False
    try:
        analyzed = datetime.fromisoformat(state.get("analyzed_at", ""))
        fresh = (datetime.now() - analyzed).total_seconds() < 86400
    except Exception:  # noqa: BLE001
        fresh = False

    top = state.get("top_trend") or {}
    top_event = top.get("topic", "") if top.get("kind") == "OLAY" else ""

    return {
        "trending_tickers": trending_tickers,
        "top_event": top_event,
        "all_events": events,
        "fresh": fresh,
        "mentions_total": sum(trending_tickers.values()),
    }


def _event_matches_sector(event: str, sector: str) -> bool:
    """Bir olay trendi verilen sektorle ilisikli mi diye bakar."""
    if not event or not sector:
        return False

    # Once dogrudan esleme
    for key, sectors in EVENT_SECTOR_MAP.items():
        if key.lower() in event.lower():
            if not sectors:
                return False  # tum sektorler - ozel bonus yok
            return sector in sectors

    # Sonra anahtar kelime ile esnek eslesme
    low = event.lower()
    for keyword, sectors in KEYWORD_SECTOR_MAP.items():
        if keyword in low:
            if not sectors:
                return False
            return sector in sectors

    return False


def trend_bonus(
    ticker: str,
    sector: str = "",
) -> Tuple[float, str]:
    """
    Bir hisse icin trend bonusunu ve aciklamasini dondurur.

    Degerler:
    - Trend olan hisse (kind=HISSE):      +20 (taze) / +8 (eskis)
    - Trend olayi ile sektor eslesiyor:  +10 (taze) / +4 (eskis)
    - Trendle iliskisiz:                  0

    Donen: (bonus, aciklama)  - aciklama "" ise bonus 0'dir.
    """
    signal = get_trend_signal()
    if not signal["fresh"] and not signal["trending_tickers"]:
        return 0.0, ""

    fresh_mult = 1.0 if signal["fresh"] else 0.4
    ticker_up = ticker.upper()

    # 1) Bu hisse kendisi trendde mi?
    mentions = signal["trending_tickers"].get(ticker_up)
    if mentions:
        bonus = round(20 * fresh_mult, 1)
        return (
            bonus,
            f"Bugün X'te trend olan hisse ({mentions} haberde geçti)",
        )

    # 2) Trend olayi bu sektorle ilisikli mi?
    events_to_check = []
    if signal["top_event"]:
        events_to_check.append(signal["top_event"])
    events_to_check.extend(signal["all_events"][:3])

    for ev in events_to_check:
        if _event_matches_sector(ev, sector):
            bonus = round(10 * fresh_mult, 1)
            return (
                bonus,
                f"Günün trend konusu '{ev}' bu sektörü hareketlendiriyor",
            )

    return 0.0, ""


def get_trend_summary() -> str:
    """Kisa trend ozeti (rapor/ tweet icin)."""
    signal = get_trend_signal()
    if not signal["fresh"] and not signal["trending_tickers"]:
        return "Trend verisi yok veya tazeliğini yitirdi."

    parts = []
    if signal["trending_tickers"]:
        top3 = sorted(
            signal["trending_tickers"].items(),
            key=lambda x: x[1],
            reverse=True,
        )[:3]
        tickers = ", ".join(f"${t}({m})" for t, m in top3)
        parts.append(f"Trend hisseler: {tickers}")
    if signal["top_event"]:
        parts.append(f"Trend olayı: {signal['top_event']}")
    return " | ".join(parts) if parts else "Belirgin trend yok."

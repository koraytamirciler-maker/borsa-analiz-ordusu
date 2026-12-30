"""
X (Twitter) Trend Ajanı - Trend Topic Analiz Ajani

NEDEN BU AJAN OLUSTURULDU?
---------------------------------
Onceki sistem sadece sabit formatli tweet'ler uretiyordu. Ama X'te
o gun hangi hissenin / olayin trend oldugu onemli. Bu ajan:

1. Google News RSS'ten gunun ONE CIKAN borsa olaylarini ceker
2. Reddit (wallstreetbets, stocks) RSS'inden konusulan hisseleri bulur
3. Trend skoru uretir: kac kaynakta gectigi + duygu + hacim
4. Trendlere gore X'e uygun metin formati olusturur

API anahtari gerektirmez - tum kaynaklar ucretsiz ve aciktir.
"""

from __future__ import annotations

import json
import re
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import logging
import xml.etree.ElementTree as ET

try:
    import requests
    HAS_REQUESTS = True
except ImportError:
    HAS_REQUESTS = False

import config as cfg

logger = logging.getLogger(__name__)

# ================================================================
# TREND KAYNAKLARI
# ================================================================
RSS_SOURCES = [
    {
        "name": "Google News - Borsa",
        "url": "https://news.google.com/rss/search?q=NASDAQ+OR+borsa+OR+hisse&hl=tr&gl=TR&ceid=TR:tr",
        "lang": "tr",
        "weight": 1.5,
    },
    {
        "name": "Google News - ABD Borsasi",
        "url": "https://news.google.com/rss/search?q=wall+street+OR+stock+market&hl=en&gl=US&ceid=US:en",
        "lang": "en",
        "weight": 1.3,
    },
    {
        "name": "Google News - Kazanc",
        "url": "https://news.google.com/rss/search?q=earnings+OR+profit+OR+revenue&hl=en&gl=US&ceid=US:en",
        "lang": "en",
        "weight": 1.2,
    },
    {
        "name": "Reddit - wallstreetbets",
        "url": "https://www.reddit.com/r/wallstreetbets/.rss",
        "lang": "en",
        "weight": 2.0,
    },
    {
        "name": "Reddit - stocks",
        "url": "https://www.reddit.com/r/stocks/.rss",
        "lang": "en",
        "weight": 1.5,
    },
]

# Bilinen hisse sembolleri (metinde gecince yakala)
KNOWN_TICKERS = {
    # Buyuk teknoloji
    "AAPL": "Apple", "MSFT": "Microsoft", "GOOGL": "Google",
    "AMZN": "Amazon", "NVDA": "Nvidia", "META": "Meta",
    "TSLA": "Tesla", "AMD": "AMD", "NFLX": "Netflix",
    # Populer Reddit/X hisseleri
    "GME": "GameStop", "AMC": "AMC", "BB": "BlackBerry",
    "PLTR": "Palantir", "SOFI": "SoFi", "COIN": "Coinbase",
    "MSTR": "MicroStrategy", "SMCI": "Super Micro",
    "ARM": "Arm Holdings", "HOOD": "Robinhood",
    # Temettu / stabil
    "JNJ": "J&J", "KO": "Coca-Cola", "PFE": "Pfizer",
    "VZ": "Verizon", "T": "AT&T", "O": "Realty Income",
    "XOM": "ExxonMobil", "CVX": "Chevron", "PG": "P&G",
    # Diger populer
    "BABA": "Alibaba", "NIO": "NIO", "RIVN": "Rivian",
    "LCID": "Lucid", "SPY": "S&P 500 ETF", "QQQ": "Nasdaq ETF",
    "BTC": "Bitcoin", "ETH": "Ethereum",
}

# Trend olay kelime kalibi
EVENT_PATTERNS = [
    (r"earnings|kazanc|bilanco|revenue|gelir", "KAZANC RAPORU"),
    (r"surge|jump|rally|yukselis|rekor|all-time high", "SERT YUKSELIS"),
    (r"drop|fall|crash|dusus|patlama|sok", "SERT DUSUS"),
    (r"Fed|faiz|interest rate|rate cut|indirim", "FAIZ KARARI"),
    (r"IPO|halka arz", "IPO"),
    (r"merger|birlesme|acquisition|satinalma", "BIRLESME"),
    (r"AI|yapay zeka|artificial intelligence", "YAPAY ZEKA"),
    (r"ban|yasak|sanctions|ambargo", "YASAK/AMBARO"),
    (r"buyback|geri alim", "GERI ALIM"),
    (r"dividend|temettu", "TEMETTU"),
]


class TrendAgent:
    """X Trend Topic analiz ajani - gunun trendlerini bulur."""

    def __init__(self):
        self.output_dir = cfg.BASE_DIR / "x_paylasim" / "trendler"
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.state_file = cfg.DATA_DIR / "trend_durumu.json"

    # ------------------------------------------------------------------
    # ANA ANALIZ
    # ------------------------------------------------------------------
    def analyze(self) -> Dict[str, Any]:
        """Tum kaynaklari tarar, trendleri siralar ve metin uretir."""
        articles = self._fetch_all_sources()

        # Trend skorla
        trends = self._score_trends(articles)

        # En guclu trendi sec
        top_trend = trends[0] if trends else None

        # X metni uret
        x_text = self._generate_x_text(top_trend, trends)

        # Sonucu kaydet
        result = {
            "analyzed_at": datetime.now().isoformat(),
            "source_count": len(articles),
            "trend_count": len(trends),
            "top_trend": top_trend,
            "trends": trends[:10],
            "x_text": x_text,
        }
        self._save_state(result)

        logger.info(
            "Trend analizi: %d kaynak, %d trend, en guclu: %s",
            len(articles), len(trends),
            top_trend.get("topic") if top_trend else "-",
        )
        return result

    # ------------------------------------------------------------------
    # KAYNAK CEKME
    # ------------------------------------------------------------------
    def _fetch_all_sources(self) -> List[Dict[str, Any]]:
        """Tum RSS kaynaklarindan makale toplar."""
        if not HAS_REQUESTS:
            logger.warning("requests yok, trend kaynaklarina ulasilamiyor.")
            return []

        articles = []
        headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}

        for source in RSS_SOURCES:
            try:
                resp = requests.get(
                    source["url"], headers=headers, timeout=10
                )
                if resp.status_code != 200:
                    logger.debug(
                        "%s: HTTP %d", source["name"], resp.status_code
                    )
                    continue

                items = self._parse_rss(resp.text, source)
                articles.extend(items)

            except Exception as exc:  # noqa: BLE001
                logger.debug("%s kaynagi alinamadi: %s", source["name"], exc)

        return articles

    def _parse_rss(
        self, xml_text: str, source: Dict[str, Any]
    ) -> List[Dict[str, Any]]:
        """RSS XML'ini makale listesine cevirir."""
        items = []
        try:
            root = ET.fromstring(xml_text)
        except ET.ParseError:
            return items

        # RSS 2.0 veya Atom
        ns = {
            "atom": "http://www.w3.org/2005/Atom",
        }
        entries = root.findall(".//item") or root.findall(
            ".//atom:entry", ns
        )

        for entry in entries[:20]:  # Kaynak basina 20 makale
            title = self._get_text(entry, ["title"])
            link = self._get_text(entry, ["link"])
            if not link:
                link = self._get_text(
                    entry, ["{http://www.w3.org/2005/Atom}link"]
                )
            desc = self._get_text(
                entry, ["description", "summary",
                        "{http://www.w3.org/2005/Atom}content"]
            )

            if title:
                items.append({
                    "title": title,
                    "link": link or "",
                    "description": (desc or "")[:500],
                    "source": source["name"],
                    "weight": source["weight"],
                    "lang": source["lang"],
                })

        return items

    def _get_text(self, element, tags: List[str]) -> str:
        """Elementten metin alir."""
        for tag in tags:
            child = element.find(tag)
            if child is not None and child.text:
                return child.text.strip()
        return ""

    # ------------------------------------------------------------------
    # TREND SKORLAMA
    # ------------------------------------------------------------------
    def _score_trends(
        self, articles: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """Makaleleri trend konularina gruplar ve skorlar."""
        topic_scores: Dict[str, Dict[str, Any]] = {}

        for art in articles:
            text = f"{art['title']} {art['description']}".lower()

            # 1) Hisse sembolleri yakala
            found_tickers = set()
            for sym, name in KNOWN_TICKERS.items():
                # Kelime siniri ile ara
                pattern = r"\b" + re.escape(sym) + r"\b"
                if re.search(pattern, art["title"], re.IGNORECASE):
                    found_tickers.add(sym)
                elif name.lower() in text:
                    found_tickers.add(sym)

            # 2) Olay tipi yakala
            found_events = []
            for pattern, label in EVENT_PATTERNS:
                if re.search(pattern, text, re.IGNORECASE):
                    found_events.append(label)

            # 3) Trend anahtari olustur
            keys = []
            for t in found_tickers:
                keys.append(("HISSE", t))
            for e in found_events:
                keys.append(("OLAY", e))

            for kind, key in keys:
                if key not in topic_scores:
                    topic_scores[key] = {
                        "topic": key,
                        "kind": kind,
                        "score": 0.0,
                        "mentions": 0,
                        "sources": set(),
                        "sample_titles": [],
                    }
                entry = topic_scores[key]
                entry["score"] += art["weight"]
                entry["mentions"] += 1
                entry["sources"].add(art["source"])
                if len(entry["sample_titles"]) < 3:
                    entry["sample_titles"].append(art["title"])

        # Kaynak cesitliligi bonusu (farkli kaynaklarda gecme)
        trends = []
        for key, data in topic_scores.items():
            data["source_count"] = len(data["sources"])
            data["score"] = round(
                data["score"] * (1 + 0.3 * (data["source_count"] - 1)), 2
            )
            data["sources"] = list(data["sources"])
            trends.append(data)

        trends.sort(key=lambda x: x["score"], reverse=True)
        return trends

    # ------------------------------------------------------------------
    # X METNI URETIMI
    # ------------------------------------------------------------------
    def _generate_x_text(
        self,
        top_trend: Optional[Dict[str, Any]],
        trends: List[Dict[str, Any]],
    ) -> str:
        """Trendlere gore X'e uygun metin hazirlar."""
        if not top_trend:
            return self._fallback_text()

        now = datetime.now().strftime("%d.%m.%Y")
        parts = []

        topic = top_trend["topic"]
        kind = top_trend["kind"]
        mentions = top_trend["mentions"]
        src_count = top_trend["source_count"]

        if kind == "HISSE":
            company = KNOWN_TICKERS.get(topic, topic)
            parts.append(f"🔥 BUGUNUN EN COK KONUSULAN HISSesi: ${topic}")
            parts.append(f"{company}")
            parts.append("")
            parts.append(
                f"📊 {mentions} farkli haberde gecti "
                f"({src_count} kaynak)"
            )
            parts.append(
                "💬 X ve Reddit'te yogun tartisiliyor"
            )
            parts.append("")
            parts.append("Neden one cikiyor:")
            if top_trend.get("sample_titles"):
                for t in top_trend["sample_titles"][:2]:
                    clean = re.sub(r"<[^>]+>", "", t)[:90]
                    parts.append(f"  • {clean}")
        else:
            parts.append(f"🔥 GUNUN TREND OLAYI: {topic}")
            parts.append("")
            parts.append(
                f"📊 {mentions} haberde gecti ({src_count} kaynak)"
            )
            if top_trend.get("sample_titles"):
                for t in top_trend["sample_titles"][:2]:
                    clean = re.sub(r"<[^>]+>", "", t)[:90]
                    parts.append(f"  • {clean}")

        # Diger trendler
        others = [
            t for t in trends[1:4]
            if t["topic"] != topic
        ]
        if others:
            parts.append("")
            parts.append("📌 Diger trendler:")
            for t in others:
                emoji = "📈" if t["kind"] == "HISSE" else "📰"
                parts.append(
                    f"  {emoji} {t['topic']} "
                    f"({t['mentions']} haber)"
                )

        parts.append("")
        parts.append(f"#{topic.replace(' ', '')} #Borsa #X")
        parts.append(f"— {now}")

        return "\n".join(parts)

    def _fallback_text(self) -> str:
        """Kaynak yoksa kullanilacak metin."""
        return (
            "📊 BUGUNUN PIYASA OZETI\n\n"
            "Trend kaynaklarina su anda ulasilamiyor.\n"
            "Sistem her acilista yeniden deneyecek.\n\n"
            "#Borsa #Piyasa"
        )

    # ------------------------------------------------------------------
    # KAYIT
    # ------------------------------------------------------------------
    def _save_state(self, data: Dict[str, Any]) -> None:
        try:
            self.state_file.write_text(
                json.dumps(data, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
        except Exception as exc:  # noqa: BLE001
            logger.debug("Trend durumu kaydedilemedi: %s", exc)

    def save_as_tweet(self, text: str) -> str:
        """Trend metnini dosyaya kaydeder."""
        fname = (
            f"trend_{datetime.now().strftime('%Y-%m-%d')}.txt"
        )
        path = self.output_dir / fname
        path.write_text(text, encoding="utf-8")
        logger.info("Trend metni kaydedildi: %s", path)
        return str(path)


# Global instance
_agent: Optional[TrendAgent] = None


def get_trend_agent() -> TrendAgent:
    """Global trend ajanini dondurur."""
    global _agent
    if _agent is None:
        _agent = TrendAgent()
    return _agent

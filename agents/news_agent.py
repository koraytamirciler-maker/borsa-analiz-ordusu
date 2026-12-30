"""
Haber Ajanı

Borsa etkileyici finansal haberleri takip eder ve duygu analizi yapar.
Google News RSS akışından API anahtarı olmadan haberler çekilir.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional

import logging
import xml.etree.ElementTree as ET

try:
    import requests
    HAS_REQUESTS = True
except ImportError:
    HAS_REQUESTS = False

from .base_agent import AnalysisResult, BaseAgent
import config as cfg

logger = logging.getLogger(__name__)


class NewsAgent(BaseAgent):
    """Finansal haberleri izleyen ve analiz eden ajan."""

    def __init__(self, use_mock_data: bool = True):
        super().__init__("Haber Ajanı", use_mock_data=use_mock_data)
        self.google_news_rss = (
            "https://news.google.com/rss/search"
            "?q=NASDAQ%20borsa%20hisse%20yatirim"
            "&hl=tr&gl=TR&ceid=TR:tr"
        )

    def _execute(self, context: Optional[Dict[str, Any]] = None) -> AnalysisResult:
        if self.use_mock_data:
            news_items = self._mock_news()
        else:
            news_items = self._fetch_google_news_rss()
            if not news_items:
                logger.warning("Google News RSS'e ulasilamadi, mock veri kullaniliyor.")
                news_items = self._mock_news()

        # Basit duygu analizi
        positive_keywords = [
            "artış", "rekor", "büyüme", "kâr", "beyanname", "alım",
            "yükseliş", "kazanç", "refah", "olarak", "rekor seviye"
        ]
        negative_keywords = [
            "düşüş", "kayıp", "rekor düşü", "araştırma", "ceza", "satış",
            "kriz", "dalga", "risk", "korku", "panik"
        ]

        scored = []
        for item in news_items:
            text = (item.get("title", "") + " " + item.get("content", "")).lower()
            score = 0
            for kw in positive_keywords:
                if kw in text:
                    score += 1
            for kw in negative_keywords:
                if kw in text:
                    score -= 1
            item["sentiment_score"] = score
            item["sentiment"] = (
                "POZITIF" if score > 0 else "NEGATIF" if score < 0 else "NÖTR"
            )
            scored.append(item)

        avg_sentiment = (
            sum(i["sentiment_score"] for i in scored) / len(scored) if scored else 0
        )

        headlines = [i["title"] for i in scored[:5]]
        summary = "Haber Ozeti: " + " || ".join(headlines)

        return AnalysisResult(
            agent_name=self.name,
            timestamp=datetime.now(),
            data={"news": scored, "count": len(scored)},
            summary=summary,
            confidence=0.70,
            metadata={
                "avg_sentiment": round(avg_sentiment, 2),
                "source": "mock" if self.use_mock_data else "google_news_rss",
            },
        )

    # ------------------------------------------------------------------
    # Google News RSS (API anahtari gerekmez)
    # ------------------------------------------------------------------
    def _fetch_google_news_rss(self) -> List[Dict[str, Any]]:
        if not HAS_REQUESTS:
            logger.error("requests kutubphanesi yuklu degil. pip install requests")
            return []

        try:
            headers = {
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                              "AppleWebKit/537.36 (KHTML, like Gecko) "
                              "Chrome/120.0 Safari/537.36"
            }
            resp = requests.get(self.google_news_rss, headers=headers, timeout=15)
            resp.raise_for_status()
        except Exception as exc:  # noqa: BLE001
            logger.error("Google News RSS hatasi: %s", exc)
            return []

        try:
            root = ET.fromstring(resp.content)
        except ET.ParseError as exc:
            logger.error("RSS XML ayrilamadi: %s", exc)
            return []

        items: List[Dict[str, Any]] = []
        for item in root.findall(".//item"):
            title = self._get_text(item, "title")
            link = self._get_text(item, "link")
            pub_date = self._get_text(item, "pubDate")
            description = self._get_text(item, "description")
            source = self._get_text(item, "source")

            if not title:
                continue

            items.append({
                "title": title,
                "content": description or "",
                "link": link,
                "source": source or "Google News",
                "time": pub_date or "",
            })

        logger.info("Google News'dan %d haber alindi.", len(items))
        return items

    @staticmethod
    def _get_text(element: ET.Element, tag: str) -> str:
        child = element.find(tag)
        if child is None or child.text is None:
            return ""
        return child.text.strip()

    # ------------------------------------------------------------------
    # Mock veri (offline / API yoksa)
    # ------------------------------------------------------------------
    def _mock_news(self) -> List[Dict[str, Any]]:
        return [
            {
                "title": "NASDAQ 100 rekor seviyelere geldi",
                "content": "Teknoloji hisselerindeki Artış endeksi rekor seviyeye taşıdı.",
                "source": "Bloomberg",
                "time": "09:15",
            },
            {
                "title": "Fed faiz kararı bekleniyor",
                "content": "Merkez Bankası faiz kararında durumu Bekleniyor.",
                "source": "Reuters",
                "time": "10:00",
            },
            {
                "title": "Apple yeni ürün duyurdu",
                "content": "Apple pazar değerini artıracak yeni cihazı duyurdu.",
                "source": "CNBC",
                "time": "11:30",
            },
            {
                "title": "Soya fiyatlarında düşüş",
                "content": "Emtia piyasasında soya fiyatlarında kayıp görüldü.",
                "source": "Financial Times",
                "time": "12:00",
            },
        ]

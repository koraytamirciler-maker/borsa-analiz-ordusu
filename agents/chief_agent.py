"""
Ajan Baskani (Chief Agent)

Tum ajanlari denetler, calistirir ve nihai raporu hazirlar.
Bu "ordu"nun komutanidir. Gunluk tek-hisse analizi icin sorumludur.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional

import logging

from .base_agent import AnalysisResult, BaseAgent, AgentStatus
from .nasdaq_agent import NasdaqAgent
from .news_agent import NewsAgent
from .trader_agent import TraderAgent
from .politician_agent import PoliticianAgent
from .commodity_agent import CommodityAgent
from .tweet_agent import TweetAgent
from .historical_agent import HistoricalAgent
import config as cfg

logger = logging.getLogger(__name__)


class ChiefAgent(BaseAgent):
    """Tum ajanlari denetleyen ve hazirlayan bas ajan."""

    def __init__(self, use_mock_data: bool = True):
        super().__init__("Ajan Baskani", use_mock_data=use_mock_data)
        # Ajan ordusu
        self.agents: List[BaseAgent] = [
            NasdaqAgent(use_mock_data=use_mock_data),
            NewsAgent(use_mock_data=use_mock_data),
            TraderAgent(use_mock_data=use_mock_data),
            PoliticianAgent(use_mock_data=use_mock_data),
            CommodityAgent(use_mock_data=use_mock_data),
            HistoricalAgent(use_mock_data=use_mock_data),
            TweetAgent(use_mock_data=use_mock_data),
        ]
        # Ajan rolleri
        self.roles = {
            "NASDAQ Ajani": "Amerika NASDAQ borsasini surekli inceleme",
            "Haber Ajani": "Borsa etkileyici haberleri takip etme ve okuma",
            "Islemci Ajani": "Trader giris-cikis islemlerini inceleme",
            "Siyasetci Ajani": "Siyasetcilerin hisse alim-satimini takip etme",
            "Emtia Ajani": "Un, misir, soya gibi gida/emtia analizleri",
            "Tarihsel Ajani": "Gecmis yillari ay/gun/donem bazinda analiz etme",
            "Tweet Ajani": "Gunluk tek hisse secimi, tweet ve grafik/tabol uretilmesi",
        }

    def _execute(self, context: Optional[Dict[str, Any]] = None) -> AnalysisResult:
        """
        Tum ajani sirali calistirir, sonuclari derler ve nihai raporu hazirlar.
        Gunluk tek-hisse odaklidir.
        """
        results: Dict[str, AnalysisResult] = {}
        context = context or {}

        # 1. Temel analiz ajanlarini calistir (tweet ajani haric)
        analysis_agents = [a for a in self.agents if not isinstance(a, TweetAgent)]
        for agent in analysis_agents:
            res = agent.run(context)
            results[agent.name] = res
            logger.info("[Baskani] %s -> %s", agent.name, res.summary)

        # 2. Tweet Ajani'na tum sonuclari birlestirilmis baglam olarak ver
        tweet_context = self._build_tweet_context(results)
        tweet_agent = [a for a in self.agents if isinstance(a, TweetAgent)][0]
        tweet_result = tweet_agent.run(tweet_context)
        results[tweet_agent.name] = tweet_result

        # 3. Nihai raporu derle
        report = self._compile_report(results)

        summary = (
            f"Ajan Ordusu calistirildi. {len(results)} ajan islendi. "
            f"Gunluk tek hisse: {tweet_result.data.get('decision', {}).get('ticker', '-')} | "
            f"Tweet: {'ONERILIYOR' if tweet_result.data.get('can_tweet', False) else 'GUVEN YETERSIZ'}"
        )

        return AnalysisResult(
            agent_name=self.name,
            timestamp=datetime.now(),
            status=AgentStatus.COMPLETED,
            data={
                "report": report,
                "results": {k: v.to_dict() for k, v in results.items()},
            },
            summary=summary,
            confidence=min((r.confidence for r in results.values() if r.confidence), default=0.0),
            metadata={"agent_count": len(results)},
        )

    def _build_tweet_context(self, results: Dict[str, AnalysisResult]) -> Dict[str, Any]:
        """Digers ajandan gelen verileri Tweet Ajani icin teklestirir."""
        def data_or_empty(name: str) -> Any:
            res = results.get(name)
            if res is None:
                return {}
            return res.data

        return {
            "market": data_or_empty("NASDAQ Ajani").get("market", {}),
            "news": data_or_empty("Haber Ajani").get("news", []),
            "trader": data_or_empty("Islemci Ajani"),
            "politician": data_or_empty("Siyasetci Ajani"),
            "commodity": data_or_empty("Emtia Ajani").get("commodities", {}),
            "historical": data_or_empty("Tarihsel Ajani"),
        }

    def _compile_report(self, results: Dict[str, AnalysisResult]) -> str:
        """Tum ajani ciktilarini tek Turkce raporda birlestirir."""
        lines: List[str] = []
        lines.append("=" * 60)
        lines.append("BORSA ANALIZCI AJAN ORDUSU - GUNLUK RAPOR")
        lines.append(f"Tarih: {datetime.now().strftime('%d.%m.%Y %H:%M')}")
        lines.append("=" * 60)
        lines.append("")

        # Ajan durumlari
        for name, role in self.roles.items():
            res = results.get(name)
            if res is None:
                continue
            lines.append(f"[{name}]")
            lines.append(f"  Gorev: {role}")
            lines.append(f"  Durum: {res.status.value}")
            lines.append(f"  Ozet: {res.summary}")
            lines.append(f"  Guven: {res.confidence:.2f}")
            if res.error:
                lines.append(f"  Hata: {res.error}")
            lines.append("")

        # Tweet / Tek hisse onerisi on plan
        tweet_res = results.get("Tweet Ajani")
        if tweet_res and tweet_res.data:
            dec = tweet_res.data.get("decision", {})
            lines.append("-" * 60)
            lines.append("GUNLUK TEK HISSE ONERISI (1 Hisselik)")
            lines.append("-" * 60)
            lines.append(f"Hisse: {dec.get('ticker', '-')}")
            lines.append(f"Giris Tarihi: {dec.get('entry_date', '-')}")
            lines.append(f"Giris Fiyati: ${dec.get('entry_price', 0):,.2f}")
            lines.append(f"Cikis Tarihi: {dec.get('exit_date', '-')} (2 hafta sonra)")
            lines.append(f"Hedef Cikis: ${dec.get('target_price', 0):,.2f}")
            lines.append(f"Hedef Kar: %{dec.get('profit_pct', cfg.PROFIT_TARGET_PCT)}")
            lines.append(f"Sure: {dec.get('horizon_days', cfg.HORIZON_DAYS)} gun")
            lines.append(f"YTD Bazli Degil: {dec.get('not_ytd', True)}")
            lines.append(f"Guven Skoru: {dec.get('confidence', 0):.2f}")
            lines.append(f"Gerekce: {dec.get('reason', '-')}")
            lines.append(f"Tweet At: {'EVET' if dec.get('can_tweet', False) else 'HAYIR (guven yetersiz)'}")
            lines.append("")
            lines.append("Grafik: " + str(tweet_res.data.get("chart_path", "-")))
            lines.append("Tablo: " + str(tweet_res.data.get("table_markdown", "-"))[:300] + "...")
            lines.append("")

        lines.append("=" * 60)
        lines.append("RAPOR SONU - Ajan Baskani Onayı")
        lines.append("=" * 60)
        return "\n".join(lines)

    def get_agent_statuses(self) -> Dict[str, str]:
        """Her ajani mevcut durumunu dondurur."""
        return {a.name: a.status.value for a in self.agents}

"""
Tweet / Yayin Ajani

GUNLUK TEK HISSE ANALIZI:
- Her gun FARKLI hisse secilir (tekrar olmaz)
- Haberler okunup duygu analizi yapilir
- %2-3 kar hedeflenir
- Cikis 2 hafta (14 gun) sonra olur
- Neden secildigi ve neden yukselacigi aciklanir
- Grafikli ve tablo sekillerinde paylasim icerigi uretilir
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional

import logging

from .base_agent import AnalysisResult, BaseAgent
from .daily_stock_picker import DailyStockPicker
from reports.chart_generator import ChartGenerator
from reports.table_generator import TableGenerator
import config as cfg

logger = logging.getLogger(__name__)


class TweetAgent(BaseAgent):
    """Gunluk tek-hisse tweet ve paylasim ajani."""

    def __init__(self, use_mock_data: bool = True):
        super().__init__("Tweet Ajani", use_mock_data=use_mock_data)
        self.chart_gen = ChartGenerator()
        self.table_gen = TableGenerator()
        self.stock_picker = DailyStockPicker()

    def _execute(self, context: Optional[Dict[str, Any]] = None) -> AnalysisResult:
        context = context or {}

        # Digers ajanlardan gelen veriler
        market = context.get("market", {})
        news = context.get("news", [])
        trader = context.get("trader", {})
        politician = context.get("politician", {})
        commodity = context.get("commodity", {})
        historical = context.get("historical", {})
        technical = context.get("technical", {})

        # --- Her gun FARKLI hisse sec ---
        stock_data = self.stock_picker.pick_daily_stock(
            market_data=market,
            news=news,
            technical_data=technical,
        )

        ticker = stock_data["ticker"]
        entry_price = stock_data["current_price"]
        target_price = stock_data["target_price"]
        entry_date = stock_data["entry_date"]
        exit_date = stock_data["exit_date"]
        confidence = stock_data["confidence"]
        selection_reason = stock_data["selection_reason"]
        rise_reason = stock_data["rise_reason"]

        # Eger guven yetersizse tweet atilmaz (ama rapor hazir olur)
        can_tweet = confidence >= cfg.MIN_CONFIDENCE_FOR_TWEET

        # --- Grafik uret ---
        chart_path = self.chart_gen.generate_price_chart(
            ticker=ticker,
            entry_date=entry_date,
            target_price=target_price,
            entry_price=entry_price,
            days=30,
        )

        # --- Tablo uret ---
        table_md = self.table_gen.generate_trade_table(
            ticker=ticker,
            entry_date=entry_date,
            entry_price=entry_price,
            target_price=target_price,
            exit_date=exit_date,
            reason=f"{selection_reason} | {rise_reason}",
        )

        # --- Tweet metni (Turkce, aciklamali) ---
        tweet_text = self._compose_tweet(
            stock_data=stock_data,
            chart_path=chart_path,
            table_md=table_md,
            can_tweet=can_tweet,
        )

        summary = (
            f"Gunluk hisse: {ticker} ({stock_data['company_name']}) | "
            f"Giris ${entry_price:,.2f} -> Hedef ${target_price:,.2f} "
            f"(+%{stock_data['target_pct']}) | "
            f"{entry_date} -> {exit_date} | Guven: {confidence:.2f} | "
            f"{'TWEET ONERILIYOR' if can_tweet else 'GUVEN YETERSIZ'}"
        )

        return AnalysisResult(
            agent_name=self.name,
            timestamp=datetime.now(),
            data={
                "stock_data": stock_data,
                "decision": {
                    "ticker": ticker,
                    "entry_price": entry_price,
                    "target_price": target_price,
                    "entry_date": entry_date,
                    "exit_date": exit_date,
                    "profit_pct": stock_data["target_pct"],
                    "confidence": confidence,
                    "reason": f"{selection_reason} | {rise_reason}",
                    "selection_reason": selection_reason,
                    "rise_reason": rise_reason,
                },
                "tweet_text": tweet_text,
                "chart_path": chart_path,
                "table_markdown": table_md,
                "can_tweet": can_tweet,
            },
            summary=summary,
            confidence=confidence,
            metadata={"channel": "twitter/x", "stocks_per_day": cfg.STOCKS_PER_DAY},
        )

    def _compose_tweet(
        self,
        stock_data: Dict[str, Any],
        chart_path: Optional[str],
        table_md: Optional[str],
        can_tweet: bool,
    ) -> str:
        """Aciklamali tweet metni olusturur."""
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
        confidence = stock_data["confidence"]

        lines: List[str] = []
        lines.append("=" * 50)
        lines.append("GUNLUK BORSA ANALIZI - TEK HISSE")
        lines.append("=" * 50)
        lines.append("")
        lines.append(f"Hisse: ${ticker}")
        lines.append(f"Sirket: {name}")
        lines.append(f"Sektor: {sector}")
        lines.append(f"Guncel Fiyat: ${price:,.2f}")
        lines.append(f"Hedef Fiyat: ${target:,.2f} (+%{target_pct})")
        lines.append(f"Giris Tarihi: {entry_date}")
        lines.append(f"Cikis Tarihi: {exit_date} (2 hafta sonra)")
        lines.append(f"Hedef Kar: %{target_pct}")
        lines.append(f"Guven Skoru: {confidence:.0%}")
        lines.append("")
        lines.append("NEDEN SECILDI:")
        lines.append(f"  {selection_reason}")
        lines.append("")
        lines.append("NEDEN YUKSELECEK:")
        lines.append(f"  {rise_reason}")
        lines.append("")
        lines.append("ACIKLAMA:")
        lines.append("  Bu sinyal YTD degil, belirli tarih araligi (14 gunluk) analizidir.")
        lines.append("")
        if chart_path:
            lines.append("GRAFIK: " + chart_path)
        if table_md:
            lines.append("TABLO:")
            lines.append(table_md)
        lines.append("")
        lines.append("#Borsa #NASDAQ #" + ticker + " #TekHisse #Yatirim")
        lines.append("=" * 50)
        return "\n".join(lines)

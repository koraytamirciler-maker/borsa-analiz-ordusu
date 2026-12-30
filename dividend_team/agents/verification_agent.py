"""
Verification Agent - Temettu Takimi

Is basinda:
- Tum gecmis islemlerin dogruluğunu teyit eder
- Piyasa tarihcesini kontrol eder
- Tahminlerin tutma oranini hesaplar
- Verilen tarihlerde gerceklestigi durumunu cikarir
- Gunluk text raporlari icin gerekli veriyi hazirlar
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional

import logging

from .base import BaseDividendAgent, DividendResult, DividendAgentStatus
from ..config import USE_MOCK_DATA

logger = logging.getLogger(__name__)


class VerificationAgent(BaseDividendAgent):
    """Gecmis islem dogrulama ve tahmin basarisi ajani."""

    def __init__(self, use_mock_data: bool = USE_MOCK_DATA):
        super().__init__("Dogrulama Ajani", use_mock_data=use_mock_data)

    def _execute(self, context: Dict[str, Any]) -> DividendResult:
        # Gecmis tahminler ve sonuclar
        predictions = self._get_historical_predictions()
        market_history = self._get_market_history()

        # Tahmin basarisi (hit rate)
        total = len(predictions)
        realized = sum(1 for p in predictions if p.get("realized", False))
        hit_rate = (realized / total * 100) if total > 0 else 0.0

        # Gunluk durum: bugun veya dun verilen tahminler gerceklesmis mi?
        today = datetime.now().strftime("%d.%m.%Y")
        recent_checks = []
        for p in predictions:
            pred_date = p.get("date", "")
            target_date = p.get("target_date", "")
            if pred_date == today or target_date == today:
                recent_checks.append({
                    "ticker": p.get("ticker", "-"),
                    "prediction": p.get("prediction", "-"),
                    "realized": p.get("realized", False),
                    "actual_price": p.get("actual_price", 0),
                    "predicted_price": p.get("predicted_price", 0),
                })

        confidence = min(0.90, 0.5 + hit_rate / 100)

        summary = (
            f"Tahmin basarisi: %{hit_rate:.1f} | Toplam: {total} | "
            f"Gerceklestiren: {realized} | Bugun kontrol: {len(recent_checks)}"
        )

        return DividendResult(
            agent_name=self.name,
            timestamp=datetime.now(),
            status=DividendAgentStatus.COMPLETED,
            data={
                "predictions": predictions,
                "market_history": market_history,
                "hit_rate_percent": round(hit_rate, 2),
                "total_predictions": total,
                "realized_count": realized,
                "recent_checks": recent_checks,
                "today": today,
            },
            summary=summary,
            confidence=confidence,
            metadata={"verification_type": "historical_accuracy"},
        )

    def _get_historical_predictions(self) -> List[Dict[str, Any]]:
        if self.use_mock_data:
            return [
                {"ticker": "AAPL", "date": "01.12.2026", "target_date": "15.12.2026",
                 "prediction": "Yukselis", "predicted_price": 195.0,
                 "actual_price": 197.5, "realized": True},
                {"ticker": "MSFT", "date": "05.12.2026", "target_date": "20.12.2026",
                 "prediction": "Dusus", "predicted_price": 380.0,
                 "actual_price": 385.0, "realized": False},
                {"ticker": "JNJ", "date": "10.12.2026", "target_date": "25.12.2026",
                 "prediction": "Yukselis", "predicted_price": 165.0,
                 "actual_price": 166.0, "realized": True},
                {"ticker": "PG", "date": "12.12.2026", "target_date": "27.12.2026",
                 "prediction": "Yukselis", "predicted_price": 155.0,
                 "actual_price": 153.0, "realized": False},
            ]
        # Gercek veri kaynagi buraya entegre edilecek
        return []

    def _get_market_history(self) -> Dict[str, Any]:
        if self.use_mock_data:
            return {
                "period": "Son 2 yil",
                "avg_annual_return": 8.5,
                "max_drawdown": -12.3,
                "volatility": 15.2,
            }
        return {}

    def get_daily_verification_text(self) -> str:
        """Kullanicidan gunde bir kere istenen gunluk text metni."""
        res = self.last_result
        if res is None:
            return "Dogrulama ajani henuz calistirilmadi."

        data = res.data
        lines = []
        lines.append("=" * 50)
        lines.append("GUNLUK DOGRULAMA RAPORU - TEMETTU TAKIMI")
        lines.append(f"Tarih: {data.get('today', '-')}")
        lines.append("=" * 50)
        lines.append("")
        lines.append(f"Tahmin Basarisi (Hit Rate): %{data.get('hit_rate_percent', 0):.1f}")
        lines.append(f"Toplam Tahmin: {data.get('total_predictions', 0)}")
        lines.append("Gerceklestiren: " + str(data.get('realized_count', 0)))
        lines.append("")

        checks = data.get("recent_checks", [])
        if checks:
            lines.append("BUGUN KONTROL EDILEN TAHMINLER:")
            for c in checks:
                durum = "GERCEKLESTI" if c.get("realized") else "GEREKCELESTI"
                lines.append(
                    f"  - {c.get('ticker', '-')}: {c.get('prediction', '-')} "
                    f"(Tahmin: ${c.get('predicted_price', 0):,.2f} | "
                    f"Gercek: ${c.get('actual_price', 0):,.2f}) -> {durum}"
                )
        else:
            lines.append("Bugun kontrol icin tahmin yok.")

        lines.append("")
        lines.append("Bu raporu kullanicilara hatirlatma olarak paylasabilirsiniz.")
        lines.append("=" * 50)
        return "\n".join(lines)

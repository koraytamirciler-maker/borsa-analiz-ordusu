"""
Realization Agent - Tahmin Gerceklestirme Bildirimi

Is basinda:
- Gecmis tahminlerin bugun (veya hedef tarihte) gerçeklesip gerçeklesmedigini kontrol eder
- "Bu tarihte bu gerçekleşti" mesajini uretir
- Her PC acildiginda calismali (baslangic gorevi ile)
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any, Dict, List

import logging

from .base import BaseDividendAgent, DividendResult, DividendAgentStatus

logger = logging.getLogger(__name__)


class RealizationAgent(BaseDividendAgent):
    """Gecmis tahminlerin gerceklesmesini kontrol eden ajan."""

    def __init__(self, use_mock_data: bool = True):
        super().__init__("Gerceklestirme Ajani", use_mock_data=use_mock_data)

    def _execute(self, context: Dict[str, Any]) -> DividendResult:
        # Gecmis tahminleri al (verification ajani ile birlestirilebilir)
        predictions = self._get_all_predictions()

        today = datetime.now().strftime("%d.%m.%Y")
        today_date = datetime.now().date()

        realizations: List[Dict[str, Any]] = []

        for p in predictions:
            target_date_str = p.get("target_date", "")
            if not target_date_str:
                continue

            try:
                target_date = datetime.strptime(target_date_str, "%d.%m.%Y").date()
            except ValueError:
                continue

            # Hedef tarihe gelindi mi? (bugun veya gecmis)
            if target_date <= today_date:
                # Simülasyon: mock olarak gerceklesme durumu
                # Gercekte piyasa verisiyle karsilastirilmali
                realized = p.get("realized", False)
                actual_price = p.get("actual_price", 0)

                realizations.append({
                    "ticker": p.get("ticker", "-"),
                    "prediction_date": p.get("date", "-"),
                    "target_date": target_date_str,
                    "prediction": p.get("prediction", "-"),
                    "predicted_price": p.get("predicted_price", 0),
                    "actual_price": actual_price,
                    "realized": realized,
                    "days_passed": (today_date - target_date).days,
                })

        has_realizations = len(realizations) > 0

        summary = (
            f"Gerceklestirme kontrolu: {len(realizations)} adet hedef tarihe gelmis tahmin | "
            f"Gerceklenen: {sum(1 for r in realizations if r.get('realized'))}"
        )

        return DividendResult(
            agent_name=self.name,
            timestamp=datetime.now(),
            status=DividendAgentStatus.COMPLETED,
            data={
                "realizations": realizations,
                "has_realizations": has_realizations,
                "today": today,
                "total_checks": len(realizations),
                "realized_count": sum(1 for r in realizations if r.get("realized")),
            },
            summary=summary,
            confidence=0.80,
            metadata={"check_type": "prediction_accuracy_daily"},
        )

    def _get_all_predictions(self) -> List[Dict[str, Any]]:
        if self.use_mock_data:
            return [
                {"ticker": "JNJ", "date": "01.12.2026", "target_date": "15.12.2026",
                 "prediction": "Yukselis", "predicted_price": 170.0, "actual_price": 172.50, "realized": True},
                {"ticker": "PG", "date": "05.12.2026", "target_date": "19.12.2026",
                 "prediction": "Yukselis", "predicted_price": 155.0, "actual_price": 154.00, "realized": False},
                {"ticker": "KO", "date": "10.12.2026", "target_date": "24.12.2026",
                 "prediction": "Yukselis", "predicted_price": 63.0, "actual_price": 63.50, "realized": True},
                {"ticker": "VZ", "date": "12.12.2026", "target_date": "26.12.2026",
                 "prediction": "Dusus", "predicted_price": 38.0, "actual_price": 39.50, "realized": False},
            ]
        return []

    def get_realization_text(self) -> str:
        """Kullanici icin gunluk gerceklesme texti."""
        res = self.last_result
        if res is None:
            return "Gerceklestirme ajani henuz calistirilmadi."

        data = res.data
        lines: List[str] = []
        lines.append("═══════════════════════════════════════════")
        lines.append("📋 BU TARIHTE BU GERCEKLESTI - TAHMIN DOGRULAMA")
        lines.append(f"Tarih: {data.get('today', '-')}")
        lines.append("═══════════════════════════════════════════")
        lines.append("")

        checks = data.get("realizations", [])
        if not checks:
            lines.append("Bugun veya onceki gunlerde kontrol icin hedef tarihe gelmis tahmin yok.")
        else:
            for c in checks:
                durum = "✅ GERCEKLESTI" if c.get("realized") else "❌ GERCEKLESEMEDI"
                lines.append(f"Hisse: ${c.get('ticker', '-')}")
                lines.append(f"  Tahmin Tarihi: {c.get('prediction_date', '-')}")
                lines.append(f"  Hedef Tarihi: {c.get('target_date', '-')}")
                lines.append(f"  Tahmin: {c.get('prediction', '-')} -> ${c.get('predicted_price', 0):,.2f}")
                lines.append(f"  Geciken Gun: {c.get('days_passed', 0)} gun")
                lines.append(f"  Gerceklesen Fiyat: ${c.get('actual_price', 0):,.2f}")
                lines.append(f"  Durum: {durum}")
                lines.append("")

        lines.append(f"Toplam Kontrol: {data.get('total_checks', 0)} | Gerceklenen: {data.get('realized_count', 0)}")
        lines.append("")
        lines.append("Bu bildirimi kullanicilara paylasabilirsiniz.")
        lines.append("═══════════════════════════════════════════")
        return "\n".join(lines)

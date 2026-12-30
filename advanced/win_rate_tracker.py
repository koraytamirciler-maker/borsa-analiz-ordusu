"""
Kazanma Orani Takibi (Win Rate Tracker)

Gecmis tahminlerin tutup tutmadigini kaydeder ve kazanma orani hesaplar.
JSON dosyasinda saklanir, zamanla performans gosterilir.
"""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

import logging

import config as cfg

logger = logging.getLogger(__name__)

DATA_FILE = cfg.DATA_DIR / "kazanma_orani.json"


class WinRateTracker:
    """Tahmin kazanma oranini takip eder."""

    def __init__(self):
        self.data_file = DATA_FILE
        self.data_file.parent.mkdir(parents=True, exist_ok=True)
        self.records = self._load()

    def _load(self) -> List[Dict[str, Any]]:
        if self.data_file.exists():
            try:
                return json.loads(self.data_file.read_text(encoding="utf-8"))
            except Exception:  # noqa: BLE001
                return []
        return []

    def _save(self) -> None:
        self.data_file.write_text(
            json.dumps(self.records, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    def add_prediction(
        self,
        ticker: str,
        prediction: str,
        entry_price: float,
        target_price: float,
        entry_date: str,
        target_date: str,
        concept: str = "2_hafta_3_yuzde",
    ) -> Dict[str, Any]:
        """Yeni tahmin kaydeder."""
        record = {
            "id": len(self.records) + 1,
            "ticker": ticker,
            "prediction": prediction,
            "entry_price": entry_price,
            "target_price": target_price,
            "entry_date": entry_date,
            "target_date": target_date,
            "concept": concept,
            "status": "BEKLIYOR",
            "actual_price": None,
            "realized": None,
            "created_at": datetime.now().isoformat(),
        }
        self.records.append(record)
        self._save()
        return record

    def check_realizations(self) -> List[Dict[str, Any]]:
        """
        Hedef tarihe gelmis tahminleri kontrol eder.
        Gercek fiyatla karsilastirir.
        """
        if not HAS_YFINANCE:
            return []

        today = datetime.now().date()
        updated = []

        for rec in self.records:
            if rec.get("status") != "BEKLIYOR":
                continue
            try:
                target = datetime.strptime(rec["target_date"], "%d.%m.%Y").date()
            except ValueError:
                continue

            if target > today:
                continue  # Henuz gelmedi

            # Gercek fiyati al
            try:
                tk = yf.Ticker(rec["ticker"])
                hist = tk.history(period="5d")
                if hist.empty:
                    continue
                actual = float(hist["Close"].iloc[-1])
            except Exception:  # noqa: BLE001
                continue

            entry = rec["entry_price"]
            target_price = rec["target_price"]
            prediction = rec["prediction"].upper()

            # Gerceklesme kontrolu
            if "YUKSELIS" in prediction or "AL" in prediction:
                realized = actual >= target_price
            else:
                realized = actual <= target_price

            rec["actual_price"] = round(actual, 2)
            rec["realized"] = realized
            rec["status"] = "GERCEKLESTI" if realized else "GERCEKLESMEDI"
            rec["checked_at"] = datetime.now().isoformat()
            updated.append(rec)

        if updated:
            self._save()

        return updated

    def get_stats(self) -> Dict[str, Any]:
        """Kazanma orani istatistikleri."""
        total = len(self.records)
        checked = [r for r in self.records if r.get("status") in ("GERCEKLESTI", "GERCEKLESMEDI")]
        wins = [r for r in checked if r.get("realized")]
        win_rate = (len(wins) / len(checked) * 100) if checked else 0.0

        # Kavram bazli
        concepts: Dict[str, Dict[str, int]] = {}
        for r in checked:
            c = r.get("concept", "diger")
            if c not in concepts:
                concepts[c] = {"total": 0, "wins": 0}
            concepts[c]["total"] += 1
            if r.get("realized"):
                concepts[c]["wins"] += 1

        return {
            "total_predictions": total,
            "checked": len(checked),
            "wins": len(wins),
            "losses": len(checked) - len(wins),
            "win_rate_percent": round(win_rate, 1),
            "pending": total - len(checked),
            "by_concept": concepts,
        }

    def format_stats_text(self) -> str:
        """Istatistikleri tweet metnine cevirir."""
        s = self.get_stats()
        lines = []
        lines.append("KAZANMA ORANI RAPORU")
        lines.append(f"Toplam Tahmin: {s['total_predictions']}")
        lines.append(f"Kontrol Edilen: {s['checked']}")
        lines.append(f"Kazanan: {s['wins']} | Kaybeden: {s['losses']}")
        lines.append(f"KAZANMA ORANI: %{s['win_rate_percent']}")
        lines.append(f"Bekleyen: {s['pending']}")
        lines.append("")
        lines.append("Tahminlerimiz gercektir, YTD degildir.")
        lines.append("#Borsa #KazanmaOrani #Yatirim")
        return "\n".join(lines)


try:
    import yfinance as yf
    HAS_YFINANCE = True
except ImportError:
    HAS_YFINANCE = False

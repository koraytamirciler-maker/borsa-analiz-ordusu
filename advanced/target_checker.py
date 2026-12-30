"""
Hedef Kontrol Modulu (Target Hit Checker)

Her gun yayinlanan hisseleri kontrol eder:
- %1 kar yakalandi mi? -> Bildirim gonder
- %3 hedefe ulasti mi? -> Bildirim gonder
- Dashboard'da gozukur
"""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

import logging

import config as cfg

logger = logging.getLogger(__name__)

# Kayit dosyalari
TARGETS_FILE = cfg.DATA_DIR / "hedef_kontrol.json"
ALERTS_FILE = cfg.DATA_DIR / "hedef_bildirimleri.json"

try:
    import yfinance as yf
    HAS_YFINANCE = True
except ImportError:
    HAS_YFINANCE = False


class TargetChecker:
    """Yayinlanan hisselerin hedeflerini kontrol eder."""

    def __init__(self):
        self.targets_file = TARGETS_FILE
        self.alerts_file = ALERTS_FILE
        self.targets_file.parent.mkdir(parents=True, exist_ok=True)
        self.targets = self._load_json(self.targets_file, [])
        self.alerts = self._load_json(self.alerts_file, [])

    def _load_json(self, path: Path, default):
        if path.exists():
            try:
                return json.loads(path.read_text(encoding="utf-8"))
            except Exception:  # noqa: BLE001
                return default
        return default

    def _save_json(self, path: Path, data) -> None:
        path.write_text(
            json.dumps(data, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    def register_prediction(
        self,
        ticker: str,
        entry_price: float,
        target_price: float,
        entry_date: str,
        exit_date: str,
        tweet_type: str = "borsa",
    ) -> Dict[str, Any]:
        """Yeni bir tahmin kaydeder (hedef kontrolu icin)."""
        record = {
            "id": len(self.targets) + 1,
            "ticker": ticker,
            "entry_price": entry_price,
            "target_price": target_price,
            "target_pct": round(((target_price - entry_price) / entry_price) * 100, 2)
            if entry_price > 0 else 3.0,
            "entry_date": entry_date,
            "exit_date": exit_date,
            "tweet_type": tweet_type,
            "status": "BEKLIYOR",
            "hit_1pct": False,
            "hit_target": False,
            "max_price": entry_price,
            "registered_at": datetime.now().isoformat(),
            "checked_at": None,
        }
        self.targets.append(record)
        self._save_json(self.targets_file, self.targets)
        logger.info("Tahmin kaydedildi: %s (Hedef: %s)", ticker, target_price)
        return record

    def check_all_targets(self) -> Dict[str, Any]:
        """
        Tum bekleyen tahminleri kontrol eder.
        %1 kar veya hedef yakalandiysa bildirim olusturur.
        """
        results = {
            "checked": 0,
            "hit_1pct": [],
            "hit_target": [],
            "alerts": [],
        }

        if not HAS_YFINANCE:
            logger.warning("yfinance yok, hedef kontrolu yapilamiyor.")
            return results

        today = datetime.now().date()
        new_alerts = []

        for rec in self.targets:
            if rec.get("status") in ("GERCEKLESTI", "GERCEKLESMEDI"):
                continue

            # Cikis tarihi henuz gelmediyse de kontrol et (%1 erken yakalanabilir)
            try:
                exit_dt = datetime.strptime(rec.get("exit_date", ""), "%d.%m.%Y").date()
            except ValueError:
                exit_dt = None

            # Guncel fiyati al
            current = self._get_current_price(rec["ticker"])
            if current is None:
                continue

            results["checked"] += 1

            entry = rec["entry_price"]
            target = rec["target_price"]
            if entry <= 0:
                continue

            current_return_pct = ((current - entry) / entry) * 100

            # Maksimum fiyati guncelle
            if current > rec.get("max_price", entry):
                rec["max_price"] = current

            # %1 KONTROLU
            if not rec.get("hit_1pct") and current_return_pct >= 1.0:
                rec["hit_1pct"] = True
                alert = {
                    "type": "HEDEF_1_YUZDE",
                    "ticker": rec["ticker"],
                    "entry_price": entry,
                    "current_price": current,
                    "return_pct": round(current_return_pct, 2),
                    "message": (
                        f"HEDEF YAKALANDI! ${rec['ticker']} %{current_return_pct:.2f} "
                        f"kar getirdi (Giris: ${entry:,.2f} -> Simdi: ${current:,.2f})"
                    ),
                    "time": datetime.now().isoformat(),
                    "read": False,
                }
                new_alerts.append(alert)
                results["hit_1pct"].append(alert)
                logger.info("%%1 HEDEF YAKALANDI: %s (+%.2f%%)",
                            rec["ticker"], current_return_pct)

            # %3 HEDEF KONTROLU (veya tahminin kendi hedefi)
            if not rec.get("hit_target") and current_return_pct >= rec.get("target_pct", 3.0):
                rec["hit_target"] = True
                rec["status"] = "HEDEF_YAKALANDI"
                alert = {
                    "type": "HEDEF_YAKALANDI",
                    "ticker": rec["ticker"],
                    "entry_price": entry,
                    "current_price": current,
                    "return_pct": round(current_return_pct, 2),
                    "message": (
                        f"ANA HEDEF YAKALANDI! ${rec['ticker']} %{current_return_pct:.2f} "
                        f"(Hedef: %{rec.get('target_pct', 3.0)}) | "
                        f"Giris: ${entry:,.2f} -> Simdi: ${current:,.2f}"
                    ),
                    "time": datetime.now().isoformat(),
                    "read": False,
                }
                new_alerts.append(alert)
                results["hit_target"].append(alert)
                logger.info("ANA HEDEF YAKALANDI: %s (+%.2f%%)",
                            rec["ticker"], current_return_pct)

            # Cikis tarihi gectiyse ve hedef yoksa
            if exit_dt and today > exit_dt and rec.get("status") == "BEKLIYOR":
                rec["status"] = "SURE_DOLDU"
                rec["final_return_pct"] = round(current_return_pct, 2)
                if current_return_pct > 0:
                    alert = {
                        "type": "SURE_DOLDU_POZITIF",
                        "ticker": rec["ticker"],
                        "entry_price": entry,
                        "current_price": current,
                        "return_pct": round(current_return_pct, 2),
                        "message": (
                            f"SURE DOLDU: ${rec['ticker']} %{current_return_pct:.2f} "
                            f"ile kapandi (Pozitif!)"
                        ),
                        "time": datetime.now().isoformat(),
                        "read": False,
                    }
                    new_alerts.append(alert)
                    results["alerts"].append(alert)

            rec["checked_at"] = datetime.now().isoformat()
            rec["last_price"] = current
            rec["last_return_pct"] = round(current_return_pct, 2)

        # Bildirimleri kaydet
        if new_alerts:
            self.alerts.extend(new_alerts)
            self._save_json(self.alerts_file, self.alerts)

        # Guncel durumu kaydet
        self._save_json(self.targets_file, self.targets)

        return results

    def _get_current_price(self, ticker: str) -> Optional[float]:
        """Guncel fiyati alir - TEYITLI (coklu kaynak)."""
        # Once teyitli fiyat motorunu dene
        try:
            from .price_engine import get_verified_price_simple
            price, _ = get_verified_price_simple(ticker)
            if price > 0:
                return price
        except Exception:  # noqa: BLE001
            pass

        # Fallback: yfinance
        try:
            tk = yf.Ticker(ticker)
            hist = tk.history(period="2d")
            if hist.empty:
                return None
            return float(hist["Close"].iloc[-1])
        except Exception as exc:  # noqa: BLE001
            logger.debug("%s fiyat alinamadi: %s", ticker, exc)
            return None

    def get_unread_alerts(self) -> List[Dict[str, Any]]:
        """Okunmamis bildirimleri dondurur."""
        return [a for a in self.alerts if not a.get("read")]

    def mark_alerts_read(self) -> None:
        """Tum bildirimleri okundu olarak isaretler."""
        for a in self.alerts:
            a["read"] = True
        self._save_json(self.alerts_file, self.alerts)

    def get_active_targets(self) -> List[Dict[str, Any]]:
        """Aktif (bekleyen) hedefleri dondurur."""
        return [t for t in self.targets if t.get("status") == "BEKLIYOR"]

    def get_summary(self) -> Dict[str, Any]:
        """Ozet istatistikler."""
        total = len(self.targets)
        hit_1 = sum(1 for t in self.targets if t.get("hit_1pct"))
        hit_target = sum(1 for t in self.targets if t.get("hit_target"))
        pending = sum(1 for t in self.targets if t.get("status") == "BEKLIYOR")

        return {
            "total": total,
            "hit_1pct_count": hit_1,
            "hit_target_count": hit_target,
            "pending": pending,
            "unread_alerts": len(self.get_unread_alerts()),
        }

    def format_alerts_text(self) -> str:
        """Bildirimleri metin formatina cevirir."""
        alerts = self.get_unread_alerts()
        if not alerts:
            return ""

        lines = ["YENI HEDEF BILDIRIMLERI:", ""]
        for a in alerts[-5:]:  # Son 5 bildirim
            lines.append(f"  * {a.get('message', '')}")
        return "\n".join(lines)

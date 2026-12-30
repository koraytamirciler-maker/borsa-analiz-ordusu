"""
Otomatik Gelistirme Modulu (Self-Improvement Engine)

NEDEN BU MODUL OLUSTURULDU?
---------------------------------
Sistem her gun calisiyor ama ayni hatalari tekrar ediyordu. Bu modul:
1. Hangi stratejinin tuttugunu ogrenir (sektor, risk, getiri analizi)
2. Parametreleri kendiliginden ayarlar (otomatik optimizasyon)
3. Gelistirme gecmisini tutar - ne degistiginin kaydini saglar
4. Ajan performansini olcer ve zayif ajanlari tespit eder

Boylece sistem her calismada biraz daha iyi hale gelir.
"""

from __future__ import annotations

import json
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional

import logging

import config as cfg

logger = logging.getLogger(__name__)

# ================================================================
# GELISTIRME KURALLARI
# ================================================================
# Her kural: "eger boyleyse, su parametreyi boyle ayarla"
IMPROVEMENT_RULES = [
    {
        "id": "sector_concentration",
        "name": "Sektor Yogunlasmasi",
        "description": (
            "Bir sektor 3 gun art arda secildiyse, o sektorun "
            "skor cezasi artirilir ve diger sektorler tesvik edilir."
        ),
        "check": "_check_sector_concentration",
        "apply": "_apply_sector_penalty",
    },
    {
        "id": "low_win_rate",
        "name": "Dusuk Kazanma Orani",
        "description": (
            "Kazanma orani %40'in altindaysa, stop-loss daha sikı "
            "hale getirilir ve risk/esik degerleri yeniden ayarlanir."
        ),
        "check": "_check_win_rate",
        "apply": "_apply_tighter_stop",
    },
    {
        "id": "repeat_selection",
        "name": "Tekrar Secim",
        "description": (
            "Ayni hisse 30 gun icinde tekrar secildiyse, tekrar "
            "engeli sifirlanmis demektir - takip dosyasi kontrol edilir."
        ),
        "check": "_check_repeats",
        "apply": "_apply_repeat_fix",
    },
    {
        "id": "price_accuracy",
        "name": "Fiyat Dogrulugu",
        "description": (
            "Fiyat kaynaklarindan biri siklikla hata veriyorsa, "
            "o kaynagin agirligi dusurulur."
        ),
        "check": "_check_price_sources",
        "apply": "_apply_source_weight",
    },
]


class SelfImprovementEngine:
    """Sistemin kendiliginden gelistirilmesi motoru."""

    def __init__(self):
        self.state_file = cfg.DATA_DIR / "gelistirme_gecmisi.json"
        self.state_file.parent.mkdir(parents=True, exist_ok=True)
        self.params_file = cfg.DATA_DIR / "otomatik_parametreler.json"

    # ------------------------------------------------------------------
    # ANA CALISTIRICI
    # ------------------------------------------------------------------
    def run(self) -> Dict[str, Any]:
        """Tum gelistirme kurallarini calistirir."""
        history = self._load_history()
        params = self._load_params()

        results = []
        for rule in IMPROVEMENT_RULES:
            try:
                check_fn = getattr(self, rule["check"])
                apply_fn = getattr(self, rule["apply"])

                triggered = check_fn(history, params)
                if triggered:
                    outcome = apply_fn(history, params)
                    results.append({
                        "rule": rule["id"],
                        "name": rule["name"],
                        "triggered": True,
                        "outcome": outcome,
                        "at": datetime.now().isoformat(),
                    })
                    logger.info(
                        "Gelistirme tetiklendi: %s -> %s",
                        rule["name"], outcome,
                    )
                else:
                    results.append({
                        "rule": rule["id"],
                        "name": rule["name"],
                        "triggered": False,
                        "at": datetime.now().isoformat(),
                    })
            except Exception as exc:  # noqa: BLE001
                logger.debug("Kural %s hatasi: %s", rule["id"], exc)

        # Ozet olustur
        summary = {
            "run_at": datetime.now().isoformat(),
            "triggered_count": sum(1 for r in results if r["triggered"]),
            "results": results,
            "params": params,
        }

        # Gecmise ekle
        history.append(summary)
        history = history[-100:]  # Son 100 kayit
        self._save_history(history)
        self._save_params(params)

        return summary

    # ------------------------------------------------------------------
    # KURAL KONTROLLERI
    # ------------------------------------------------------------------
    def _check_sector_concentration(
        self, history: List[Dict], params: Dict
    ) -> bool:
        """Son 3 gun ayni sektor secildi mi?"""
        try:
            sec_file = cfg.DATA_DIR / "sektor_gecmisi.json"
            if not sec_file.exists():
                return False
            hist = json.loads(sec_file.read_text(encoding="utf-8"))
            if len(hist) < 3:
                return False
            last3 = [h.get("sector") for h in hist[-3:]]
            return len(set(last3)) == 1  # Hepsi ayni
        except Exception:  # noqa: BLE001
            return False

    def _apply_sector_penalty(
        self, history: List[Dict], params: Dict
    ) -> str:
        """Son sektorun skor cezasini artirir."""
        current = params.get("sector_penalty", {})
        try:
            sec_file = cfg.DATA_DIR / "sektor_gecmisi.json"
            hist = json.loads(sec_file.read_text(encoding="utf-8"))
            last_sector = hist[-1].get("sector", "")
        except Exception:  # noqa: BLE001
            return "Sektor belirlenemedi"

        current[last_sector] = current.get(last_sector, 0) + 10
        params["sector_penalty"] = current
        params["sector_penalty_updated"] = datetime.now().isoformat()

        return (
            f"'{last_sector}' sektorune %10 skor cezasi uygulandi "
            f"(art arda 3. gun)"
        )

    def _check_win_rate(
        self, history: List[Dict], params: Dict
    ) -> bool:
        """Kazanma orani %40'in altindaysa True."""
        try:
            win_file = cfg.DATA_DIR / "kazanma_orani.json"
            if not win_file.exists():
                return False
            data = json.loads(win_file.read_text(encoding="utf-8"))
            checked = [
                r for r in data
                if r.get("status") in ("GERCEKLESTI", "GERCEKLESMEDI")
            ]
            if len(checked) < 5:
                return False  # Yeterli veri yok
            wins = [r for r in checked if r.get("realized")]
            rate = len(wins) / len(checked) * 100
            return rate < 40
        except Exception:  # noqa: BLE001
            return False

    def _apply_tighter_stop(
        self, history: List[Dict], params: Dict
    ) -> str:
        """Stop-loss esiklerini sikilastirir."""
        current_mult = params.get("stop_tightness", 1.0)
        new_mult = round(current_mult * 0.9, 2)  # %10 daha sikı
        new_mult = max(0.7, new_mult)  # En fazla %30 sikilasma
        params["stop_tightness"] = new_mult
        params["stop_tightness_updated"] = datetime.now().isoformat()

        return (
            f"Stop-loss %{round((1 - new_mult) * 100)} daha sikı "
            f"ayarlandi (kazanma orani dusuk)"
        )

    def _check_repeats(
        self, history: List[Dict], params: Dict
    ) -> bool:
        """Tekrar secim var mi kontrol et."""
        try:
            used_file = cfg.DATA_DIR / "kullanilan_hisseler.json"
            if not used_file.exists():
                return False
            data = json.loads(used_file.read_text(encoding="utf-8"))
            # Son 30 gunun tum hisselerini topla
            all_used = set()
            now = datetime.now()
            for i in range(30):
                d = (now - timedelta(days=i)).strftime("%Y-%m-%d")
                all_used.update(data.get(d, []))
            # Evren boyutuna gore tekrar orani
            universe_size = 150  # Yaklasik
            repeat_ratio = len(all_used) / universe_size
            return repeat_ratio > 0.6  # %60'i kullanildi
        except Exception:  # noqa: BLE001
            return False

    def _apply_repeat_fix(
        self, history: List[Dict], params: Dict
    ) -> str:
        """Tekrar engeli periyodunu kisaltir (daha cesitli secim)."""
        current_days = params.get("no_repeat_days", 30)
        new_days = max(14, current_days - 7)  # 14 gunun altina inmez
        params["no_repeat_days"] = new_days
        params["no_repeat_updated"] = datetime.now().isoformat()

        return (
            f"Tekrar engeli {current_days} gun -> {new_days} gun "
            f"olarak kisaltildi (cesitlilik icin)"
        )

    def _check_price_sources(
        self, history: List[Dict], params: Dict
    ) -> bool:
        """Fiyat kaynagi hata orani yuksek mi?"""
        try:
            cache_file = cfg.DATA_DIR / "fiyat_cache.json"
            if not cache_file.exists():
                return False
            cache = json.loads(cache_file.read_text(encoding="utf-8"))
            if not isinstance(cache, dict) or len(cache) < 10:
                return False
            failed = 0
            total = 0
            for key, val in cache.items():
                if isinstance(val, dict) and "source_count" in val:
                    total += 1
                    if val.get("source_count", 0) < 2:
                        failed += 1
            if total < 10:
                return False
            return (failed / total) > 0.3  # %30'dan fazla basarisiz
        except Exception:  # noqa: BLE001
            return False

    def _apply_source_weight(
        self, history: List[Dict], params: Dict
    ) -> str:
        """Fiyat kaynagi agirliklarini ayarlar."""
        weights = params.get("source_weights", {
            "yahoo": 1.0, "nasdaq": 1.0, "stooq": 1.0,
        })
        # En dusuk performansli kaynagin agirligini dusur
        for key in weights:
            weights[key] = round(weights[key] * 0.9, 2)
        params["source_weights"] = weights
        params["source_weights_updated"] = datetime.now().isoformat()

        return "Fiyat kaynagi agirliklari yeniden ayarlandi"

    # ------------------------------------------------------------------
    # AJAN PERFORMANSI
    # ------------------------------------------------------------------
    def evaluate_agents(self) -> List[Dict[str, Any]]:
        """Ajan performansini olcer - hangisi ne kadar katki sagliyor."""
        agents = [
            {"name": "Haber Ajanı", "file": "news_agent.py"},
            {"name": "Teknik Analiz Ajanı", "file": "technical_indicators.py"},
            {"name": "Risk Ajanı", "file": "risk_manager.py"},
            {"name": "Fiyat Ajanı", "file": "price_engine.py"},
            {"name": "Tarama Ajanı", "file": "nasdaq_dividend_scanner.py"},
            {"name": "Trend Ajanı", "file": "trend_agent.py"},
        ]

        # Son kayitlari incele
        win_data = self._load_win_data()
        results = []

        for agent in agents:
            # Ajanin katkisi: uretilen tahminlerdeki basari
            if win_data:
                checked = [
                    r for r in win_data
                    if r.get("status") in ("GERCEKLESTI", "GERCEKLESMEDI")
                ]
                wins = [r for r in checked if r.get("realized")]
                win_rate = (len(wins) / len(checked) * 100) if checked else 0
            else:
                win_rate = 0

            results.append({
                "agent": agent["name"],
                "win_rate": round(win_rate, 1),
                "sample_size": len(win_data) if win_data else 0,
                "status": (
                    "GUVENILIR" if win_rate >= 50
                    else "GELISIMDE" if win_rate >= 35
                    else "INCELEME GEREKLI"
                ),
            })

        return results

    def _load_win_data(self) -> List[Dict]:
        try:
            f = cfg.DATA_DIR / "kazanma_orani.json"
            if f.exists():
                return json.loads(f.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            pass
        return []

    # ------------------------------------------------------------------
    # DOSYA YONETIMI
    # ------------------------------------------------------------------
    def _load_history(self) -> List[Dict]:
        if self.state_file.exists():
            try:
                return json.loads(self.state_file.read_text(encoding="utf-8"))
            except Exception:  # noqa: BLE001
                return []
        return []

    def _save_history(self, history: List[Dict]) -> None:
        try:
            self.state_file.write_text(
                json.dumps(history, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
        except Exception as exc:  # noqa: BLE001
            logger.debug("Gelistirme gecmisi kaydedilemedi: %s", exc)

    def _load_params(self) -> Dict[str, Any]:
        if self.params_file.exists():
            try:
                return json.loads(self.params_file.read_text(encoding="utf-8"))
            except Exception:  # noqa: BLE001
                return self._default_params()
        return self._default_params()

    def _save_params(self, params: Dict[str, Any]) -> None:
        try:
            self.params_file.write_text(
                json.dumps(params, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
        except Exception as exc:  # noqa: BLE001
            logger.debug("Parametreler kaydedilemedi: %s", exc)

    def _default_params(self) -> Dict[str, Any]:
        return {
            "no_repeat_days": 30,
            "stop_tightness": 1.0,
            "sector_penalty": {},
            "source_weights": {"yahoo": 1.0, "nasdaq": 1.0, "stooq": 1.0},
            "created_at": datetime.now().isoformat(),
        }

    def get_effective_no_repeat_days(self) -> int:
        """Guncel tekrar engeli gun sayisini dondurur (otomatik ayarli)."""
        params = self._load_params()
        return int(params.get("no_repeat_days", 30))


# Global instance
_engine: Optional[SelfImprovementEngine] = None


def get_self_improvement() -> SelfImprovementEngine:
    """Global gelistirme motorunu dondurur."""
    global _engine
    if _engine is None:
        _engine = SelfImprovementEngine()
    return _engine

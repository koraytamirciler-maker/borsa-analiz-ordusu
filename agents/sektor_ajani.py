"""
Sektor Guc Ajanı (Sector Power Agent)

NEDEN OLUSTURULDU?
---------------------------------
`advanced/sector_analyzer.py` sector ETF'lerini analiz ediyordu ama
hicbir secici bunu okumuyordu. Sektor analizi sadece raporda duruyordu.

Bu ajan:
- XLK/XLV/XLE... sector ETF'lerinden GUC siralamasi uretir (gercek veri)
- 12 saatlik onbellek kullanir (her calismada 11 ETF cekmez)
- Secicilere "guclu sektor +bonus / zayif sektor -bonus" verir
- "NEDEN SECILDI" metnine kanitli sektor cumlesi yazar

SEKTOR ESLESMESI:
  Se secici adi (Saglik, Tuketici, Gida, Iletisim...) -> dogru ETF
"""

from __future__ import annotations

import json
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import logging

# Dogrudan calistirildiginda kok dizini yola ekle
if __package__ in (None, ""):
    import sys as _sys

    _sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import config as cfg

logger = logging.getLogger(__name__)

CACHE_FILE = cfg.DATA_DIR / "sektor_guc.json"
CACHE_HOURS = 12

# Secici sektor adi -> sector ETF
CANONICAL_ETF: Dict[str, Optional[str]] = {
    "Teknoloji": "XLK",
    "Saglik": "XLV",
    "Enerji": "XLE",
    "Finans": "XLF",
    "Tuketici": "XLP",
    "Gida": "XLP",
    "Temel Tuketim": "XLP",
    "Keyfi Tuketim": "XLY",
    "Sanayi": "XLI",
    "Malzeme": "XLB",
    "Kamu Hizmeti": "XLU",
    "Gayrimenkul": "XLRE",
    "Iletisim": "XLC",
    "Telekom": "XLC",
    "Bilinmiyor": None,
    "Diger": None,
}

# Bonus esikleri
BONUS_TOP = 6.0      # ilk 3 sektor
BONUS_BOTTOM = -5.0  # son 3 sektor
# Aradakiler 0


class SectorPowerAgent:
    "Sector gucunu olcer ve secicilere sinyal verir."

    def __init__(self, cache_hours: int = CACHE_HOURS):
        self.cache_hours = cache_hours
        self.cache_file = CACHE_FILE
        self._memory: Optional[Dict[str, Any]] = None

    # ------------------------------------------------------------------
    # VERI
    # ------------------------------------------------------------------
    def _load_cache(self) -> Optional[Dict[str, Any]]:
        if self._memory:
            return self._memory
        if self.cache_file.exists():
            try:
                data = json.loads(self.cache_file.read_text(encoding="utf-8"))
                fetched = datetime.fromisoformat(data.get("fetched_at", ""))
                if datetime.now() - fetched < timedelta(hours=self.cache_hours):
                    self._memory = data
                    return data
            except Exception as exc:  # noqa: BLE001
                logger.debug("Sektor onbellegi okunamadi: %s", exc)
        return None

    def _build(self) -> Dict[str, Any]:
        """Sector analyzer'i calistirir ve ETF bazli harita uretir."""
        from advanced.sector_analyzer import SectorAnalyzer

        sectors = SectorAnalyzer(use_mock_data=False).analyze(period="1mo")

        by_etf: Dict[str, Dict[str, Any]] = {}
        for s in sectors:
            etf = s.get("etf", "")
            if etf:
                by_etf[etf] = s

        # Siralamaya gore bonus
        ranked = sorted(
            sectors, key=lambda x: x.get("strength", 0), reverse=True
        )
        n = len(ranked)
        etf_bonus: Dict[str, float] = {}
        for i, s in enumerate(ranked):
            etf = s.get("etf", "")
            if not etf:
                continue
            if i < 3:
                etf_bonus[etf] = BONUS_TOP
            elif i >= n - 3:
                etf_bonus[etf] = BONUS_BOTTOM
            else:
                etf_bonus[etf] = 0.0

        data = {
            "fetched_at": datetime.now().isoformat(timespec="seconds"),
            "by_etf": by_etf,
            "etf_bonus": etf_bonus,
            "ranked": [s.get("etf") for s in ranked],
        }

        try:
            cfg.DATA_DIR.mkdir(parents=True, exist_ok=True)
            self.cache_file.write_text(
                json.dumps(data, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
        except Exception as exc:  # noqa: BLE001
            logger.debug("Sektor onbellegi yazilamadi: %s", exc)

        self._memory = data
        return data

    def _data(self) -> Dict[str, Any]:
        return self._load_cache() or self._build()

    # ------------------------------------------------------------------
    # SINYAL
    # ------------------------------------------------------------------
    def bonus_for(self, sector: str) -> Tuple[float, str]:
        """
        Bir sektor icin (bonus, aciklama) dondurur.

        Guclu ilk 3 sektor: +6 | Zayif son 3: -5 | Diger: 0
        """
        if not sector:
            return 0.0, ""
        try:
            data = self._data()
        except Exception as exc:  # noqa: BLE001
            logger.warning("Sektor analizi yapilamadi: %s", exc)
            return 0.0, ""

        etf = CANONICAL_ETF.get(sector)
        if not etf:
            return 0.0, ""

        info = data.get("by_etf", {}).get(etf)
        bonus = float(data.get("etf_bonus", {}).get(etf, 0.0))
        if not info or bonus == 0.0:
            return 0.0, ""

        ret = info.get("period_return_percent", 0)
        mom = info.get("momentum_5d_percent", 0)
        if bonus > 0:
            text = (
                f"{sector} sektörü güçlü ({etf} %{ret:+.1f}, "
                f"momentum %{mom:+.1f}) — günün ilk 3 sektöründe"
            )
        else:
            text = (
                f"{sector} sektörü zayıf ({etf} %{ret:+.1f}, "
                f"momentum %{mom:+.1f}) — günün son 3 sektöründe"
            )
        return bonus, text

    def top_sectors(self, n: int = 3) -> List[Dict[str, Any]]:
        """En guclu N sektor."""
        data = self._data()
        ranked = data.get("ranked", [])
        by_etf = data.get("by_etf", {})
        out = []
        for etf in ranked[:n]:
            info = by_etf.get(etf)
            if info:
                out.append(info)
        return out

    def line(self) -> str:
        """Tweet/rapor icin tek satirlik kanitli cumle."""
        try:
            top = self.top_sectors(3)
        except Exception:  # noqa: BLE001
            return ""
        if not top:
            return ""
        parts = [
            f"{s.get('sector', '?')} {s.get('etf', '?')} "
            f"%{s.get('period_return_percent', 0):+.1f}"
            for s in top
        ]
        return f"Günün güçlü sektörleri: {' | '.join(parts)}"


def get_sector_agent() -> SectorPowerAgent:
    return SectorPowerAgent()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    a = get_sector_agent()
    print("VERI:", "onbellek" if a._load_cache() else "taze tarama")
    for s in a.top_sectors(5):
        print(
            f"  {s.get('rank')}. {s.get('sector')} ({s.get('etf')}): "
            f"%{s.get('period_return_percent')} | momentum "
            f"%{s.get('momentum_5d_percent')} | guc {s.get('strength')}"
        )
    print()
    for sec in ["Teknoloji", "Saglik", "Finans", "Enerji", "Gida", "Iletisim"]:
        b, why = a.bonus_for(sec)
        print(f"  {sec:12s}: {b:+.1f}  {why}")
    print()
    print("SATIR:", a.line())

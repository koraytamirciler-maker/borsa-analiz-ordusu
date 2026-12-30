"""
Sektor Analizi (Sector Analysis)

Hangi sektorun guclu oldugunu analiz eder.
Sektor ETF'leriyle (XLK, XLV, XLE, XLF, XLP, XLY, XLI, XLB, XLU, XLRE, XLC)
canli NASDAQ verisi kullanir.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List

import logging

logger = logging.getLogger(__name__)

try:
    import yfinance as yf
    HAS_YFINANCE = True
except ImportError:
    HAS_YFINANCE = False

# Sektor ETF'leri (S&P 500 sektorleri)
SECTOR_ETFS = {
    "Teknoloji": "XLK",
    "Saglik": "XLV",
    "Enerji": "XLE",
    "Finans": "XLF",
    "Tuketici Temel": "XLP",
    "Tuketici Secmeli": "XLY",
    "Sanayi": "XLI",
    "Malzeme": "XLB",
    "Kamu Hizmeti": "XLU",
    "Gayrimenkul": "XLRE",
    "Iletisim Hizmetleri": "XLC",
}


class SectorAnalyzer:
    """Sektor analizi yapan modul."""

    def __init__(self, use_mock_data: bool = False):
        self.use_mock_data = use_mock_data

    def analyze(self, period: str = "1mo") -> List[Dict[str, Any]]:
        """
        Tum sektorlerin performansini analiz eder.
        Donus: sektor bazli getiri, momentum, guc siralamasi.
        """
        if self.use_mock_data or not HAS_YFINANCE:
            return self._mock_sectors()

        results: List[Dict[str, Any]] = []

        for sector_name, etf in SECTOR_ETFS.items():
            try:
                tk = yf.Ticker(etf)
                hist = tk.history(period=period)
                if hist.empty or len(hist) < 2:
                    continue

                first_price = float(hist["Close"].iloc[0])
                last_price = float(hist["Close"].iloc[-1])
                change_pct = ((last_price - first_price) / first_price) * 100

                # Momentum: son 5 gun
                if len(hist) >= 5:
                    recent = float(hist["Close"].iloc[-1])
                    five_ago = float(hist["Close"].iloc[-6]) if len(hist) >= 6 else first_price
                    momentum = ((recent - five_ago) / five_ago) * 100 if five_ago > 0 else 0
                else:
                    momentum = 0

                # Hacim analizi
                avg_volume = float(hist["Volume"].mean())
                recent_volume = float(hist["Volume"].iloc[-1])
                volume_ratio = recent_volume / avg_volume if avg_volume > 0 else 1.0

                results.append({
                    "sector": sector_name,
                    "etf": etf,
                    "price": round(last_price, 2),
                    "period_return_percent": round(change_pct, 2),
                    "momentum_5d_percent": round(momentum, 2),
                    "volume_ratio": round(volume_ratio, 2),
                    "strength": self._calculate_strength(change_pct, momentum, volume_ratio),
                })

            except Exception as exc:  # noqa: BLE001
                logger.debug("Sektor %s alinamadi: %s", sector_name, exc)

        # Guc siralamasi
        results.sort(key=lambda x: x.get("strength", 0), reverse=True)
        for i, r in enumerate(results, 1):
            r["rank"] = i

        return results

    def _calculate_strength(
        self, period_return: float, momentum: float, volume_ratio: float
    ) -> float:
        """Sektor gucu skoru (0-100)."""
        score = 50.0
        score += period_return * 2  # Donemsel getiri
        score += momentum * 1.5     # Momentum
        if volume_ratio > 1.2:
            score += 10             # Hacim artisi
        elif volume_ratio < 0.8:
            score -= 5              # Hacim azalisi
        return max(0, min(100, score))

    def get_best_sector(self, period: str = "1mo") -> Dict[str, Any]:
        """En guclu sektoru dondurur."""
        sectors = self.analyze(period)
        return sectors[0] if sectors else {}

    def format_for_tweet(self, sectors: List[Dict[str, Any]]) -> str:
        """Sektor analizini tweet metnine cevirir."""
        lines = []
        lines.append("SEKTOR ANALIZI")
        lines.append("")
        for s in sectors[:5]:
            yon = "+" if s.get("period_return_percent", 0) >= 0 else ""
            lines.append(
                f"{s.get('rank', '-')}. {s.get('sector', '-')} "
                f"({s.get('etf', '-')}): "
                f"{yon}{s.get('period_return_percent', 0)}% | "
                f"Momentum: {yon}{s.get('momentum_5d_percent', 0)}%"
            )
        lines.append("")
        best = sectors[0] if sectors else {}
        if best:
            lines.append(f"En guclu sektor: {best.get('sector', '-')}")
        lines.append("")
        lines.append("#SektorAnalizi #Borsa #Yatirim")
        return "\n".join(lines)

    def _mock_sectors(self) -> List[Dict[str, Any]]:
        import random
        results = []
        for i, (name, etf) in enumerate(SECTOR_ETFS.items()):
            ret = round(random.uniform(-3, 5), 2)
            mom = round(random.uniform(-2, 3), 2)
            results.append({
                "sector": name,
                "etf": etf,
                "price": round(random.uniform(40, 200), 2),
                "period_return_percent": ret,
                "momentum_5d_percent": mom,
                "volume_ratio": round(random.uniform(0.7, 1.5), 2),
                "strength": round(random.uniform(30, 90), 1),
                "rank": i + 1,
            })
        results.sort(key=lambda x: x["strength"], reverse=True)
        for i, r in enumerate(results, 1):
            r["rank"] = i
        return results

"""
Risk Yonetimi Modulu (Risk Manager)

Stop-loss ve risk/getiri orani hesaplari:
- Volatiliteye dayali stop-loss (ATR benzeri)
- Risk/getiri orani (Reward/Risk)
- Profesyonel seviye degerlendirme
"""

from __future__ import annotations

from typing import Any, Dict, Optional

import logging

logger = logging.getLogger(__name__)

try:
    import yfinance as yf
    import numpy as np
    HAS_YFINANCE = True
except ImportError:
    HAS_YFINANCE = False


class RiskManager:
    """Stop-loss ve risk/getiri orani hesaplar."""

    # Varsayilan risk parametreleri
    DEFAULT_STOP_LOSS_PCT = 5.0       # Borsa ekibi icin %5
    DIVIDEND_STOP_LOSS_PCT = 8.0      # Temettu ekibi icin %8 (daha genis)
    MIN_RISK_REWARD = 1.2             # Minimum kabul edilebilir oran
    IDEAL_RISK_REWARD = 1.8           # Ideal oran esigi

    def calculate(
        self,
        ticker: str,
        entry_price: float,
        target_price: float,
        stock_type: str = "borsa",
    ) -> Dict[str, Any]:
        """
        Stop-loss ve risk/getiri oranini hesaplar.

        stock_type:
          - "borsa": kisa vadeli, %3 hedefli islem (dik stop-loss)
          - "temettu": uzun vadeli temettu yatirimi (genis stop-loss)

        Donen dict:
          - stop_loss: Stop-loss fiyati
          - stop_loss_pct: Stop-loss yuzdesi
          - risk_per_share: Hisse basina risk ($)
          - reward_per_share: Hisse basina odul ($)
          - risk_reward_ratio: Risk/getiri orani
          - verdict: Degerlendirme (IDEAL / KABUL / ZAYIF)
          - atr_stop: ATR tabanli stop-loss (varsa)
        """
        if entry_price <= 0 or target_price <= 0:
            return self._empty_result()

        # --- Volatiliteye dayali stop-loss yuzdesi ---
        vol_pct = self._get_volatility_pct(ticker)
        if stock_type == "temettu":
            # Temettu: uzun vadeli, volatiliteye gore %4-8 arasi
            base_stop = self.DIVIDEND_STOP_LOSS_PCT
            stop_pct = max(4.0, min(8.0, base_stop - 4 + (vol_pct - 25) * 0.10))
        else:
            # Borsa: kisa vadeli %3 hedef ile denge icin %1.5-2.5 arasi
            base_stop = self.DEFAULT_STOP_LOSS_PCT
            stop_pct = max(1.5, min(2.5, base_stop - 3 + (vol_pct - 25) * 0.04))

        stop_loss = round(entry_price * (1 - stop_pct / 100), 2)

        # --- ATR tabanli stop-loss ---
        atr_mult = 1.5 if stock_type == "borsa" else 2.0
        atr_stop = self._get_atr_stop(ticker, entry_price, multiplier=atr_mult)
        if atr_stop and atr_stop < entry_price:
            pct_stop = entry_price * (1 - stop_pct / 100)
            if stock_type == "borsa":
                # Borsa: daha dar (yakini) stop = daha iyi risk/getiri
                stop_loss = round(max(pct_stop, atr_stop), 2)
            else:
                # Temettu: daha genis (uzak) stop = volatiliteye dayanikli
                stop_loss = round(min(pct_stop, atr_stop), 2)
            stop_pct = round((1 - stop_loss / entry_price) * 100, 2)

        # --- Risk / Odul ---
        risk_per_share = round(entry_price - stop_loss, 2)
        reward_per_share = round(target_price - entry_price, 2)

        # Temettu icin odul hesabina temettu gelirini de ekle (1 yillik)
        if stock_type == "temettu":
            annual_div = self._get_annual_dividend(ticker)
            if annual_div > 0:
                reward_per_share = round(reward_per_share + annual_div, 2)

        if risk_per_share <= 0:
            return self._empty_result()

        risk_reward_ratio = round(reward_per_share / risk_per_share, 2)

        # --- Degerlendirme ---
        if risk_reward_ratio >= self.IDEAL_RISK_REWARD:
            verdict = "IDEAL"
        elif risk_reward_ratio >= self.MIN_RISK_REWARD:
            verdict = "KABUL"
        else:
            verdict = "ZAYIF"

        return {
            "stop_loss": stop_loss,
            "stop_loss_pct": round(stop_pct, 2),
            "risk_per_share": risk_per_share,
            "reward_per_share": reward_per_share,
            "risk_reward_ratio": risk_reward_ratio,
            "verdict": verdict,
            "atr_stop": round(atr_stop, 2) if atr_stop else None,
            "volatility_pct": round(vol_pct, 1),
        }

    def format_tweet_section(self, risk_data: Dict[str, Any]) -> str:
        """Risk verisini tweet metni bolumune cevirir."""
        if not risk_data or risk_data.get("risk_reward_ratio") is None:
            return ""

        lines = []
        lines.append("RISK / GETIRI:")
        lines.append(f"  Stop-Loss: ${risk_data['stop_loss']:,.2f} (-%{risk_data['stop_loss_pct']})")
        lines.append(f"  Risk: ${risk_data['risk_per_share']:,.2f}/hisse | "
                     f"Odul: ${risk_data['reward_per_share']:,.2f}/hisse")
        ratio = risk_data["risk_reward_ratio"]
        verdict = risk_data["verdict"]
        emoji = {"IDEAL": "✅", "KABUL": "👍", "ZAYIF": "⚠️"}.get(verdict, "")
        lines.append(f"  Risk/Getiri: 1:{ratio} {emoji} {verdict}")
        return "\n".join(lines)

    # ------------------------------------------------------------------
    # YARDIMCI METODLAR
    # ------------------------------------------------------------------
    def _get_volatility_pct(self, ticker: str) -> float:
        """Yillik volatilite yuzdesini hesaplar (30 gunluk)."""
        if not HAS_YFINANCE:
            return 25.0
        try:
            tk = yf.Ticker(ticker)
            hist = tk.history(period="3mo")
            if hist.empty or len(hist) < 20:
                return 25.0
            returns = hist["Close"].pct_change().dropna()
            vol = float(returns.std() * (252 ** 0.5) * 100)
            return max(5.0, min(80.0, vol))
        except Exception as exc:  # noqa: BLE001
            logger.debug("Volatilite %s alinamadi: %s", ticker, exc)
            return 25.0

    def _get_atr_stop(
        self, ticker: str, entry_price: float, multiplier: float = 2.0
    ) -> Optional[float]:
        """ATR (Average True Range) tabanli stop-loss hesaplar."""
        if not HAS_YFINANCE:
            return None
        try:
            tk = yf.Ticker(ticker)
            hist = tk.history(period="3mo")
            if hist.empty or len(hist) < 20:
                return None

            high = hist["High"].values
            low = hist["Low"].values
            close = hist["Close"].values

            # True Range hesapla
            tr_list = []
            for i in range(1, len(close)):
                tr = max(
                    high[i] - low[i],
                    abs(high[i] - close[i - 1]),
                    abs(low[i] - close[i - 1]),
                )
                tr_list.append(tr)

            if not tr_list:
                return None

            atr = sum(tr_list[-14:]) / min(14, len(tr_list))

            # Ccarpan x ATR stop-loss (profesyonel standart)
            atr_stop = entry_price - (multiplier * atr)
            return atr_stop if atr_stop > 0 else None

        except Exception as exc:  # noqa: BLE001
            logger.debug("ATR %s hesaplanamadi: %s", ticker, exc)
            return None

    def _get_annual_dividend(self, ticker: str) -> float:
        """Yillik temettu odemesini alir ($/hisse)."""
        if not HAS_YFINANCE:
            return 0.0
        try:
            tk = yf.Ticker(ticker)
            info = tk.info or {}
            rate = info.get("dividendRate", 0) or 0
            return float(rate)
        except Exception:  # noqa: BLE001
            return 0.0

    def _empty_result(self) -> Dict[str, Any]:
        return {
            "stop_loss": 0.0,
            "stop_loss_pct": 0.0,
            "risk_per_share": 0.0,
            "reward_per_share": 0.0,
            "risk_reward_ratio": None,
            "verdict": "-",
            "atr_stop": None,
            "volatility_pct": 0.0,
        }


# Global instance
_manager = None


def get_risk_manager() -> RiskManager:
    """Global risk yonetimi instance'ini dondurur."""
    global _manager
    if _manager is None:
        _manager = RiskManager()
    return _manager

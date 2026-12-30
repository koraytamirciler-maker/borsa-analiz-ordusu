"""
Grafik Uretici - Profesyonel 3 Yillik Trend Analizi

Koyu temali, borsa terminali gorunumunde:
- 3 yillik fiyat trendi (cizgi grafik)
- Hareketli ortalamalar (20G / 50G / 200G)
- Giris ve hedef cikis noktalari
- Yuzdelik performans rozetleri
- Teknik ozet kutusu
"""

from __future__ import annotations

from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional, Dict, Any, List

import logging

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch
import numpy as np

import config as cfg

logger = logging.getLogger(__name__)

try:
    import yfinance as yf
    import pandas as pd
    HAS_YFINANCE = True
except ImportError:
    HAS_YFINANCE = False


# Profesyonel renk paleti (koyu tema)
COLORS = {
    "bg": "#0d1117",
    "panel": "#161b22",
    "border": "#30363d",
    "text": "#e6edf3",
    "muted": "#8b949e",
    "green": "#3fb950",
    "red": "#f85149",
    "blue": "#58a6ff",
    "orange": "#d29922",
    "purple": "#bc8cff",
    "cyan": "#39d353",
}


class ChartGenerator:
    """Profesyonel borsa grafikleri uretir."""

    def __init__(self, output_dir: Optional[str] = None):
        self.output_dir = Path(output_dir or cfg.REPORTS_DIR)
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def generate_price_chart(
        self,
        ticker: str,
        entry_date: str,
        target_price: float,
        entry_price: Optional[float] = None,
        days: int = 30,
    ) -> str:
        """
        3 yillik fiyat trendi + teknik analiz grafigi uretir.
        Koyu tema, profesyonel borsa terminali gorunumu.
        """
        # --- Veri cek (3 yillik) ---
        data = self._fetch_history(ticker, period="3y")
        if data is None or len(data) < 50:
            data = self._mock_history(ticker, days=750)

        close = data["Close"] if "Close" in data else data["close"]
        dates = data.index if hasattr(data, "index") else list(range(len(close)))

        current_price = float(close.iloc[-1])
        if entry_price is None or entry_price <= 0:
            entry_price = current_price

        # --- Teknik gostergeler ---
        sma_20 = close.rolling(20).mean()
        sma_50 = close.rolling(50).mean()
        sma_200 = close.rolling(200).mean()

        # 3 yillik getiri
        first_price = float(close.iloc[0])
        total_return = ((current_price - first_price) / first_price) * 100

        # Yillik volatilite
        returns = close.pct_change().dropna()
        annual_vol = float(returns.std() * np.sqrt(252) * 100)

        # Maksimum dusus
        cum = (1 + returns).cumprod()
        max_dd = float(((cum - cum.cummax()) / cum.cummax()).min() * 100)

        # Hedef yuzdesi
        target_pct = ((target_price - entry_price) / entry_price) * 100

        # --- Cizim ---
        fig = plt.figure(figsize=(13, 7.5), facecolor=COLORS["bg"])

        # Ana grafik alani (panel icin yer birakildi)
        ax = fig.add_axes([0.06, 0.34, 0.90, 0.54])
        ax.set_facecolor(COLORS["panel"])

        # Fiyat cizgisi
        ax.plot(dates, close, color=COLORS["blue"], linewidth=1.8,
                label=f"{ticker} Fiyat", zorder=3)

        # Hareketli ortalamalar
        ax.plot(dates, sma_20, color=COLORS["orange"], linewidth=1.0,
                alpha=0.85, label="20G Ort", zorder=2)
        ax.plot(dates, sma_50, color=COLORS["purple"], linewidth=1.0,
                alpha=0.85, label="50G Ort", zorder=2)
        ax.plot(dates, sma_200, color=COLORS["red"], linewidth=1.2,
                alpha=0.7, label="200G Ort", zorder=2)

        # Giris ve hedef cizgileri
        ax.axhline(entry_price, color=COLORS["green"], linestyle="--",
                   linewidth=1.4, alpha=0.9, zorder=1)
        ax.axhline(target_price, color=COLORS["cyan"], linestyle="--",
                   linewidth=1.4, alpha=0.9, zorder=1)

        # --- Stop-loss ve risk/getiri (risk yonetimi) ---
        stop_loss_price = None
        risk_ratio = None
        risk_verdict = "-"
        try:
            import sys as _sys
            from pathlib import Path as _Path
            _sys.path.insert(0, str(_Path(__file__).resolve().parent.parent))
            from advanced.risk_manager import get_risk_manager
            rm = get_risk_manager()
            risk_data = rm.calculate(
                ticker=ticker,
                entry_price=entry_price,
                target_price=target_price,
                stock_type="borsa",
            )
            stop_loss_price = risk_data.get("stop_loss")
            risk_ratio = risk_data.get("risk_reward_ratio")
            risk_verdict = risk_data.get("verdict", "-")
        except Exception:  # noqa: BLE001
            stop_loss_price = round(entry_price * 0.95, 2)

        if stop_loss_price and stop_loss_price > 0:
            ax.axhline(stop_loss_price, color=COLORS["red"], linestyle="--",
                       linewidth=1.3, alpha=0.85, zorder=1)
            ax.annotate(
                f"STOP-LOSS ${stop_loss_price:,.2f}",
                xy=(dates[0], stop_loss_price),
                xytext=(8, 8), textcoords="offset points",
                color=COLORS["bg"], fontsize=8.5, fontweight="bold",
                bbox=dict(boxstyle="round,pad=0.3", facecolor=COLORS["red"],
                          edgecolor="none"),
                zorder=6,
            )

        # Giris / hedef etiketleri (sol tarafa - sag kenardan tasinmasin)
        ax.annotate(
            f"GIRIS ${entry_price:,.2f}",
            xy=(dates[-1], entry_price),
            xytext=(-95, -22), textcoords="offset points",
            color=COLORS["bg"], fontsize=9, fontweight="bold",
            bbox=dict(boxstyle="round,pad=0.35", facecolor=COLORS["green"],
                      edgecolor="none"),
            zorder=6,
        )
        ax.annotate(
            f"HEDEF ${target_price:,.2f} (+%{target_pct:.1f})",
            xy=(dates[-1], target_price),
            xytext=(-95, 14), textcoords="offset points",
            color=COLORS["bg"], fontsize=9, fontweight="bold",
            bbox=dict(boxstyle="round,pad=0.35", facecolor=COLORS["cyan"],
                      edgecolor="none"),
            zorder=6,
        )

        # Giris noktasi isareti
        ax.scatter([dates[-1]], [entry_price], color=COLORS["green"], s=90,
                   marker="^", zorder=7, edgecolors="white", linewidths=1.2)
        ax.scatter([dates[-1]], [target_price], color=COLORS["red"], s=90,
                   marker="v", zorder=7, edgecolors="white", linewidths=1.2)

        # Stil
        ax.set_title(
            f"{ticker} - 3 Yillik Trend Analizi",
            color=COLORS["text"], fontsize=17, fontweight="bold", pad=14,
        )
        ax.tick_params(colors=COLORS["muted"], labelsize=9)
        ax.grid(True, alpha=0.15, color=COLORS["border"])
        for spine in ax.spines.values():
            spine.set_color(COLORS["border"])
        leg = ax.legend(loc="upper left", fontsize=9, framealpha=0.95,
                        facecolor=COLORS["panel"], edgecolor=COLORS["border"])
        for txt in leg.get_texts():
            txt.set_color(COLORS["text"])

        # Y eksenini dolar formatla
        ax.yaxis.set_major_formatter(plt.FuncFormatter(lambda v, _: f"${v:,.0f}"))

        # --- Ust bilgi cubugu (rozetler) ---
        badge_y = 0.945

        # Risk/getiri rozet rengi
        rr_color = COLORS["orange"]
        if risk_verdict == "IDEAL":
            rr_color = COLORS["green"]
        elif risk_verdict == "ZAYIF":
            rr_color = COLORS["red"]

        rr_label = f"RISK/GETIRI  1:{risk_ratio}" if risk_ratio else "RISK/GETIRI  -"
        badges = [
            (f"FIYAT  ${current_price:,.2f}", COLORS["blue"]),
            (f"3Y GETIRI  {total_return:+.1f}%",
             COLORS["green"] if total_return >= 0 else COLORS["red"]),
            (f"VOLATILITE  {annual_vol:.0f}%",
             COLORS["orange"] if annual_vol < 30 else COLORS["red"]),
            (f"STOP-LOSS  ${stop_loss_price:,.2f}" if stop_loss_price else "STOP-LOSS  -",
             COLORS["red"]),
            (rr_label, rr_color),
            (f"HEDEF  +{target_pct:.1f}%", COLORS["green"]),
        ]

        x_pos = 0.04
        for label, color in badges:
            fig.text(
                x_pos, badge_y, f"  {label}  ",
                fontsize=9, fontweight="bold", color=COLORS["bg"],
                bbox=dict(boxstyle="round,pad=0.4", facecolor=color,
                          edgecolor="none"),
                ha="left", va="center",
            )
            x_pos += 0.163

        # --- Alt ozet paneli (tarih etiketleriyle carpismamasi icin genis) ---
        ax2 = fig.add_axes([0.06, 0.04, 0.90, 0.22])
        ax2.set_facecolor(COLORS["panel"])
        ax2.set_xlim(0, 10)
        ax2.set_ylim(0, 2)
        ax2.axis("off")

        # Panel cercevesi
        for spine in ax2.spines.values():
            spine.set_color(COLORS["border"])

        # Teknik ozet metni
        rsi = self._calc_rsi(close)
        macd_sig = self._calc_macd_signal(close)

        # Trend yonu
        if current_price > float(sma_200.iloc[-1]) if not np.isnan(sma_200.iloc[-1]) else True:
            trend = "YUKSELIS TRENDI"
            trend_color = COLORS["green"]
        else:
            trend = "DUSUS TRENDI"
            trend_color = COLORS["red"]

        # Risk/getiri degeri
        rr_value = f"1:{risk_ratio}" if risk_ratio else "-"
        rr_color_sum = COLORS["orange"]
        if risk_verdict == "IDEAL":
            rr_color_sum = COLORS["green"]
        elif risk_verdict == "ZAYIF":
            rr_color_sum = COLORS["red"]

        summaries = [
            ("TREND", trend, trend_color),
            ("RSI (14)", f"{rsi:.0f}",
             COLORS["orange"] if 30 < rsi < 70 else COLORS["red"]),
            ("MACD SINYALI", macd_sig,
             COLORS["green"] if macd_sig == "AL" else COLORS["red"]),
            ("RISK/GETIRI", rr_value, rr_color_sum),
            ("20G ORT", f"${float(sma_20.iloc[-1]):,.2f}", COLORS["blue"]),
            ("200G ORT", f"${float(sma_200.iloc[-1]):,.2f}" if not np.isnan(sma_200.iloc[-1]) else "-", COLORS["purple"]),
        ]

        x = 0.08
        for label, value, color in summaries:
            ax2.text(x, 0.68, label, fontsize=8, color=COLORS["muted"],
                     ha="center", va="center", transform=ax2.transAxes)
            ax2.text(x, 0.28, value, fontsize=11.5, color=color,
                     fontweight="bold", ha="center", va="center",
                     transform=ax2.transAxes)
            x += 0.17

        # Baslik
        ax2.text(0.5, 0.92, "TEKNIK OZET", fontsize=8.5,
                 color=COLORS["muted"], ha="center", va="center",
                 transform=ax2.transAxes, fontweight="bold")

        # --- Kaydet (bbox_inches="tight" duzeni bozmasin diye kapali) ---
        filename = f"{ticker}_analiz_{datetime.now().strftime('%Y%m%d_%H%M%S')}.png"
        path = self.output_dir / filename
        fig.savefig(path, dpi=150, facecolor=COLORS["bg"])
        plt.close(fig)

        logger.info("Profesyonel grafik kaydedildi: %s", path)
        return str(path)

    # ------------------------------------------------------------------
    # Veri cekme
    # ------------------------------------------------------------------
    def _fetch_history(self, ticker: str, period: str = "3y"):
        """Yahoo Finance'ten gecmis fiyat verisi ceker."""
        if not HAS_YFINANCE:
            return None
        try:
            tk = yf.Ticker(ticker)
            hist = tk.history(period=period)
            if hist.empty:
                return None
            return hist
        except Exception as exc:  # noqa: BLE001
            logger.error("Gecmis veri alinamadi %s: %s", ticker, exc)
            return None

    def _mock_history(self, ticker: str, days: int = 750):
        """Gercek veri yoksa uretimsel gecmis."""
        rng = np.random.default_rng(abs(hash(ticker)) % 2**31)
        idx = pd.date_range(end=datetime.now(), periods=days, freq="B")
        base = 100 + (abs(hash(ticker)) % 200)
        drift = rng.normal(0.0004, 0.012, days)
        close = base * np.exp(np.cumsum(drift))
        return pd.DataFrame({"Close": close}, index=idx)

    # ------------------------------------------------------------------
    # Teknik gostergeler
    # ------------------------------------------------------------------
    def _calc_rsi(self, close, period: int = 14) -> float:
        try:
            delta = close.diff()
            gain = delta.where(delta > 0, 0.0).rolling(period).mean()
            loss = (-delta.where(delta < 0, 0.0)).rolling(period).mean()
            rs = gain / loss
            rsi = 100 - (100 / (1 + rs))
            val = float(rsi.iloc[-1])
            return val if not np.isnan(val) else 50.0
        except Exception:  # noqa: BLE001
            return 50.0

    def _calc_macd_signal(self, close) -> str:
        try:
            ema12 = close.ewm(span=12, adjust=False).mean()
            ema26 = close.ewm(span=26, adjust=False).mean()
            macd = ema12 - ema26
            sig = macd.ewm(span=9, adjust=False).mean()
            if float(macd.iloc[-1]) > float(sig.iloc[-1]):
                return "AL"
            return "SAT"
        except Exception:  # noqa: BLE001
            return "TUT"

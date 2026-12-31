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

        # --- Cizim (TELEFON OKUNABILIRLIYI: sade, buyuk yazi) ---
        # KURAL: Tek fiyat cizgisi + 200G ortalama + buyuk yazi.
        # 20G/50G cizgileri, rozet sirasi ve alt panel YOK (telefonda okunmuyordu).
        fig = plt.figure(figsize=(10, 10), facecolor=COLORS["bg"])

        ax = fig.add_axes([0.10, 0.30, 0.86, 0.50])
        ax.set_facecolor(COLORS["panel"])

        # Ana fiyat cizgisi (kalin)
        ax.plot(dates, close, color=COLORS["blue"], linewidth=3.0,
                label=f"{ticker} Fiyat", zorder=3)

        # 200 gunluk ortalama (tek destek cizgisi)
        ax.plot(dates, sma_200, color=COLORS["orange"], linewidth=2.4,
                alpha=0.95, label="200 Gün Ortalaması", zorder=2)

        # Giris ve hedef cizgileri
        ax.axhline(entry_price, color=COLORS["green"], linestyle="--",
                   linewidth=2.0, alpha=0.9, zorder=1)
        ax.axhline(target_price, color=COLORS["cyan"], linestyle="--",
                   linewidth=2.0, alpha=0.9, zorder=1)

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
                       linewidth=1.8, alpha=0.85, zorder=1)
            ax.annotate(
                f"STOP ${stop_loss_price:,.2f}",
                xy=(dates[0], stop_loss_price),
                xytext=(8, 10), textcoords="offset points",
                color=COLORS["bg"], fontsize=16, fontweight="bold",
                bbox=dict(boxstyle="round,pad=0.35", facecolor=COLORS["red"],
                          edgecolor="none"),
                zorder=6,
            )

        # Giris / hedef etiketleri (BUYUK yazi)
        ax.annotate(
            f"GİRİŞ ${entry_price:,.2f}",
            xy=(dates[-1], entry_price),
            xytext=(-140, -30), textcoords="offset points",
            color=COLORS["bg"], fontsize=17, fontweight="bold",
            bbox=dict(boxstyle="round,pad=0.4", facecolor=COLORS["green"],
                      edgecolor="none"),
            zorder=6,
        )
        ax.annotate(
            f"HEDEF ${target_price:,.2f} (+%{target_pct:.1f})",
            xy=(dates[-1], target_price),
            xytext=(-190, 18), textcoords="offset points",
            color=COLORS["bg"], fontsize=17, fontweight="bold",
            bbox=dict(boxstyle="round,pad=0.4", facecolor=COLORS["cyan"],
                      edgecolor="none"),
            zorder=6,
        )

        # Giris noktasi isareti
        ax.scatter([dates[-1]], [entry_price], color=COLORS["green"], s=180,
                   marker="^", zorder=7, edgecolors="white", linewidths=1.6)
        ax.scatter([dates[-1]], [target_price], color=COLORS["red"], s=180,
                   marker="v", zorder=7, edgecolors="white", linewidths=1.6)

        # Baslik BUYUK ama fig.text'lerle carpismasin diye eksen ustu bos birakildi
        ax.tick_params(colors=COLORS["muted"], labelsize=15)
        # X ekseni: max 6 tarih etiketi (telefonda okunur olsun)
        from matplotlib.ticker import MaxNLocator
        ax.xaxis.set_major_locator(MaxNLocator(6))
        ax.grid(True, alpha=0.15, color=COLORS["border"])
        for spine in ax.spines.values():
            spine.set_color(COLORS["border"])
        leg = ax.legend(loc="upper left", fontsize=16, framealpha=0.95,
                        facecolor=COLORS["panel"], edgecolor=COLORS["border"])
        for txt in leg.get_texts():
            txt.set_color(COLORS["text"])

        # Y eksenini dolar formatla
        ax.yaxis.set_major_formatter(plt.FuncFormatter(lambda v, _: f"${v:,.0f}"))

        # --- Ust bilgi (3 satir, hicbiri ust üste binmez) ---
        fig.text(
            0.5, 0.965, f"{ticker} — 3 Aylık Trend",
            fontsize=32, fontweight="bold", color=COLORS["text"],
            ha="center", va="center",
        )
        fig.text(
            0.5, 0.925,
            f"FIYAT \\${current_price:,.2f}   ·   200G ORT "
            f"\\${float(sma_200.iloc[-1]):,.2f}"
            if not np.isnan(sma_200.iloc[-1]) else f"FIYAT \\${current_price:,.2f}",
            fontsize=21, fontweight="bold", color=COLORS["blue"],
            ha="center", va="center",
        )
        fig.text(
            0.5, 0.888,
            f"HEDEF +%{target_pct:.1f}   ·   STOP \\${stop_loss_price:,.2f}"
            if stop_loss_price else f"HEDEF +%{target_pct:.1f}",
            fontsize=19, fontweight="bold", color=COLORS["cyan"],
            ha="center", va="center",
        )

        # --- Alt bilgi (sade - telefonda okunur) ---
        rsi = self._calc_rsi(close)

        try:
            s200 = float(sma_200.iloc[-1])
            above = not np.isnan(s200) and current_price > s200
            trend_txt = "200G ORTALAMANIN ÜZERİNDE" if above else "200G ORTALAMANIN ALTINDA"
        except Exception:  # noqa: BLE001
            trend_txt = ""

        footer = f"RSI {rsi:.0f}   ·   {trend_txt}   ·   Giriş {entry_date}"
        fig.text(
            0.5, 0.10, footer,
            fontsize=18, fontweight="bold", color=COLORS["muted"],
            ha="center", va="center",
        )
        fig.text(
            0.5, 0.045, "Yatırım tavsiyesi değildir.",
            fontsize=13, color=COLORS["muted"], ha="center", va="center",
        )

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

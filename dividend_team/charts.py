"""
Temettu Takimi - Grafik ve Tablo Ureticisi

Profesyonel 3 yillik trend grafigi + takvim getiri grafikleri.
Koyu tema, borsa terminali gorunumu.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional

import logging

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
import pandas as pd
import numpy as np

from .config import CHARTS_DIR, REPORTS_DIR

logger = logging.getLogger(__name__)

try:
    import yfinance as yf
    HAS_YFINANCE = True
except ImportError:
    HAS_YFINANCE = False

# Profesyonel renk paleti (koyu tema) - borsa terminali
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
    "gold": "#f0b429",
}


class DividendChartGenerator:
    """Temettu grafikleri ve tablolari uretir."""

    def __init__(self, output_dir: Optional[str] = None):
        self.output_dir = Path(output_dir or CHARTS_DIR)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.reports_dir = REPORTS_DIR
        self.reports_dir.mkdir(parents=True, exist_ok=True)

    def generate_3year_chart(
        self,
        ticker: str,
        dividend_yield: float,
        annual_dividend: float,
        investment_usd: float = 1000,
    ) -> str:
        """
        Profesyonel 3 yillik fiyat trendi + temettu analizi grafigi.
        Koyu tema, borsa terminali gorunumu - borsa ekibiyle ayni stil.
        """
        # --- Veri cek (3 yillik) ---
        data = self._fetch_history(ticker, period="3y")
        if data is None or len(data) < 50:
            data = self._mock_history(ticker, days=750)

        close = data["Close"] if "Close" in data else data["close"]
        dates = data.index if hasattr(data, "index") else list(range(len(close)))

        current_price = float(close.iloc[-1])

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

        # Temettu birikim cizgisi (sag eksen)
        ax2 = ax.twinx()
        ax2.set_facecolor("none")

        # Yillik temettu birikimi (3 yil)
        years = np.array([(d - dates[0]).days / 365.25 for d in dates])
        cum_dividends = years * annual_dividend * (investment_usd / current_price)
        ax2.plot(dates, cum_dividends, color=COLORS["gold"], linewidth=1.5,
                 alpha=0.8, label="Temettu Birikimi", linestyle="--", zorder=2)
        ax2.set_ylabel("Temettu ($)", color=COLORS["gold"], fontsize=10)
        ax2.tick_params(axis="y", colors=COLORS["gold"], labelsize=9)
        ax2.yaxis.set_major_formatter(plt.FuncFormatter(lambda v, _: f"${v:,.0f}"))

        # Giris cizgisi (guncel fiyat)
        ax.axhline(current_price, color=COLORS["green"], linestyle="--",
                   linewidth=1.4, alpha=0.9, zorder=1)

        # --- Stop-loss ve hedef cizgileri (risk yonetimi) ---
        stop_loss_price = None
        target_price = None
        risk_ratio = None
        risk_verdict = "-"
        try:
            import sys as _sys
            _sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
            from advanced.risk_manager import get_risk_manager
            rm = get_risk_manager()
            target_price = round(current_price * 1.02, 2)  # %2 hedef
            risk_data = rm.calculate(
                ticker=ticker,
                entry_price=current_price,
                target_price=target_price,
                stock_type="temettu",
            )
            stop_loss_price = risk_data.get("stop_loss")
            risk_ratio = risk_data.get("risk_reward_ratio")
            risk_verdict = risk_data.get("verdict", "-")
        except Exception:  # noqa: BLE001
            stop_loss_price = round(current_price * 0.92, 2)
            target_price = round(current_price * 1.02, 2)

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

        if target_price and target_price > 0:
            ax.axhline(target_price, color=COLORS["cyan"], linestyle="--",
                       linewidth=1.3, alpha=0.85, zorder=1)
            ax.annotate(
                f"HEDEF ${target_price:,.2f}",
                xy=(dates[0], target_price),
                xytext=(8, -16), textcoords="offset points",
                color=COLORS["bg"], fontsize=8.5, fontweight="bold",
                bbox=dict(boxstyle="round,pad=0.3", facecolor=COLORS["cyan"],
                          edgecolor="none"),
                zorder=6,
            )

        # Giris etiketi (sol tarafa - sag kenardan tasinmasin)
        ax.annotate(
            f"SIMDI ${current_price:,.2f}",
            xy=(dates[-1], current_price),
            xytext=(-95, -22), textcoords="offset points",
            color=COLORS["bg"], fontsize=9, fontweight="bold",
            bbox=dict(boxstyle="round,pad=0.35", facecolor=COLORS["green"],
                      edgecolor="none"),
            zorder=6,
        )

        # Giris noktasi isareti
        ax.scatter([dates[-1]], [current_price], color=COLORS["green"], s=90,
                   marker="^", zorder=7, edgecolors="white", linewidths=1.2)

        # Stil
        ax.set_title(
            f"{ticker} - 3 Yillik Trend + Temettu Analizi",
            color=COLORS["text"], fontsize=17, fontweight="bold", pad=14,
        )
        ax.tick_params(colors=COLORS["muted"], labelsize=9)
        ax.grid(True, alpha=0.15, color=COLORS["border"])
        for spine in ax.spines.values():
            spine.set_color(COLORS["border"])

        # Legend
        lines1, labels1 = ax.get_legend_handles_labels()
        lines2, labels2 = ax2.get_legend_handles_labels()
        leg = ax.legend(lines1 + lines2, labels1 + labels2,
                        loc="upper left", fontsize=9, framealpha=0.95,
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
            (f"TEMETTU  %{dividend_yield}", COLORS["gold"]),
            (f"3Y GETIRI  {total_return:+.1f}%",
             COLORS["green"] if total_return >= 0 else COLORS["red"]),
            (f"VOLATILITE  {annual_vol:.0f}%",
             COLORS["orange"] if annual_vol < 30 else COLORS["red"]),
            (f"STOP-LOSS  ${stop_loss_price:,.2f}" if stop_loss_price else "STOP-LOSS  -",
             COLORS["red"]),
            (rr_label, rr_color),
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
        ax3 = fig.add_axes([0.06, 0.04, 0.90, 0.22])
        ax3.set_facecolor(COLORS["panel"])
        ax3.set_xlim(0, 10)
        ax3.set_ylim(0, 2)
        ax3.axis("off")

        for spine in ax3.spines.values():
            spine.set_color(COLORS["border"])

        # Teknik ozet metni
        rsi = self._calc_rsi(close)
        macd_sig = self._calc_macd_signal(close)

        # Trend yonu
        sma200_val = float(sma_200.iloc[-1]) if not np.isnan(sma_200.iloc[-1]) else current_price
        if current_price > sma200_val:
            trend = "YUKSELIS TRENDI"
            trend_color = COLORS["green"]
        else:
            trend = "DUSUS TRENDI"
            trend_color = COLORS["red"]

        # Temettu getirisi hesabi (1000$ uzerinden)
        annual_income_1000 = investment_usd * dividend_yield / 100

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
            ("$1000 YILLIK TEMETTU", f"${annual_income_1000:,.0f}", COLORS["gold"]),
            ("MAKS DUSUS", f"{max_dd:.1f}%", COLORS["red"]),
        ]

        x = 0.08
        for label, value, color in summaries:
            ax3.text(x, 0.68, label, fontsize=8, color=COLORS["muted"],
                     ha="center", va="center", transform=ax3.transAxes)
            ax3.text(x, 0.28, value, fontsize=11.5, color=color,
                     fontweight="bold", ha="center", va="center",
                     transform=ax3.transAxes)
            x += 0.17

        ax3.text(0.5, 0.92, "TEKNIK OZET", fontsize=8.5,
                 color=COLORS["muted"], ha="center", va="center",
                 transform=ax3.transAxes, fontweight="bold")

        # --- Kaydet (bbox_inches="tight" duzeni bozmasin diye kapali) ---
        filename = f"{ticker}_3y_temettu_{datetime.now().strftime('%Y%m%d_%H%M%S')}.png"
        path = self.output_dir / filename
        fig.savefig(path, dpi=150, facecolor=COLORS["bg"])
        plt.close(fig)

        logger.info("Profesyonel 3Y temettu grafigi kaydedildi: %s", path)
        return str(path)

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

    def _calc_rsi(self, close, period: int = 14) -> float:
        """RSI hesaplar."""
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
        """MACD sinyali hesaplar."""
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

    def generate_calendar_column_chart(
        self,
        ticker: str,
        scenarios: List[Dict[str, Any]],
        investment_usd: float,
    ) -> str:
        """
        Cizgi grafik: hangi yilda yatirim yapilmissa o zamana kadar
        dolar bazli getiri ve temettu geliri (cizgi grafik).
        """
        fig, ax = plt.subplots(figsize=(10, 6))

        labels = []
        years = []
        total_returns = []
        dividend_incomes = []
        cash_values = []

        for s in scenarios:
            years_back = s.get("years_back", 0)
            label = f"{years_back} Yil Once"
            labels.append(label)
            years.append(years_back)
            total_returns.append(s.get("total_return_usd", 0))
            dividend_incomes.append(s.get("total_dividend_usd", 0))
            cash_values.append(s.get("cash_if_withdrawn_usd", 0))

        # Yillari sirala (1 yil once -> 2 yil once)
        sorted_indices = sorted(range(len(years)), key=lambda i: years[i])
        labels = [labels[i] for i in sorted_indices]
        total_returns = [total_returns[i] for i in sorted_indices]
        dividend_incomes = [dividend_incomes[i] for i in sorted_indices]
        cash_values = [cash_values[i] for i in sorted_indices]
        years_sorted = [years[i] for i in sorted_indices]

        x = np.arange(len(labels))

        # Cizgi grafikleri
        ax.plot(x, total_returns, "o-", label="Toplam Getiri ($)", color="#2e86ab", linewidth=3, markersize=10)
        ax.plot(x, dividend_incomes, "s-", label="Temettu Geliri ($)", color="#e85d04", linewidth=3, markersize=10)
        ax.plot(x, cash_values, "^-", label="Cekilirse Toplam ($)", color="#2d6a4f", linewidth=2, markersize=8, alpha=0.7)

        # Yatirim satiri
        ax.axhline(y=investment_usd, color="#d62828", linestyle="--", linewidth=2, alpha=0.7,
                   label=f"Yatirim (${investment_usd:,.0f})")

        # Deger etiketleri
        for i, (tr, di, cv) in enumerate(zip(total_returns, dividend_incomes, cash_values)):
            ax.annotate(f"${tr:,.0f}", (i, tr), textcoords="offset points", xytext=(0, 12),
                       ha="center", fontsize=10, fontweight="bold", color="#2e86ab")
            ax.annotate(f"${di:,.0f}", (i, di), textcoords="offset points", xytext=(0, -18),
                       ha="center", fontsize=9, color="#e85d04")

        ax.set_xlabel("Yatirim Suresi", fontsize=12)
        ax.set_ylabel("Dolar ($)", fontsize=12)
        ax.set_title(
            f"{ticker} - ${investment_usd:,.0f} Yatirim Icin Getiri Analizi (Cizgi Grafik)",
            fontsize=13,
            fontweight="bold",
        )
        ax.set_xticks(x)
        ax.set_xticklabels(labels, fontsize=11)
        ax.legend(loc="upper left", fontsize=10)
        ax.grid(True, alpha=0.3, axis="y")
        ax.yaxis.set_major_formatter(plt.FuncFormatter(lambda v, _: f"${v:,.0f}"))

        filename = f"{ticker}_takvim_getiri_{datetime.now().strftime('%Y%m%d_%H%M%S')}.png"
        path = self.output_dir / filename
        fig.savefig(path, dpi=150, bbox_inches="tight")
        plt.close(fig)

        logger.info("Cizgi grafik kaydedildi: %s", path)
        return str(path)

    def generate_dividend_table_md(
        self,
        ticker: str,
        scenarios: List[Dict[str, Any]],
        tax_data: Dict[str, Any],
        investment_usd: float,
    ) -> str:
        """
        Markdown tablosu: zaman dilimine gore hisse adedi, dolar getirisi,
        cekilirse kac dolar, temettu geliri.
        """
        lines = []
        lines.append(f"## {ticker} - Temettu Yatirim Tablosu")
        lines.append(f"Baslangic Yatirim: ${investment_usd:,.0f} | Guncel Tarih: {datetime.now().strftime('%d.%m.%Y')}")
        lines.append("")
        lines.append("| Baslangic | Bitis | Fiyat ($) | Hisse | Guncel Deger ($) | Temettu ($) | Toplam Getiri ($) | Cekilirse ($) |")
        lines.append("|-----------|-------|-----------|-------|------------------|-------------|-------------------|---------------|")

        for s in scenarios:
            lines.append(
                f"| {s.get('start_date', '-')} | {s.get('end_date', '-')} | "
                f"${s.get('historical_price_usd', 0):,.2f} | {s.get('shares_bought', 0)} | "
                f"${s.get('current_value_usd', 0):,.2f} | ${s.get('total_dividend_usd', 0):,.2f} | "
                f"${s.get('total_return_usd', 0):,.2f} | ${s.get('cash_if_withdrawn_usd', 0):,.2f} |"
            )

        lines.append("")
        lines.append("### Turkiye Vergi Hesabi (Brut/Net)")
        lines.append(f"| Oge | Miktar ($) |")
        lines.append(f"|-----|------------|")
        lines.append(f"| Brut Temettu Geliri | ${tax_data.get('gross_usd', 0):,.2f} |")
        lines.append(f"| ABD Reteni (%15) | ${tax_data.get('us_withholding_usd', 0):,.2f} |")
        lines.append(f"| Turkiye Vergi | ${tax_data.get('turkish_tax_usd', 0):,.2f} |")
        lines.append(f"| **Net Gelir** | **${tax_data.get('net_usd', 0):,.2f}** |")

        md = "\n".join(lines)
        return md

    def save_table_to_file(self, ticker: str, markdown: str) -> str:
        filename = f"{ticker}_temettu_tablosu_{datetime.now().strftime('%Y%m%d_%H%M%S')}.md"
        path = self.reports_dir / filename
        path.write_text(markdown, encoding="utf-8")
        logger.info("Tablo kaydedildi: %s", path)
        return str(path)

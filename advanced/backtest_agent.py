"""
Backtest Ajani (Strategy Backtester)

NEDEN OLUSTURULDU?
---------------------------------
Tweet'lerdeki stratejinin ("2 haftada %3 getiri") gercekten calisiyor
oldugunu kimse olcmuyordu. Iddia kanitsiz kalıyordu.

Bu ajan:
- Son 1 yillik GERCEK gunluk veriyi ceker (yfinance)
- Sistemdeki stratejiyi birebir uygular:
    * 20 gunluk ortalama kirilimi (yukari kesis) + RSI filtresi
    * Hedef +%3, Stop -%2.4 (risk yoneticisiyle ayni)
    * Maksimum 10 is gunu bekleme (2 hafta)
- Kazanma oranini ve getiriyi hesaplar
- "Son 1 yilda bu strateji %X kazandırdı (N işlem, %Y tuttu)"
  seklinde KANITLI bir cumle uretir

UYDURMA VERI: kullanilmaz. Veri yoksa acikca "veri yok" der.
"""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

import logging

import config as cfg

logger = logging.getLogger(__name__)

RESULT_FILE = cfg.DATA_DIR / "backtest_sonuc.json"

# Sistem parametreleri (risk yoneticisi ile ayni)
TARGET_PCT = 3.0     # +%3 hedef
STOP_PCT = 2.4       # -%2.4 stop
MAX_HOLD_DAYS = 10   # 2 hafta (is gunu)
SMA_WINDOW = 20
RSI_WINDOW = 14
RSI_MAX = 70.0       # asiri alimda girme

# Test edilecek likit hisseler
BACKTEST_UNIVERSE = [
    "AAPL", "MSFT", "NVDA", "GOOGL", "AMZN", "META",
    "JPM", "V", "JNJ", "PG", "KO", "XOM", "UNH", "CAT",
    "AVGO", "TXN", "PEP", "WMT", "HD", "LLY",
]


class BacktestAgent:
    """Stratejiyi gecmis veriyle test eder."""

    def __init__(
        self,
        tickers: Optional[List[str]] = None,
        years: float = 1.0,
        target_pct: float = TARGET_PCT,
        stop_pct: float = STOP_PCT,
        max_hold: int = MAX_HOLD_DAYS,
    ):
        self.tickers = tickers or BACKTEST_UNIVERSE
        self.years = years
        self.target_pct = target_pct
        self.stop_pct = stop_pct
        self.max_hold = max_hold

    # ------------------------------------------------------------------
    # GOSTERGELER
    # ------------------------------------------------------------------
    @staticmethod
    def _sma(values: List[float], window: int) -> List[Optional[float]]:
        out: List[Optional[float]] = [None] * len(values)
        for i in range(window - 1, len(values)):
            out[i] = sum(values[i - window + 1:i + 1]) / window
        return out

    @staticmethod
    def _rsi(closes: List[float], window: int = 14) -> List[Optional[float]]:
        out: List[Optional[float]] = [None] * len(closes)
        if len(closes) <= window:
            return out
        gains, losses = [], []
        for i in range(1, len(closes)):
            d = closes[i] - closes[i - 1]
            gains.append(max(d, 0.0))
            losses.append(max(-d, 0.0))
        avg_gain = sum(gains[:window]) / window
        avg_loss = sum(losses[:window]) / window
        out[window] = (
            100.0 if avg_loss == 0 else 100 - 100 / (1 + avg_gain / avg_loss)
        )
        for i in range(window + 1, len(closes)):
            avg_gain = (avg_gain * (window - 1) + gains[i - 1]) / window
            avg_loss = (avg_loss * (window - 1) + losses[i - 1]) / window
            out[i] = (
                100.0 if avg_loss == 0 else 100 - 100 / (1 + avg_gain / avg_loss)
            )
        return out

    # ------------------------------------------------------------------
    # VERI
    # ------------------------------------------------------------------
    def _history(self, ticker: str):
        """Son N yillik gunluk veriyi ceker."""
        try:
            import yfinance as yf
        except ImportError:
            return None

        try:
            tk = yf.Ticker(ticker)
            df = tk.history(period=f"{int(self.years * 365)}d", interval="1d")
            if df is None or len(df) < 60:
                return None
            return df
        except Exception as exc:  # noqa: BLE001
            logger.debug("%s verisi alinamadi: %s", ticker, exc)
            return None

    # ------------------------------------------------------------------
    # SIMULASYON
    # ------------------------------------------------------------------
    def _simulate(self, ticker: str, df) -> Dict[str, Any]:
        """Tek hisse icin stratejiyi uygular."""
        closes = [float(c) for c in df["Close"].tolist()]
        highs = [float(h) for h in df["High"].tolist()]
        lows = [float(l) for l in df["Low"].tolist()]

        sma = self._sma(closes, SMA_WINDOW)
        rsi = self._rsi(closes, RSI_WINDOW)

        trades: List[Dict[str, Any]] = []
        i = SMA_WINDOW + 1

        while i < len(closes) - 1:
            prev_sma, cur_sma = sma[i - 1], sma[i]
            prev_close, cur_close = closes[i - 1], closes[i]

            # GIRIS: 20G ort. kirilimi + RSI filtresi
            cross_up = (
                prev_sma is not None and cur_sma is not None
                and prev_close <= prev_sma and cur_close > cur_sma
            )
            rsi_ok = rsi[i] is None or rsi[i] < RSI_MAX

            if not (cross_up and rsi_ok):
                i += 1
                continue

            entry = closes[i]
            if entry <= 0:
                i += 1
                continue

            target = entry * (1 + self.target_pct / 100)
            stop = entry * (1 - self.stop_pct / 100)

            exit_price = None
            exit_reason = ""
            exit_idx = i

            # Ilerleyen gunleri tara
            for j in range(i + 1, min(i + 1 + self.max_hold, len(closes))):
                if lows[j] <= stop:
                    exit_price, exit_reason, exit_idx = stop, "STOP", j
                    break
                if highs[j] >= target:
                    exit_price, exit_reason, exit_idx = target, "HEDEF", j
                    break
            else:
                # Sure doldu - kapanista cik
                end = min(i + self.max_hold, len(closes) - 1)
                exit_price, exit_reason, exit_idx = closes[end], "SURE", end

            if exit_price is None:
                i += 1
                continue

            change_pct = ((exit_price - entry) / entry) * 100
            trades.append({
                "entry_date": str(df.index[i].date()),
                "exit_date": str(df.index[exit_idx].date()),
                "entry": round(entry, 2),
                "exit": round(exit_price, 2),
                "pct": round(change_pct, 2),
                "reason": exit_reason,
                "pnl_1000": round(1000 * change_pct / 100, 2),
            })

            # Sonraki giris (mum disinda)
            i = exit_idx + 1

        # Buy & Hold karsilastirmasi
        bh_pct = (
            ((closes[-1] - closes[SMA_WINDOW]) / closes[SMA_WINDOW]) * 100
            if len(closes) > SMA_WINDOW else 0.0
        )

        wins = len([t for t in trades if t["pct"] > 0])
        total = len(trades)
        avg = round(sum(t["pct"] for t in trades) / total, 2) if total else 0.0

        # Basit birlesik getiri (her islem ayri sermaye ile)
        compounded = 1.0
        for t in trades:
            compounded *= (1 + t["pct"] / 100)

        return {
            "ticker": ticker,
            "trades": total,
            "wins": wins,
            "win_rate": round((wins / total) * 100, 1) if total else 0.0,
            "avg_pct": avg,
            "compounded_pct": round((compounded - 1) * 100, 2) if total else 0.0,
            "buy_hold_pct": round(bh_pct, 2),
            "details": trades[:20],
        }

    # ------------------------------------------------------------------
    # ANA
    # ------------------------------------------------------------------
    def run(self, save: bool = True) -> Dict[str, Any]:
        results = []
        for tk in self.tickers:
            df = self._history(tk)
            if df is None:
                continue
            try:
                res = self._simulate(tk, df)
                if res["trades"] > 0:
                    results.append(res)
            except Exception as exc:  # noqa: BLE001
                logger.debug("%s simule edilemedi: %s", tk, exc)

        if not results:
            logger.warning("Backtest icin yeterli veri bulunamadi.")
            return {
                "ok": False,
                "error": "Yeterli geçmiş veri bulunamadı.",
                "generated_at": datetime.now().isoformat(timespec="seconds"),
            }

        total_trades = sum(r["trades"] for r in results)
        total_wins = sum(r["wins"] for r in results)
        win_rate = round((total_wins / total_trades) * 100, 1) if total_trades else 0.0
        avg_pct = round(
            sum(r["avg_pct"] * r["trades"] for r in results) / total_trades, 2
        ) if total_trades else 0.0
        avg_bh = round(sum(r["buy_hold_pct"] for r in results) / len(results), 2)

        data = {
            "ok": True,
            "generated_at": datetime.now().isoformat(timespec="seconds"),
            "period_days": int(self.years * 365),
            "strategy": {
                "target_pct": self.target_pct,
                "stop_pct": self.stop_pct,
                "max_hold_days": self.max_hold,
                "sma_window": SMA_WINDOW,
                "rsi_max": RSI_MAX,
            },
            "stocks_tested": len(results),
            "total_trades": total_trades,
            "total_wins": total_wins,
            "win_rate": win_rate,
            "avg_pct_per_trade": avg_pct,
            "avg_buy_hold_pct": avg_bh,
            "results": results,
        }

        # Kanitli iddia cumlesi
        data["claim"] = (
            f"Son 1 yılda {len(results)} hissede toplam {total_trades} işlem "
            f"testedik: % {win_rate} kazanma oranı, işlem başına "
            f"ortalama %{avg_pct:+.2f} (al-sat tut: %{avg_bh:+.2f})."
        )

        if save:
            try:
                cfg.DATA_DIR.mkdir(parents=True, exist_ok=True)
                RESULT_FILE.write_text(
                    json.dumps(data, ensure_ascii=False, indent=2),
                    encoding="utf-8",
                )
                logger.info("Backtest sonucu kaydedildi: %s", RESULT_FILE)
            except Exception as exc:  # noqa: BLE001
                logger.debug("Backtest kaydedilemedi: %s", exc)

        return data

    # ------------------------------------------------------------------
    # RAPOR
    # ------------------------------------------------------------------
    @staticmethod
    def format_report(data: Dict[str, Any]) -> str:
        if not data.get("ok"):
            return f"BACKTEST YAPILAMADI: {data.get('error', 'bilinmiyor')}"

        lines = [
            "=" * 60,
            "STRATEJI BACKTEST RAPORU",
            f"Tarih: {datetime.now().strftime('%d.%m.%Y %H:%M')}",
            f"Dönem: Son {data['period_days']} gün (gerçek veri)",
            "=" * 60,
            "",
            f"Hisse sayısı:        {data['stocks_tested']}",
            f"Toplam işlem:        {data['total_trades']}",
            f"Tutan işlem:         {data['total_wins']}",
            f"Kazanma oranı:       %{data['win_rate']}",
            f"İşlem başına ort.:   %{data['avg_pct_per_trade']:+.2f}",
            f"Al-sat tut (karşılaştırma): %{data['avg_buy_hold_pct']:+.2f}",
            "",
            "Strateji: 20G ort. kırılımı + RSI<70 | "
            f"Hedef +%{data['strategy']['target_pct']} | "
            f"Stop -%{data['strategy']['stop_pct']} | "
            f"Maks {data['strategy']['max_hold_days']} gün",
            "",
            "-" * 60,
            "HİSSE BAZLI",
            "-" * 60,
        ]
        for r in sorted(data["results"], key=lambda x: -x["win_rate"]):
            lines.append(
                f"  {r['ticker']:6s} {r['trades']:3d} işlem | "
                f"%{r['win_rate']:5.1f} tuttu | "
                f"ort %{r['avg_pct']:+.2f} | "
                f"al-sat tut %{r['buy_hold_pct']:+.2f}"
            )
        lines.extend(["", "Yatırım tavsiyesi değildir.", "=" * 60])
        return "\n".join(lines)

    @staticmethod
    def format_claim(data: Dict[str, Any]) -> str:
        """Tweet'e konabilecek kisa kanit cumlesi."""
        if not data.get("ok"):
            return ""
        return (
            f"📊 Backtest (son 1 yıl, {data['stocks_tested']} hisse, "
            f"{data['total_trades']} işlem): "
            f"%{data['win_rate']} kazanma oranı, "
            f"işlem başına %{data['avg_pct_per_trade']:+.2f}."
        )


def get_backtest_agent() -> BacktestAgent:
    return BacktestAgent()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    agent = get_backtest_agent()
    data = agent.run()
    print(BacktestAgent.format_report(data))
    print()
    print("TWEET CÜMLESİ:")
    print(BacktestAgent.format_claim(data))

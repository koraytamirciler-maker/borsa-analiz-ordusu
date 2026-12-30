"""
Portfoy Simulasyonu (Portfolio Simulator)

Sanal portfoy olusturur, secilen hisseleri ekler, toplam kazanci takip eder.
Canli NASDAQ verisiyle calisir.
"""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

import logging

import config as cfg

logger = logging.getLogger(__name__)

DATA_FILE = cfg.DATA_DIR / "portfoy.json"

try:
    import yfinance as yf
    HAS_YFINANCE = True
except ImportError:
    HAS_YFINANCE = False


class PortfolioSimulator:
    """Sanal portfoy simulasyonu."""

    def __init__(self, initial_capital: float = 10000.0):
        self.data_file = DATA_FILE
        self.data_file.parent.mkdir(parents=True, exist_ok=True)
        self.initial_capital = initial_capital
        self.state = self._load()

    def _load(self) -> Dict[str, Any]:
        if self.data_file.exists():
            try:
                return json.loads(self.data_file.read_text(encoding="utf-8"))
            except Exception:  # noqa: BLE001
                pass
        return {
            "initial_capital": self.initial_capital,
            "cash": self.initial_capital,
            "holdings": [],
            "transactions": [],
            "created_at": datetime.now().isoformat(),
        }

    def _save(self) -> None:
        self.data_file.write_text(
            json.dumps(self.state, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    def buy(self, ticker: str, shares: float, price: float, reason: str = "") -> bool:
        """Hisse satin alir."""
        cost = shares * price
        if cost > self.state["cash"]:
            return False

        self.state["cash"] -= cost

        # Mevcut pozisyonu guncelle
        for h in self.state["holdings"]:
            if h["ticker"] == ticker:
                total_shares = h["shares"] + shares
                h["avg_price"] = (h["avg_price"] * h["shares"] + price * shares) / total_shares
                h["shares"] = total_shares
                h["updated_at"] = datetime.now().isoformat()
                break
        else:
            self.state["holdings"].append({
                "ticker": ticker,
                "shares": shares,
                "avg_price": price,
                "bought_at": datetime.now().isoformat(),
            })

        self.state["transactions"].append({
            "type": "BUY",
            "ticker": ticker,
            "shares": shares,
            "price": price,
            "total": cost,
            "reason": reason,
            "date": datetime.now().isoformat(),
        })

        self._save()
        return True

    def get_portfolio_value(self) -> Dict[str, Any]:
        """Portfoyun guncel degerini hesaplar."""
        holdings_value = 0.0
        holdings_detail = []

        for h in self.state["holdings"]:
            current_price = self._get_current_price(h["ticker"])
            value = h["shares"] * current_price
            cost_basis = h["shares"] * h["avg_price"]
            pnl = value - cost_basis
            pnl_pct = (pnl / cost_basis * 100) if cost_basis > 0 else 0
            holdings_value += value

            holdings_detail.append({
                "ticker": h["ticker"],
                "shares": h["shares"],
                "avg_price": round(h["avg_price"], 2),
                "current_price": round(current_price, 2),
                "value": round(value, 2),
                "pnl": round(pnl, 2),
                "pnl_percent": round(pnl_pct, 2),
            })

        total_value = self.state["cash"] + holdings_value
        total_pnl = total_value - self.initial_capital
        total_pnl_pct = (total_pnl / self.initial_capital * 100) if self.initial_capital > 0 else 0

        return {
            "cash": round(self.state["cash"], 2),
            "holdings_value": round(holdings_value, 2),
            "total_value": round(total_value, 2),
            "initial_capital": self.initial_capital,
            "total_pnl": round(total_pnl, 2),
            "total_pnl_percent": round(total_pnl_pct, 2),
            "holdings": holdings_detail,
            "transaction_count": len(self.state["transactions"]),
        }

    def _get_current_price(self, ticker: str) -> float:
        if HAS_YFINANCE:
            try:
                tk = yf.Ticker(ticker)
                hist = tk.history(period="1d")
                if not hist.empty:
                    return float(hist["Close"].iloc[-1])
            except Exception:  # noqa: BLE001
                pass
        return 100.0

    def format_for_tweet(self) -> str:
        """Portfoy durumunu tweet metnine cevirir."""
        v = self.get_portfolio_value()
        lines = []
        lines.append("PORTFOY DURUMU")
        lines.append(f"Baslangic: ${v['initial_capital']:,.0f}")
        lines.append(f"Suanki Deger: ${v['total_value']:,.2f}")
        lines.append(f"K/Z: ${v['total_pnl']:,.2f} (%{v['total_pnl_percent']})")
        lines.append(f"Nakit: ${v['cash']:,.2f}")
        lines.append("")
        for h in v["holdings"]:
            yon = "+" if h["pnl"] >= 0 else ""
            lines.append(
                f"  {h['ticker']}: {h['shares']} hisse | "
                f"${h['current_price']:,.2f} | K/Z: {yon}{h['pnl']:.2f} ({yon}{h['pnl_percent']:.1f}%)"
            )
        lines.append("")
        lines.append("Sanal portfoy simulasyonudur.")
        lines.append("#Portfoy #Borsa #Yatirim")
        return "\n".join(lines)

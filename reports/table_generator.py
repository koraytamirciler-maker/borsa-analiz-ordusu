"""
Tablo Üretici

Tweet içeriğine dahil edilecek Markdown tabloları üretir.
"""

from __future__ import annotations

from typing import Optional


class TableGenerator:
    """İşlem özet tablosu üretir."""

    def generate_trade_table(
        self,
        ticker: str,
        entry_date: str,
        entry_price: float,
        target_price: float,
        reason: str,
        exit_date: Optional[str] = None,
    ) -> str:
        rows = [
            ("Hisse", ticker),
            ("Giris Tarihi", entry_date),
            ("Cikis Tarihi", exit_date or "-"),
            ("Giris Fiyati", "$" + format(entry_price, ",.2f")),
            ("Hedef Cikis Fiyati", "$" + format(target_price, ",.2f")),
            ("Olası Kar %", format(((target_price - entry_price) / entry_price * 100), "+.2f") + "%"),
            ("YTD Bazlı Degil", "Evet"),
            ("Gerekce", reason),
        ]

        md = "| Oge | Deger |\n|-----|-------|\n"
        for key, val in rows:
            md += "| " + key + " | " + val + " |\n"
        return md

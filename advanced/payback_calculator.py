"""
Geri Getiri Suresi Hesaplayici (Payback Period Calculator)

Yatirilan paranin kac yilda geri geldigini hesaplar.
Iki yontem:
1. Sadece temettu geliriyle: Yatirim / Yillik Net Temettu
2. Temettu + fiyat artisiyla: Toplam nakit akisi / Yatirim
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional

import logging

logger = logging.getLogger(__name__)


class PaybackCalculator:
    """Geri getiri suresi (payback period) hesaplayici."""

    def calculate(
        self,
        investment_usd: float,
        annual_dividend_per_share: float,
        shares_bought: float,
        net_dividend_per_share: float,
        historical_price: float,
        current_price: float,
        years_back: int,
    ) -> Dict[str, Any]:
        """
        Geri getiri suresini hesaplar.

        Donus:
        - payback_years_dividend: Sadece temettuyle kac yilda geri gelir
        - payback_years_total: Temettu + fiyat artisiyla kac yilda geri gelir
        - annual_dividend_income: Yillik temettu geliri (net)
        - annual_price_appreciation: Yillik fiyat artisi (tahmini)
        - total_annual_cashflow: Yillik toplam nakit akisi
        """
        # Yillik net temettu geliri
        annual_dividend_income = net_dividend_per_share * shares_bought

        # Yillik fiyat artisi (gecmis veriden)
        if years_back > 0 and historical_price > 0:
            total_price_gain = (current_price - historical_price) * shares_bought
            annual_price_appreciation = total_price_gain / years_back
        else:
            annual_price_appreciation = 0.0

        # Toplam yillik nakit akisi
        total_annual_cashflow = annual_dividend_income + annual_price_appreciation

        # 1. Sadece temettuyle geri getiri (temettuler harcanirsa)
        if annual_dividend_income > 0:
            payback_years_dividend = investment_usd / annual_dividend_income
        else:
            payback_years_dividend = float("inf")

        # 2. Temettu + fiyat artisiyla geri getiri
        if total_annual_cashflow > 0:
            payback_years_total = investment_usd / total_annual_cashflow
        else:
            payback_years_total = float("inf")

        # 3. Temettuler OTOMATIK GERI YATIRILIRSA (bileşik getiri)
        #    Temettü geliri her yıl yeni hisse alir, getiri buyur.
        #    Geri ödeme esit parcalara bolunur: (1+y)^t = 2 -> t = ln2/ln(1+y)
        #    Burada y = yillik temettu getiri orani
        if investment_usd > 0 and annual_dividend_income > 0:
            yearly_yield = annual_dividend_income / investment_usd  # ornek: 0.04
            if yearly_yield > 0:
                import math
                payback_years_reinvested = math.log(2) / math.log(1 + yearly_yield)
            else:
                payback_years_reinvested = float("inf")
        else:
            payback_years_reinvested = float("inf")

        # Yeniden yatirimla olusan toplam birikim (ilk yil sonrasi)
        reinvested_value_10y = None
        if investment_usd > 0 and annual_dividend_income > 0:
            y = annual_dividend_income / investment_usd
            reinvested_value_10y = round(investment_usd * ((1 + y) ** 10), 2)

        # Yillik temettu getiri orani
        dividend_yield_percent = (annual_dividend_income / investment_usd * 100) if investment_usd > 0 else 0

        # Yillik toplam getiri orani
        total_return_percent = (total_annual_cashflow / investment_usd * 100) if investment_usd > 0 else 0

        return {
            "investment_usd": investment_usd,
            "shares_bought": shares_bought,
            "annual_dividend_income": round(annual_dividend_income, 2),
            "annual_price_appreciation": round(annual_price_appreciation, 2),
            "total_annual_cashflow": round(total_annual_cashflow, 2),
            "payback_years_dividend": round(payback_years_dividend, 1) if payback_years_dividend != float("inf") else None,
            "payback_years_total": round(payback_years_total, 1) if payback_years_total != float("inf") else None,
            "payback_years_reinvested": round(payback_years_reinvested, 1) if payback_years_reinvested != float("inf") else None,
            "reinvested_value_10y": reinvested_value_10y,
            "dividend_yield_percent": round(dividend_yield_percent, 2),
            "total_return_percent": round(total_return_percent, 2),
            "annual_dividend_per_share": annual_dividend_per_share,
            "net_dividend_per_share": net_dividend_per_share,
            "current_price": current_price,
            "historical_price": historical_price,
            "years_back": years_back,
        }

    def calculate_for_scenarios(
        self,
        investment_usd: float,
        scenarios: List[Dict[str, Any]],
        net_dividend_per_share: float,
    ) -> List[Dict[str, Any]]:
        """Tum senaryolar icin geri getiri suresi hesaplar."""
        results = []
        for s in scenarios:
            calc = self.calculate(
                investment_usd=investment_usd,
                annual_dividend_per_share=s.get("annual_dividend_income_usd", 0) / max(s.get("shares_bought", 1), 1),
                shares_bought=s.get("shares_bought", 0),
                net_dividend_per_share=net_dividend_per_share,
                historical_price=s.get("historical_price_usd", 0),
                current_price=s.get("current_price_usd", 0),
                years_back=s.get("years_back", 0),
            )
            results.append(calc)
        return results

    def format_for_tweet(self, payback_data: Dict[str, Any]) -> str:
        """Geri getiri suresini tweet metnine cevirir."""
        lines = []

        # Temettu ile geri getiri
        pb_div = payback_data.get("payback_years_dividend")
        if pb_div is not None:
            if pb_div <= 1:
                lines.append(f"GERI GETIRI: {pb_div * 12:.0f} ayda (sadece temettu ile)")
            else:
                lines.append(f"GERI GETIRI: {pb_div:.1f} yilda (sadece temettu ile)")

        # Toplam ile geri getiri
        pb_total = payback_data.get("payback_years_total")
        if pb_total is not None:
            if pb_total <= 1:
                lines.append(f"GERI GETIRI: {pb_total * 12:.0f} ayda (temettu + fiyat artisi)")
            else:
                lines.append(f"GERI GETIRI: {pb_total:.1f} yilda (temettu + fiyat artisi)")

        # Yillik gelirler
        lines.append("")
        lines.append(f"Yillik Temettu: ${payback_data.get('annual_dividend_income', 0):,.2f}")
        lines.append(f"Yillik Fiyat Artisi: ${payback_data.get('annual_price_appreciation', 0):,.2f}")
        lines.append(f"Yillik Toplam Gelir: ${payback_data.get('total_annual_cashflow', 0):,.2f}")
        lines.append("")
        lines.append(f"Temettu Getirisi: %{payback_data.get('dividend_yield_percent', 0)}")
        lines.append(f"Toplam Getiri: %{payback_data.get('total_return_percent', 0)}")

        return "\n".join(lines)

    def format_short_for_tweet(self, payback_data: Dict[str, Any]) -> str:
        """Kisa format - tweet icin ozet."""
        pb_total = payback_data.get("payback_years_total")
        pb_div = payback_data.get("payback_years_dividend")

        parts = []

        if pb_total is not None:
            if pb_total <= 1:
                parts.append(f"Para {pb_total * 12:.0f} ayda geri gelir")
            else:
                parts.append(f"Para {pb_total:.1f} yilda geri gelir")

        if pb_div is not None:
            if pb_div <= 1:
                parts.append(f"(Sadece temettu: {pb_div * 12:.0f} ay)")
            else:
                parts.append(f"(Sadece temettu: {pb_div:.1f} yil)")

        annual_income = payback_data.get("total_annual_cashflow", 0)
        parts.append(f"Yillik gelir: ${annual_income:,.0f}")

        return " | ".join(parts)

    def format_detailed_for_report(self, payback_data: Dict[str, Any]) -> str:
        """Detayli format - rapor icin."""
        lines = []
        lines.append("=" * 50)
        lines.append("GERI GETIRI SURESI ANALIZI")
        lines.append("=" * 50)
        lines.append("")
        lines.append(f"Yatirim: ${payback_data.get('investment_usd', 0):,.0f}")
        lines.append(f"Hisse: {payback_data.get('shares_bought', 0)} adet")
        lines.append(f"Guncel Fiyat: ${payback_data.get('current_price', 0):,.2f}")
        lines.append("")

        lines.append("YILLIK GELIRLER:")
        lines.append(f"  Temettu Geliri:     ${payback_data.get('annual_dividend_income', 0):,.2f}")
        lines.append(f"  Fiyat Artisi (tah.): ${payback_data.get('annual_price_appreciation', 0):,.2f}")
        lines.append(f"  TOPLAM:             ${payback_data.get('total_annual_cashflow', 0):,.2f}")
        lines.append("")

        lines.append("GERI GETIRI SURESI:")
        pb_div = payback_data.get("payback_years_dividend")
        pb_total = payback_data.get("payback_years_total")

        if pb_div is not None:
            lines.append(f"  Sadece Temettu ile:      {pb_div:.1f} yil ({pb_div * 12:.0f} ay)")
        else:
            lines.append(f"  Sadece Temettu ile:      Sonsuz (temettu yok)")

        if pb_total is not None:
            lines.append(f"  Temettu + Fiyat Artisi:  {pb_total:.1f} yil ({pb_total * 12:.0f} ay)")
        else:
            lines.append(f"  Temettu + Fiyat Artisi:  Sonsuz")
        lines.append("")

        lines.append("GETIRI ORANLARI:")
        lines.append(f"  Yillik Temettu Getirisi: %{payback_data.get('dividend_yield_percent', 0)}")
        lines.append(f"  Yillik Toplam Getiri:    %{payback_data.get('total_return_percent', 0)}")
        lines.append("")
        lines.append("=" * 50)

        return "\n".join(lines)

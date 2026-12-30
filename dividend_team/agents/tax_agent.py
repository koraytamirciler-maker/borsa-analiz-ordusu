"""
Tax Agent - Turkiye Vergi ve Brut/Net Gelir

Is basinda:
- Turkiye'de i vergi dilimini arastirir
- Temettu gelirinin brüt ve net hesabi yapar
- ABD temettu reteni (%15) ve Turkiye geliri vergisi hesaplar
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict

import logging

from .base import BaseDividendAgent, DividendResult, DividendAgentStatus
from ..config import (
    USE_MOCK_DATA,
    TAX_BRACKETS_TRY,
    US_WITHHOLDING_TAX,
)

logger = logging.getLogger(__name__)


class TaxAgent(BaseDividendAgent):
    """Turkiye vergi dilimi ve brüt/net gelir hesaplayan ajan."""

    def __init__(self, use_mock_data: bool = USE_MOCK_DATA):
        super().__init__("Vergi Ajani (Turkiye)", use_mock_data=use_mock_data)

    def _execute(self, context: Dict[str, Any]) -> DividendResult:
        # Temettu geliri (yillik, USD)
        annual_dividend_usd = context.get("annual_dividend_usd", 5.10)
        shares = context.get("shares", 100)
        usd_try_rate = context.get("usd_try_rate", 34.0)  # Mock kur

        # Brüt temettu geliri (USD ve TL)
        gross_usd = annual_dividend_usd * shares
        gross_try = gross_usd * usd_try_rate

        # ABD temettu reteni %15
        us_withholding = gross_usd * US_WITHHOLDING_TAX
        after_us_withholding_usd = gross_usd - us_withholding

        # Turkiye geliri vergisi (basitleştirilmiş dilimler)
        # Burada temettu geliri icin Turkiye'de aplicable dilim hesaplanir
        taxable_try = after_us_withholding_usd * usd_try_rate
        turkish_tax_try = self._calculate_turkish_tax(taxable_try)
        turkish_tax_usd = turkish_tax_try / usd_try_rate

        net_usd = after_us_withholding_usd - turkish_tax_usd
        net_try = net_usd * usd_try_rate

        effective_tax_rate = ((gross_usd - net_usd) / gross_usd * 100) if gross_usd > 0 else 0

        summary = (
            f"Brüt: ${gross_usd:,.2f} | ABD reteni: ${us_withholding:,.2f} | "
            f"Tr Vergisi: ${turkish_tax_usd:,.2f} | Net: ${net_usd:,.2f} "
            f"(%{effective_tax_rate:.1f} vergi)"
        )

        return DividendResult(
            agent_name=self.name,
            timestamp=datetime.now(),
            status=DividendAgentStatus.COMPLETED,
            data={
                "gross_usd": round(gross_usd, 2),
                "gross_try": round(gross_try, 2),
                "us_withholding_usd": round(us_withholding, 2),
                "us_withholding_pct": US_WITHHOLDING_TAX * 100,
                "after_us_withholding_usd": round(after_us_withholding_usd, 2),
                "taxable_try": round(taxable_try, 2),
                "turkish_tax_try": round(turkish_tax_try, 2),
                "turkish_tax_usd": round(turkish_tax_usd, 2),
                "net_usd": round(net_usd, 2),
                "net_try": round(net_try, 2),
                "effective_tax_rate_pct": round(effective_tax_rate, 2),
                "usd_try_rate": usd_try_rate,
                "shares": shares,
                "annual_dividend_per_share_usd": annual_dividend_usd,
            },
            summary=summary,
            confidence=0.75,
            metadata={"currency_pair": "USD/TRY"},
        )

    def _calculate_turkish_tax(self, amount_try: float) -> float:
        """Basitleştirilmiş Turkiye gelir vergisi dilimi hesabi."""
        tax = 0.0
        remaining = amount_try
        for lower, upper, rate in TAX_BRACKETS_TRY:
            if remaining <= 0:
                break
            taxable_in_bracket = min(remaining, upper - lower)
            if taxable_in_bracket > 0:
                tax += taxable_in_bracket * rate
                remaining -= taxable_in_bracket
        return round(tax, 2)

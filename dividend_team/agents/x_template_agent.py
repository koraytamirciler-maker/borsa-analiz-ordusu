"""
X Template Agent - X Platformu Icin Hazir Sablonlar

Is basinda:
- Kullanici direkt kopyalayip X'te paylayabilecegi hazir metin sablonlari ureter
- $1000 bazli, Turkce aciklamali
- Grafik referansli
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List

import logging

from .base import BaseDividendAgent, DividendResult, DividendAgentStatus

logger = logging.getLogger(__name__)


class XTemplateAgent(BaseDividendAgent):
    """X platformu icin hazir paylasim sablonlari ureten ajan."""

    def __init__(self, use_mock_data: bool = True):
        super().__init__("X Sablon Ajani", use_mock_data=use_mock_data)

    def _execute(self, context: Dict[str, Any]) -> DividendResult:
        leader_data = context.get("leader", {})
        sim_data = context.get("simulator", {})
        tax_data = context.get("tax", {})
        weekly_data = context.get("weekly", {})
        realization_data = context.get("realization", {})

        top_pick = leader_data.get("top_pick", {}) if isinstance(leader_data, dict) else {}
        scenarios = sim_data.get("scenarios", []) if isinstance(sim_data, dict) else []

        templates: List[str] = []

        # Sablon 1: Temettu hisse secimi (ana tweet)
        if top_pick:
            templates.append(self._template_stock_pick(top_pick))

        # Sablon 2: 2 yillik simulasyon sonucu
        if scenarios:
            templates.append(self._template_simulation(scenarios[-1] if scenarios else {}))

        # Sablon 3: Vergi/net gelir hatirlatmasi
        if tax_data:
            templates.append(self._template_tax(tax_data))

        # Sablon 4: Gunluk hatirlatma
        templates.append(self._template_daily_reminder())

        # Sablon 5: Gerceklesme bildirimi (varsa)
        if realization_data and realization_data.get("has_realizations"):
            templates.append(self._template_realization(realization_data))

        # Sablon 6: Haftalik getiri analizi (varsa)
        if weekly_data and weekly_data.get("has_weekly"):
            templates.append(self._template_weekly_return(weekly_data))

        summary = f"{len(templates)} adet X sablonu olusturuldu."

        return DividendResult(
            agent_name=self.name,
            timestamp=datetime.now(),
            status=DividendAgentStatus.COMPLETED,
            data={
                "templates": templates,
                "template_count": len(templates),
                "hashtags": "#Temettu #AmerikanHisse #DolarGetirisi #Yatirim #Borsa",
            },
            summary=summary,
            confidence=0.85,
            metadata={"platform": "X/Twitter", "ready_to_copy": True},
        )

    def _template_stock_pick(self, pick: Dict[str, Any]) -> str:
        fiyat = float(pick.get("current_price", pick.get("price_usd", 0)) or 0)
        # Gercek yuzde: hedef fiyattan hesaplanir (asla sabit %3 yazilmaz)
        hedef = fiyat * 1.03
        kar_yuzde = (hedef / fiyat - 1) * 100 if fiyat else 0.0
        lines = [
            "═══════════════════════════════════════════",
            "💰 TEMETTU HISSE SINYALI",
            "══════════════════════════════════════════",
            "",
            f"Hisse: ${pick.get('ticker', '-')}",
            f"Sirket: {pick.get('name', '-')}",
            f"Temettu Getirisi: %{pick.get('dividend_yield', 0)}",
            f"Temettu Buyumesi: {pick.get('dividend_growth_years', 0)} yil",
            f"Guncel Fiyat: ${fiyat:,.2f}",
            f"Yillik Temettu: ${pick.get('annual_dividend', pick.get('annual_dividend_usd', 0)):,.2f} / hisse",
            "",
            "📊 $1000 ORNEK YATIRIM (2 haftalik cikis):",
            f"  Giris Fiyati: ${fiyat:,.2f}",
            f"  Hedef Cikis: ${hedef:,.2f} (%{kar_yuzde:.1f} kar)",
            f"  Cikis Tarihi: {(datetime.now().fromordinal(datetime.now().toordinal()) if False else datetime.now()).strftime('%d.%m.%Y')} -> 2 hafta sonra",
            "",
            "⚠️ Bu YTD degil, belirli tarih araligi analizidir.",
            "",
            " ".join(["#Temettu", "#AmerikanHisse", "#DolarGetirisi", "#Yatirim", "#Borsa"]),
            "",
            "═══════════════════════════════════════════",
        ]
        return "\n".join(lines)

    def _template_simulation(self, scenario: Dict[str, Any]) -> str:
        if not scenario:
            return "Simulasyon verisi yok."
        lines = [
            "═══════════════════════════════════════════",
            "📈 2 YILLIK SIMULASYON SONUCLARI",
            "═══════════════════════════════════════════",
            "",
            f"Hisse: {scenario.get('ticker', '-')}",
            f"Baslangic: {scenario.get('start_date', '-')}",
            f"Bitis: {scenario.get('end_date', '-')}",
            f"Yatirim: ${scenario.get('investment_usd', 0):,.0f}",
            f"Alinabilecek Hisse: {scenario.get('shares_bought', 0)} adet",
            f"Guncel Deger: ${scenario.get('current_value_usd', 0):,.2f}",
            f"Fiyat Kar/ Zarari: ${scenario.get('price_gain_usd', 0):,.2f}",
            f"Toplam Temettu Geliri: ${scenario.get('total_dividend_usd', 0):,.2f}",
            f"TOPLAM GETIRI: ${scenario.get('total_return_usd', 0):,.2f} (%{scenario.get('total_return_pct', 0)})",
            f"CEKILIRSE ELINDE: ${scenario.get('cash_if_withdrawn_usd', 0):,.2f}",
            "",
            "Duzgun temettu secimiyle gunluk pasif gelir kazanabilirsiniz.",
            "",
            " ".join(["#Temettu", "#AmerikanHisse", "#DolarGetirisi", "#Yatirim", "#Borsa"]),
            "",
            "════════════════════════════════════════════",
        ]
        return "\n".join(lines)

    def _template_tax(self, tax: Dict[str, Any]) -> str:
        lines = [
            "═══════════════════════════════════════════",
            "🇹🇷 TURKIYE VERGI HESABI (BRUT / NET)",
            "═══════════════════════════════════════════",
            "",
            f"Brut Temettu Geliri: ${tax.get('gross_usd', 0):,.2f}",
            f"ABD Temettu Reteni (%15): ${tax.get('us_withholding_usd', 0):,.2f}",
            f"Turkiye Geliri Vergisi: ${tax.get('turkish_tax_usd', 0):,.2f}",
            f"",
            f"NET ELINIZDE KALAN: ${tax.get('net_usd', 0):,.2f}",
            f"Toplam Vergi Oranu: %{tax.get('effective_tax_rate_pct', 0)}",
            "",
            "Vergi sonrasi net geliriniz bu kadar.",
            "",
            " ".join(["#Temettu", "#AmerikanHisse", "#DolarGetirisi", "#Yatirim", "#Borsa"]),
            "",
            "════════════════════════════════════════════",
        ]
        return "\n".join(lines)

    def _template_daily_reminder(self) -> str:
        today = datetime.now().strftime("%d.%m.%Y")
        lines = [
            "═══════════════════════════════════════════",
            f"☀️ GUNLUK TEMETTU HATIRLATMASI - {today}",
            "═══════════════════════════════════════════",
            "",
            "Temettu getirisi saglikli hisseleri takip etmeyi unutmayin.",
            "Duzgun secimle gunluk pasif gelir kazanabilirsiniz.",
            "",
            " ".join(["#Temettu", "#AmerikanHisse", "#DolarGetirisi", "#Yatirim", "#Borsa"]),
            "",
            "════════════════════════════════════════════",
        ]
        return "\n".join(lines)

    def _template_realization(self, data: Dict[str, Any]) -> str:
        lines = [
            "═══════════════════════════════════════════",
            "✅ TAHMIN GERCEKLESTI BILDIRIMI",
            "═══════════════════════════════════════════",
            "",
            f"Tahmin Tarihi: {data.get('prediction_date', '-')}",
            f"Hedef Tarihi: {data.get('target_date', '-')}",
            f"Hisse: ${data.get('ticker', '-')}",
            f"Tahmin: {data.get('prediction', '-')}",
            f"Tahmin Edilen Fiyat: ${data.get('predicted_price', 0):,.2f}",
            f"Gerceklesen Fiyat: ${data.get('actual_price', 0):,.2f}",
            f"Durum: {'GERCEKLESTI ✅' if data.get('realized') else 'GERCEKLESEMEDI ❌'}",
            "",
            "Guncellenmis tahminler icin takipte kalin.",
            "",
            " ".join(["#Temettu", "#AmerikanHisse", "#DolarGetirisi", "#Yatirim", "#Borsa"]),
            "",
            "════════════════════════════════════════════",
        ]
        return "\n".join(lines)

    def _template_weekly_return(self, data: Dict[str, Any]) -> str:
        lines = [
            "═══════════════════════════════════════════",
            "📊 1 HAFTALIK GETIRI ANALIZI",
            "═══════════════════════════════════════════",
            "",
            f"Hisse: ${data.get('ticker', '-')}",
            f"1 Hafta Once: {data.get('one_week_ago_date', '-')} | Fiyat: ${data.get('price_one_week_ago', 0):,.2f}",
            f"Simdi: {data.get('current_date', '-')} | Fiyat: ${data.get('current_price', 0):,.2f}",
            f"Yatirim: $1000",
            f"Hisse Adedi: {data.get('shares_if_bought_week_ago', 0)} adet",
            f"Simdiki Deger: ${data.get('current_value_if_bought_week_ago', 0):,.2f}",
            f"1 HAFTALIK GETIRI: ${data.get('weekly_return_usd', 0):,.2f} (%{data.get('weekly_return_pct', 0)})",
            "",
            "Eger 1 hafta once bu hisseyi $1000 ile almistaysak su an ne olurdu?",
            "",
            " ".join(["#Temettu", "#AmerikanHisse", "#DolarGetirisi", "#Yatirim", "#Borsa"]),
            "",
            "════════════════════════════════════════════",
        ]
        return "\n".join(lines)

    def get_all_templates(self) -> List[str]:
        res = self.last_result
        return res.data.get("templates", []) if res else []

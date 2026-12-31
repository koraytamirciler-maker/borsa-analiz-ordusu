"""
Advanced Integration - Ileri Seviye Ozellik Entegrasyonu

Bu modul, x_paylasim_generator.py ile ileri seviye ozellikleri birlestirir.
Tek bir fonksiyon cagirilariyla tum analizler yapilir ve tweet'ler zenginlestirilir.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

import logging

import config as cfg

logger = logging.getLogger(__name__)

try:
    from .technical_indicators import TechnicalIndicators
    from .win_rate_tracker import WinRateTracker
    from .portfolio_simulator import PortfolioSimulator
    from .currency_impact import CurrencyImpact
    from .sector_analyzer import SectorAnalyzer
    from .risk_metrics import RiskMetrics
    from .earnings_calendar import EarningsCalendar
    from .monthly_report import MonthlyReporter
    from .payback_calculator import PaybackCalculator
    from .web_dashboard import generate_dashboard_html
    HAS_ADVANCED = True
except ImportError as e:
    logger.warning("Ileri seviye ozellikler yuklenemedi: %s", e)
    HAS_ADVANCED = False


class AdvancedAnalyzer:
    """Ileri seviye analizleri birlestiren ana sinif."""

    def __init__(self, use_mock_data: bool = False):
        self.use_mock_data = use_mock_data
        if HAS_ADVANCED:
            self.technical = TechnicalIndicators(use_mock_data=use_mock_data)
            self.win_tracker = WinRateTracker()
            self.portfolio = PortfolioSimulator(initial_capital=10000.0)
            self.currency = CurrencyImpact(use_mock_data=use_mock_data)
            self.sector = SectorAnalyzer(use_mock_data=use_mock_data)
            self.risk = RiskMetrics(use_mock_data=use_mock_data)
            self.earnings = EarningsCalendar(use_mock_data=use_mock_data)
            self.monthly = MonthlyReporter()
            self.payback = PaybackCalculator()

    def enrich_tweet1(
        self,
        ticker: str,
        entry_price: float,
        target_price: float,
        entry_date: str,
        exit_date: str,
        reason: str,
    ) -> Dict[str, Any]:
        """
        Tweet 1'i (2 haftada %3) teknik analiz, risk ve haberlerle zenginlestirir.
        Donus: zenginlestirilmis tweet metni + ek veriler
        """
        if not HAS_ADVANCED:
            return {"text": self._basic_tweet1(ticker, entry_price, target_price, entry_date, exit_date, reason)}

        parts: List[str] = []

        # Gercek yuzde (sabit %3 YAZMA - grafige ve gercek hesaba uymali)
        profit_pct = 0.0
        if entry_price > 0:
            profit_pct = (target_price / entry_price - 1) * 100

        # Baslik
        parts.append(f"2 HAFTADA %{profit_pct:.1f} GETIRI HEDEFI")
        parts.append("")

        # Hisse bilgileri
        parts.append(f"Hisse: ${ticker}")
        parts.append(f"Giris Tarihi: {entry_date}")
        parts.append(f"Giris Fiyati: ${entry_price:,.2f}")
        parts.append(f"Hedef Cikis: ${target_price:,.2f} (%{profit_pct:.1f} kar)")
        parts.append(f"Cikis Tarihi: {exit_date}")
        parts.append("")

        # Teknik analiz
        tech = self.technical.analyze(ticker)
        parts.append("TEKNIK GOSTERGELER:")
        parts.append(f"  RSI: {tech.get('rsi', '-')} | Sinyal: {tech.get('overall_signal', '-')}")
        parts.append(f"  20G Ort: ${tech.get('sma_20', 0):,.2f} | 50G Ort: ${tech.get('sma_50', 0):,.2f}")

        signals = tech.get("signals", [])
        for s in signals[:3]:
            parts.append(f"  - {s}")
        parts.append("")

        # Risk analizi
        risk = self.risk.analyze(ticker)
        parts.append("RISK:")
        parts.append(f"  Volatilite: %{risk.get('annual_volatility_percent', 0)}")
        parts.append(f"  Maks Dusus: %{risk.get('max_drawdown_percent', 0)}")
        parts.append(f"  Risk Seviyesi: {risk.get('risk_level', '-')}")

        # Stop-loss ve risk/getiri orani
        try:
            from .risk_manager import get_risk_manager
            rm = get_risk_manager()
            risk_data = rm.calculate(
                ticker=ticker,
                entry_price=entry_price,
                target_price=target_price,
                stock_type="borsa",
            )
            risk_section = rm.format_tweet_section(risk_data)
            if risk_section:
                parts.append("")
                parts.append(risk_section)
        except Exception as exc:  # noqa: BLE001
            logger.debug("Risk yonetimi eklenemedi: %s", exc)
        parts.append("")

        # Kur etkisi
        impact = self.currency.analyze_impact(
            usd_return=target_price - entry_price,
            investment_usd=entry_price,
            holding_days=14,
        )
        parts.append("KUR ETKISI:")
        parts.append(f"  USD/TRY: {impact.get('current_rate', 0):.4f}")
        parts.append(f"  TL Getirisi: {impact.get('try_return', 0):,.2f} TL")
        parts.append("")

        # Gerekce
        parts.append(f"Gerekce: {reason}")
        parts.append("")

        # Kazanma orani
        stats = self.win_tracker.get_stats()
        parts.append(f"KAZANMA ORANI: %{stats.get('win_rate_percent', 0)} "
                     f"({stats.get('wins', 0)}/{stats.get('checked', 0)})")
        parts.append("")

        # Yasal
        parts.append("YTD degil, belirli tarih araligi analizi.")
        parts.append("Yatirim tavsiyesi degildir.")
        parts.append("")
        parts.append(f"#NASDAQ #Borsa #Yatirim #{ticker}")

        text = "\n".join(parts)

        # Tahmini kaydet
        self.win_tracker.add_prediction(
            ticker=ticker,
            prediction="YUKSELIS",
            entry_price=entry_price,
            target_price=target_price,
            entry_date=entry_date,
            target_date=exit_date,
            concept="2_hafta_3_yuzde",
        )

        return {
            "text": text,
            "technical": tech,
            "risk": risk,
            "currency": impact,
        }

    def enrich_tweet2(
        self,
        ticker: str,
        company: str,
        dividend_yield: float,
        price: float,
        annual_dividend: float,
        sim_data: Dict[str, Any],
        tax_data: Dict[str, Any],
        selection_reason: str = "",
        investment_reason: str = "",
        sector: str = "",
    ) -> Dict[str, Any]:
        """
        Tweet 2'yi (temettu) geri getiri suresi, kur etkisi, sektor ve risk analiziyle zenginlestirir.
        Aciklamali.
        """
        if not HAS_ADVANCED:
            return {"text": f"TEMETTU: ${ticker} | %{dividend_yield} | ${price}"}

        parts: List[str] = []

        parts.append(f"GUNLUK TEMETTU HISSESI: ${ticker}")
        parts.append("")
        parts.append(f"Sirket: {company}")
        if sector:
            parts.append(f"Sektor: {sector}")
        parts.append(f"Temettu Getirisi: %{dividend_yield}")
        parts.append(f"Guncel Fiyat: ${price:,.2f}")
        parts.append(f"Yillik Temettu: ${annual_dividend:,.2f}/hisse")
        parts.append("")

        # Neden secildi
        if selection_reason:
            parts.append("NEDEN SECILDI:")
            parts.append(f"  {selection_reason}")
            parts.append("")

        # Neden iyi yatirim
        if investment_reason:
            parts.append("NEDEN IYI YATIRIM:")
            parts.append(f"  {investment_reason}")
            parts.append("")

        # Simulasyon
        if sim_data:
            parts.append(f"$1000 YATIRIM ({sim_data.get('years_back', 2)} YIL):")
            parts.append(f"Hisse: {sim_data.get('shares_bought', 0)} adet")
            parts.append(f"Toplam Getiri: ${sim_data.get('total_return_usd', 0):,.2f} "
                         f"(%{sim_data.get('total_return_pct', 0)})")
            parts.append(f"Cekilirse: ${sim_data.get('cash_if_withdrawn_usd', 0):,.2f}")
            parts.append("")

            # GERI GETIRI SURESI HESAPLA
            # NOT: Geri getiri BUGUNKU fiyattan hesaplanir - yeni $1000
            # yatirim yapilsa kac hisse alinir? (tarihsel degil)
            historical_price = sim_data.get("historical_price_usd", price)
            years_back = sim_data.get("years_back", 2)

            # Bugunku fiyatla alinabilecek hisse adedi
            if price > 0:
                shares_for_payback = 1000 / price
            else:
                shares_for_payback = sim_data.get("shares_bought", 0)

            # Net temettu (vergi sonrasi) - tahmin et
            net_div_per_share = annual_dividend * 0.75  # Basit tahmin: %25 vergi

            payback_data = self.payback.calculate(
                investment_usd=1000,
                annual_dividend_per_share=annual_dividend,
                shares_bought=shares_for_payback,
                net_dividend_per_share=net_div_per_share,
                historical_price=historical_price,
                current_price=price,
                years_back=years_back,
            )

            parts.append("GERI GETIRI SURESI ($1000):")
            pb_div = payback_data.get("payback_years_dividend")
            pb_re = payback_data.get("payback_years_reinvested")

            # 1) Sadece temettu ile (temettuler harcanirsa)
            if pb_div is not None:
                if pb_div <= 1:
                    parts.append(f"  Sadece temettu ile: {pb_div * 12:.0f} AYDA amorti olur")
                elif pb_div <= 100:
                    parts.append(f"  Sadece temettu ile: {pb_div:.1f} YILDA amorti olur")
                else:
                    parts.append(f"  Sadece temettu ile: {pb_div:.0f} yil (cok uzun)")
            else:
                parts.append("  Sadece temettu ile: Temettu yok")

            # 2) Temettuler otomatik geri yatirilirsa (bilesik getiri)
            if pb_re is not None:
                if pb_re <= 1:
                    parts.append(f"  Temettu geri yatirilirsa: {pb_re * 12:.0f} AYDA amorti olur")
                elif pb_re <= 100:
                    parts.append(f"  Temettu geri yatirilirsa: {pb_re:.1f} YILDA amorti olur")
                else:
                    parts.append(f"  Temettu geri yatirilirsa: {pb_re:.0f} yil")
            else:
                parts.append("  Temettu geri yatirilirsa: Hesaplanamadi")

            # 3) Yillik gelir + 10 yillik birikim
            annual_income = payback_data.get("annual_dividend_income", 0)
            parts.append(f"  Yillik temettu geliri: ${annual_income:,.2f}")

            v10 = payback_data.get("reinvested_value_10y")
            if v10:
                parts.append(f"  10 yilda birikim: ${v10:,.0f} "
                             f"(geri yatirimla, baslangictan)")
            parts.append("")

        # Stop-loss ve risk/getiri orani
        try:
            from .risk_manager import get_risk_manager
            rm = get_risk_manager()
            target_for_ratio = round(price * 1.02, 2)  # %2 hedef
            risk_data = rm.calculate(
                ticker=ticker,
                entry_price=price,
                target_price=target_for_ratio,
                stock_type="temettu",
            )
            risk_section = rm.format_tweet_section(risk_data)
            if risk_section:
                parts.append(risk_section)
                parts.append("")
        except Exception as exc:  # noqa: BLE001
            logger.debug("Risk yonetimi eklenemedi: %s", exc)

        # Vergi
        if tax_data:
            parts.append("VERGI (Turkiye):")
            parts.append(f"  Brut: ${tax_data.get('gross_usd', tax_data.get('brut_usd', 0)):,.2f}")
            parts.append(f"  Net: ${tax_data.get('net_usd', 0):,.2f}")
            parts.append("")

        # Kur etkisi
        impact = self.currency.analyze_impact(
            usd_return=sim_data.get("total_return_usd", 0) if sim_data else 0,
            investment_usd=1000,
            holding_days=sim_data.get("years_back", 2) * 365 if sim_data else 730,
        )
        parts.append("KUR ETKISI:")
        parts.append(f"  USD/TRY: {impact.get('current_rate', 0):.4f}")
        parts.append(f"  TL Getirisi: {impact.get('try_return', 0):,.2f} TL")
        parts.append("")

        # Yasal
        parts.append("Vergi sonrasi net gelir de hesaplandi.")
        parts.append("Yatirim tavsiyesi degildir.")
        parts.append("")
        parts.append("#Temettu #AmerikanHisse #DolarGetirisi #Yatirim #Borsa")

        text = "\n".join(parts)

        return {
            "text": text,
            "sector": sector,
            "currency": impact,
            "payback": payback_data if sim_data else {},
        }

    def generate_full_report(self) -> str:
        """
        Tum ileri seviye analizleri calistirir, rapor uretir ve dashboard olusturur.
        Donus: rapor dosya yolu
        """
        if not HAS_ADVANCED:
            logger.warning("Ileri seviye ozellikler kullanilamiyor.")
            return ""

        # Tum analizleri topla
        win_stats = self.win_tracker.get_stats()
        portfolio = self.portfolio.get_portfolio_value()
        sectors = self.sector.analyze("1mo")
        currency = self.currency.analyze_impact(
            usd_return=portfolio.get("total_pnl", 0),
            investment_usd=portfolio.get("initial_capital", 10000),
        )

        # Aylik rapor uret
        report_path = self.monthly.generate(
            win_rate_stats=win_stats,
            portfolio_value=portfolio,
            sectors=sectors,
            currency_impact=currency,
        )

        # Dashboard guncelle
        try:
            dashboard_path = generate_dashboard_html()
            logger.info("Dashboard guncellendi: %s", dashboard_path)
        except Exception as exc:  # noqa: BLE001
            logger.error("Dashboard olusturulamadi: %s", exc)

        # Gerceklestirme kontrolu
        try:
            realized = self.win_tracker.check_realizations()
            if realized:
                logger.info("%d tahmin gerceklesme kontrolunden gecti.", len(realized))
        except Exception as exc:  # noqa: BLE001
            logger.error("Gerceklestirme kontrolu yapilamadi: %s", exc)

        return report_path

    def get_dashboard_url(self) -> str:
        """Dashboard URL'sini olusturur ve dondurur."""
        if not HAS_ADVANCED:
            return ""
        try:
            from .web_dashboard import generate_dashboard_html

            html_path = generate_dashboard_html()
            return html_path
        except Exception as exc:  # noqa: BLE001
            logger.error("Dashboard olusturulamadi: %s", exc)
            return ""

    def _basic_tweet1(
        self, ticker: str, entry_price: float, target_price: float,
        entry_date: str, exit_date: str, reason: str,
    ) -> str:
        """Ileri seviye ozellikler yoksa basit tweet."""
        profit_pct = 0.0
        if entry_price > 0:
            profit_pct = (target_price / entry_price - 1) * 100
        return (
            f"2 HAFTADA %{profit_pct:.1f} GETIRI HEDEFI\n\n"
            f"Hisse: ${ticker}\n"
            f"Giris: {entry_date} @ ${entry_price:,.2f}\n"
            f"Hedef: ${target_price:,.2f} (%{profit_pct:.1f})\n"
            f"Cikis: {exit_date}\n\n"
            f"Gerekce: {reason}\n\n"
            f"Yatirim tavsiyesi degildir.\n"
            f"#NASDAQ #Borsa #{ticker}"
        )

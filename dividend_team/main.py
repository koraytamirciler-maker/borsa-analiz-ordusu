"""
Temettu Getirisi Ajan Takimi - Ana Giris Noktasi

Kullanim:
    python main.py --baslat        # Tam akisi baslatir (onay, grafik, tablo, X sablonlari, rapor)
    python main.py --rapor         # Sadece gunluk text raporu uretir
"""

from __future__ import annotations

import argparse
import logging
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent  # borsa_analiz_ordusu
sys.path.insert(0, str(ROOT))

from dividend_team.config import USE_MOCK_DATA
from dividend_team.agents.leader_agent import DividendTeamLeader
from dividend_team.charts import DividendChartGenerator
from dividend_team.reports import DividendDailyReport

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger("temettu_takimi")


def run_baslat() -> None:
    """
    'Baslat' dediginde calisan tam akis:
    1. Dogrulama
    2. Scout (Midas)
    3. Gecmis getiri
    4. Vergi (Turkiye)
    5. Simulasyon
    6. Gerceklesme (bu tarihte bu gerçekleşti)
    7. Haftalik getiri (1 hafta once alsaydik ne olurdu)
    8. Baskani onayi
    9. Grafikler ve tablolar
    10. X platformu sablonlari
    11. Gunluk text raporu
    """
    print("\n" + "=" * 60)
    print("TEMETTU GETIRISI AJAN TAKIMI - BASLATILIYOR")
    print("=" * 60 + "\n")

    leader = DividendTeamLeader(use_mock_data=USE_MOCK_DATA)

    # Baslangic baglami ($1000 bazli)
    context = {
        "shares": 100,
        "investment_usd": 1000,
        "usd_try_rate": 34.0,
    }

    # Tum ekip calisir (lider icinde)
    result = leader.run(context)

    print("\n" + "=" * 60)
    print("SONUC")
    print("=" * 60 + "\n")

    data = result.data
    print("Baskani Onay: ", "EVET (ONAYLANDI)" if data.get("approved") else "HAYIR")
    print("Secilen Hisse: ", data.get("top_pick", {}).get("ticker", "-"))
    print("Tahmin Basarisi: %{:.1f}".format(data.get("hit_rate_percent", 0)))
    print("X Sablon Sayisi: ", len(data.get("x_templates", [])))
    print()

    # Simulasyon yazdir
    sim_res = leader.team[4].last_result
    if sim_res:
        sdata = sim_res.data
        print("YATIRIM SIMULASYONLARI ($1000 Bazli):")
        for s in sdata.get("scenarios", []):
            print(
                f"  {s.get('years_back', 0)}Y once | {s.get('start_date')} -> {s.get('end_date')} | "
                f"${s.get('investment_usd', 0):,.0f} | {s.get('shares_bought', 0)} hisse | "
                f"Getiri: ${s.get('total_return_usd', 0):,.2f} (%{s.get('total_return_pct', 0)}) | "
                f"Cekilirse: ${s.get('cash_if_withdrawn_usd', 0):,.2f}"
            )
        print()

    # Vergi yazdir
    tax_res = leader.team[3].last_result
    if tax_res:
        tdata = tax_res.data
        print("VERGI HESABI (Turkiye):")
        print(f"  Brut: ${tdata.get('gross_usd', 0):,.2f}")
        print(f"  ABD Reteni: ${tdata.get('us_withholding_usd', 0):,.2f}")
        print(f"  Turkiye Vergi: ${tdata.get('turkish_tax_usd', 0):,.2f}")
        print(f"  Net: ${tdata.get('net_usd', 0):,.2f}")
        print()

    # Gerceklesme bildirimi
    real_res = leader.team[5].last_result
    if real_res:
        rdata = real_res.data
        print("GERCEKLESTIRME BILDIRIMI (Bu tarihte bu gerceklesti):")
        for r in rdata.get("realizations", []):
            durum = "✅ GERCEKLESTI" if r.get("realized") else "❌ GERCEKLESEMEDI"
            print(
                f"  ${r.get('ticker', '-')} | {r.get('target_date', '-')} | "
                f"Tahmin: ${r.get('predicted_price', 0):,.2f} | Gercek: ${r.get('actual_price', 0):,.2f} | {durum}"
            )
        print()

    # Haftalik getiri
    weekly_res = leader.team[6].last_result
    if weekly_res:
        wdata = weekly_res.data
        print("HAFTALIK GETIRI ANALIZI ($1000 Bazli):")
        for w in wdata.get("weekly_analysis", []):
            print(
                f"  ${w.get('ticker', '-')} | {w.get('one_week_ago_date', '-')} -> {w.get('current_date', '-')} | "
                f"${w.get('price_one_week_ago', 0):,.2f} -> ${w.get('current_price', 0):,.2f} | "
                f"Getiri: ${w.get('weekly_return_usd', 0):,.2f} (%{w.get('weekly_return_pct', 0)})"
            )
        print()

    # X Sablonlari
    x_templates = data.get("x_templates", [])
    print("X PLATFORMU HAZIR SABLONLARI:")
    for i, tpl in enumerate(x_templates, 1):
        print(f"\n--- SABLON {i} ---\n{tpl}\n")

    # Grafikler
    chart_gen = DividendChartGenerator()
    ticker = data.get("top_pick", {}).get("ticker", "JNJ")

    # Profesyonel 3 yillik trend grafigi (borsa ekibiyle ayni stil)
    top_pick_data = data.get("top_pick", {})
    div_yield = top_pick_data.get("dividend_yield", 0)
    annual_div = top_pick_data.get("annual_dividend", 0)
    try:
        chart_3y = chart_gen.generate_3year_chart(
            ticker=ticker,
            dividend_yield=div_yield,
            annual_dividend=annual_div,
            investment_usd=context["investment_usd"],
        )
        print("3Y Profesyonel Grafik: " + chart_3y)
    except Exception as exc:  # noqa: BLE001
        print(f"3Y grafik uretilemedi: {exc}")

    if sim_res:
        chart_path = chart_gen.generate_calendar_column_chart(
            ticker=ticker,
            scenarios=sdata.get("scenarios", []),
            investment_usd=context["investment_usd"],
        )
        print("Takvim Grafik: " + chart_path)

        table_md = chart_gen.generate_dividend_table_md(
            ticker=ticker,
            scenarios=sdata.get("scenarios", []),
            tax_data=tdata if tax_res else {},
            investment_usd=context["investment_usd"],
        )
        table_path = chart_gen.save_table_to_file(
            ticker=ticker,
            markdown=table_md,
        )
        print("Tablo: " + table_path)

    # Gunluk text raporu (tum veriler dahil)
    daily_report = DividendDailyReport(leader.team[0], leader)
    # X template ajani referansini ekle
    x_tpl_agent = leader.team[7]
    daily_report._x_template_agent = x_tpl_agent
    daily_report._realization_agent = leader.team[5]
    daily_report._weekly_agent = leader.team[6]

    full_text = daily_report.generate_full_daily_text()
    report_path = daily_report.save_daily_text(full_text)
    print("\nGunluk Text Raporu: " + report_path)

    print("\n" + "=" * 60)
    print("ISLEM TAMAMLANDI - Temettu Takimi Basarili")
    print("=" * 60 + "\n")


def run_rapor_sadece() -> None:
    """Sadece gunluk text raporu uretir."""
    from dividend_team.agents.verification_agent import VerificationAgent
    from dividend_team.agents.leader_agent import DividendTeamLeader

    leader = DividendTeamLeader(use_mock_data=USE_MOCK_DATA)
    context = {"shares": 100, "investment_usd": 1000, "usd_try_rate": 34.0}
    leader.run(context)

    x_tpl_agent = leader.team[7]
    daily = DividendDailyReport(leader.team[0], leader)
    daily._x_template_agent = x_tpl_agent
    daily._realization_agent = leader.team[5]
    daily._weekly_agent = leader.team[6]
    text = daily.generate_full_daily_text()
    path = daily.save_daily_text(text)
    print("Gunluk rapor kaydedildi: " + path)
    print(text)


def main() -> None:
    parser = argparse.ArgumentParser(description="Temettu Getirisi Ajan Takimi")
    parser.add_argument(
        "--baslat",
        action="store_true",
        help="Tam akisi baslatir (onay, grafik, tablo, X sablonlari, rapor)",
    )
    parser.add_argument(
        "--rapor",
        action="store_true",
        help="Sadece gunluk text raporu uretir",
    )
    args = parser.parse_args()

    if args.baslat:
        run_baslat()
    elif args.rapor:
        run_rapor_sadece()
    else:
        print("Kullanim: python main.py --baslat  veya  python main.py --rapor")


if __name__ == "__main__":
    main()

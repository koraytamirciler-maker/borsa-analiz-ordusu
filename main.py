"""
Borsa Analizci Ajan Ordusu - Ana Giris Noktasi

Kullanim:
    python main.py                 # Borsa ordusu (NASDAQ tek hisse)
    python main.py --schedule      # Borsa ordusu gunluk zamanli
    python main.py --temettu       # Temettu getirisi ajan takimi --baslat
    python main.py --temettu-rapor # Sadece temettu gunluk raporu
"""

from __future__ import annotations

import argparse
import logging
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from agents.chief_agent import ChiefAgent
import config as cfg

logging.basicConfig(
    level=getattr(logging, cfg.LOG_LEVEL, logging.INFO),
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger("borsa_ordusu")


def run_once() -> None:
    """Tek seferlik tum orduyu calistirir ve raporu yazar."""
    print("\n" + "=" * 60)
    print("BORSA ANALIZCI AJAN ORDUSU BASLATILIYOR")
    print("=" * 60 + "\n")

    chief = ChiefAgent(use_mock_data=cfg.USE_MOCK_DATA)
    result = chief.run()

    print("\n" + "=" * 60)
    print("NIHAI RAPOR")
    print("=" * 60 + "\n")
    print(result.data.get("report", "Rapor uretilemedi."))

    report_path = ROOT / "data" / ("rapor_" + datetime.now().strftime("%Y%m%d_%H%M%S") + ".txt")
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(result.data.get("report", ""), encoding="utf-8")
    print("\n[Kaydedildi] " + str(report_path))

    print("\nAjan Durumlari:")
    for name, status in chief.get_agent_statuses().items():
        print("  - " + name + ": " + status)


def run_scheduled() -> None:
    """Gunluk belirli saatte calistirir."""
    import schedule
    import time

    print("Zamanlanis modu aktif. Her gun 09:30'da calacak...")

    def job():
        run_once()

    schedule.every().day.at("09:30").do(job)

    while True:
        schedule.run_pending()
        time.sleep(60)


def run_dividend_baslat() -> None:
    """Temettu getirisi ajan takimini baslatir."""
    from dividend_team.main import run_baslat

    run_baslat()


def run_dividend_rapor() -> None:
    """Sadece temettu gunluk raporu uretir."""
    from dividend_team.main import run_rapor_sadece

    run_rapor_sadece()


def main() -> None:
    parser = argparse.ArgumentParser(description="Borsa Analizci Ajan Ordusu")
    parser.add_argument(
        "--schedule",
        action="store_true",
        help="Gunluk zamanlanmis calistirma modu (borsa ordusu)",
    )
    parser.add_argument(
        "--temettu",
        action="store_true",
        help="Temettu getirisi ajan takimini baslatir",
    )
    parser.add_argument(
        "--temettu-rapor",
        action="store_true",
        help="Sadece temettu gunluk text raporu uretir",
    )
    parser.add_argument(
        "--x-paylasim",
        action="store_true",
        help="Gunluk 2 tweet (borsa + temettu) hazirlar, x_paylasim/ klasorune yazar",
    )
    args = parser.parse_args()

    if args.schedule:
        run_scheduled()
    elif args.temettu:
        run_dividend_baslat()
    elif args.temettu_rapor:
        run_dividend_rapor()
    elif args.x_paylasim:
        from x_paylasim_generator import run as run_x_paylasim

        run_x_paylasim()
    else:
        run_once()


if __name__ == "__main__":
    main()

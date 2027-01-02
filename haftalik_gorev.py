"""
Haftalik Gorev (Weekly Job)

Her hafta calisir ve SU ISLERI yapar:
  1. Backtest Ajani  -> stratejinin son 1 yillik gercek basarisi
  2. Haftalik Rapor  -> gerceklesen tahminler + kanitli tweet metni
  3. Bildirim        -> PC + telefon

Uretimler: x_paylasim/haftalik/ klasorune yazilir.

CALISTIRMA:
    python haftalik_gorev.py
"""

from __future__ import annotations

import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import logging

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger(__name__)


def _bildir(baslik: str, metin: str, tags: str = "bar_chart",
            oncelik: int = 3) -> None:
    try:
        from advanced.telefon_bildirim import send_push

        ok = send_push(baslik, metin, tags=tags, priority=oncelik)
        logger.info("Telefon: %s", "gönderildi" if ok else "gönderilemedi")
    except Exception as exc:  # noqa: BLE001
        logger.debug("Telefon bildirimi yok: %s", exc)

    try:
        import subprocess

        ps1 = Path(__file__).resolve().parent / "x_bildirim.ps1"
        if not ps1.exists():
            ps1 = Path(__file__).resolve().parent / "bildirim_goster.ps1"
        if ps1.exists():
            subprocess.Popen(
                [
                    "powershell", "-ExecutionPolicy", "Bypass",
                    "-File", str(ps1),
                    "-Baslik", baslik,
                    "-Metin", metin,
                ],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
    except Exception as exc:  # noqa: BLE001
        logger.debug("PC bildirimi yok: %s", exc)


def main() -> int:
    print("=" * 60)
    print("HAFTALIK GOREV")
    print(f"Tarih: {datetime.now().strftime('%d.%m.%Y %H:%M')}")
    print("=" * 60)

    # 1) BACKTEST
    print("\n[1/3] Backtest Ajani (son 1 yıl, gerçek veri)...")
    backtest_claim = ""
    try:
        from advanced.backtest_agent import get_backtest_agent, BacktestAgent

        bt = get_backtest_agent().run()
        print(BacktestAgent.format_report(bt))
        backtest_claim = BacktestAgent.format_claim(bt)
        if backtest_claim:
            print(f"\nKanıt cümlesi: {backtest_claim}")
    except Exception as exc:  # noqa: BLE001
        logger.warning("Backtest hatasi: %s", exc)

    # 2) HAFTALIK PERFORMANS RAPORU
    print("\n[2/3] Haftalık Performans Raporu...")
    weekly = {}
    try:
        from agents.haftalik_rapor_agent import get_weekly_agent

        weekly = get_weekly_agent().run()
    except Exception as exc:  # noqa: BLE001
        logger.warning("Haftalık rapor hatasi: %s", exc)

    # 2b) KANCA EGITIMI (farklilastirma - trend acilislarinin dengesi)
    kanca_rapor = ""
    print("\n[2b] Kanca eğitimi (stil dengesi)...")
    try:
        from trend_yazi_ajan import kanca_egit

        kanca_rapor = kanca_egit()
        print(f"  {kanca_rapor}")
    except Exception as exc:  # noqa: BLE001
        logger.warning("Kanca egitimi hatasi: %s", exc)

    # 3) BILDIRIM
    print("\n[3/3] Bildirim...")
    parts = []
    if kanca_rapor:
        parts.append(f"🧬 {kanca_rapor}")
    if weekly.get("total"):
        parts.append(
            f"📊 Haftalık: {weekly['total']} tahmin | "
            f"kapanan {weekly['resolved']} "
            f"(hedef tuttu {weekly['wins']}) | "
            f"1000 $ → {weekly['total_pnl_1000']:+.2f} $"
        )
        parts.append(
            f"Su an karli: {weekly['profitable']} "
            f"(%{weekly['profitable_rate']}) | "
            f"acikta: {weekly['open']}"
        )
    if backtest_claim:
        parts.append(backtest_claim)
    if parts:
        _bildir(
            "Haftalık Performans Raporu",
            "\n".join(parts),
            tags="bar_chart",
            oncelik=4 if weekly.get("wins") else 3,
        )
    else:
        print("  Bildirilecek veri yok.")

    print("\nHaftalık görev tamamlandı.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

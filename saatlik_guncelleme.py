"""
Saatlik Guncelleme (Hourly Refresh)

NEDEN OLUSTURULDU?
---------------------------------
Sistem sadece PC acilisinda calisiyordu. Bilgisayar gun boyu acik
kalinca fiyatlar, hedefler ve X kontrolleri eskiyordu.

Bu betik SAATLIK calisir ve SU ISLERI yapar:
  1. Aktif hedeflerin fiyatlari tazelenir (gercek kaynaklar)
  2. Hedef / %1 kar kontrolu  -> PC + TELEFON bildirimi
  3. @koraygetiri paylasim kontrolu -> PC + TELEFON bildirimi
  4. X trend verisi tazelenir (gunun basligi guncel kalsin)

YAPMAZ (gunluk isler BASLANGIC_CALISTIR.bat'de):
  - Yeni tweet uretmez
  - Yeni hisse secmez (30 gun tekrar kurali bozulmaz)

CALISTIRMA:
    python saatlik_guncelleme.py
"""

from __future__ import annotations

import sys
from datetime import datetime
from pathlib import Path

# Kok dizini yola ekle
sys.path.insert(0, str(Path(__file__).resolve().parent))

import logging

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger(__name__)


def _bildir(baslik: str, metin: str, tags: str = "bell",
            oncelik: int = 3) -> None:
    """PC toast + telefon bildirimi birlikte gonderir."""
    # Telefon (bulut)
    try:
        from advanced.telefon_bildirim import send_push

        ok = send_push(baslik, metin, tags=tags, priority=oncelik)
        logger.info("Telefon: %s", "gönderildi" if ok else "gönderilemedi")
    except Exception as exc:  # noqa: BLE001
        logger.debug("Telefon bildirimi yok: %s", exc)

    # PC toast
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


def _fiyat_tazele() -> int:
    """Aktif hedeflerin fiyatlarini gercek kaynaklardan tazeler."""
    try:
        from advanced.target_checker import TargetChecker

        checker = TargetChecker()
        targets = checker.get_active_targets()
        if not targets:
            logger.info("Aktif hedef yok, fiyat tazeleme atlandi.")
            return 0

        from advanced.price_engine import get_price_engine

        engine = get_price_engine()
        tickers = sorted({t.get("ticker", "") for t in targets if t.get("ticker")})
        n = 0
        for tk in tickers:
            try:
                # Onbellek 5 dk - saatlik calistirda zaten tazedir
                engine.get_verified_price(tk)
                n += 1
            except Exception as exc:  # noqa: BLE001
                logger.debug("%s tazelenemedi: %s", tk, exc)

        logger.info("Fiyat tazelendi: %d/%d hisse", n, len(tickers))
        return n
    except Exception as exc:  # noqa: BLE001
        logger.warning("Fiyat tazeleme hatasi: %s", exc)
        return 0


def _hedef_kontrolu() -> dict:
    """Hedef / %1 kar bildirimlerini olusturur."""
    try:
        from advanced.target_checker import TargetChecker

        checker = TargetChecker()
        results = checker.check_all_targets()
        hit = (results.get("hit_1pct") or []) + (results.get("hit_target") or [])

        logger.info(
            "Hedef kontrolü: %d kontrol edildi, %d bildirim",
            results.get("checked", 0), len(hit),
        )

        if hit:
            parts = [f"• {a.get('message', '')}" for a in hit[:4]]
            _bildir(
                "🎯 Hedef Bildirimi",
                "\n".join(parts),
                tags="dart",
                oncelik=5,
            )
        return results
    except Exception as exc:  # noqa: BLE001
        logger.warning("Hedef kontrolü hatasi: %s", exc)
        return {"checked": 0, "hit_1pct": [], "hit_target": []}


def _x_kontrolu() -> dict:
    """@koraygetiri paylasimlarini kontrol eder (inceleme botu)."""
    try:
        from agents.x_post_reviewer import XPostReviewer

        reviewer = XPostReviewer()
        result = reviewer.check()
        logger.info(
            "X kontrolü: yeni=%s, hata=%d",
            result.get("new_post", False),
            len(result.get("errors", [])),
        )
        return result
    except Exception as exc:  # noqa: BLE001
        logger.warning("X kontrolü hatasi: %s", exc)
        return {}


def _trend_tazele() -> None:
    """Gunun trend basligini gunceller (seciciler taze veri gorur)."""
    try:
        from agents.trend_agent import get_trend_agent

        agent = get_trend_agent()
        info = agent.analyze()
        top = info.get("top_trend", {}) if isinstance(info, dict) else {}
        if top:
            logger.info(
                "Trend güncellendi: %s (%s, %s haber)",
                top.get("topic", "?"), top.get("kind", "?"),
                top.get("mentions", 0),
            )
    except Exception as exc:  # noqa: BLE001
        logger.debug("Trend tazeleme atlandi: %s", exc)


def _fiyat_alarmi() -> dict:
    """Izlenen hisselerde ani hareketleri kontrol eder + bildirir."""
    try:
        from advanced.fiyat_alarm import get_price_alert_agent

        agent = get_price_alert_agent()
        result = agent.check()
        n = agent.notify(result)
        logger.info(
            "Fiyat alarmı: %d hisse, %d alarm, %d bildirim",
            result.get("checked", 0), len(result.get("alerts", [])), n,
        )
        return result
    except Exception as exc:  # noqa: BLE001
        logger.warning("Fiyat alarmı hatasi: %s", exc)
        return {"checked": 0, "alerts": []}


def main() -> int:
    now = datetime.now()
    print("=" * 60)
    print("SAATLIK GUNCELLEME")
    print(f"Tarih: {now.strftime('%d.%m.%Y %H:%M')}")
    print("=" * 60)

    # 1. Fiyatlar taze
    print("\n[1/5] Fiyatlar tazeleniyor...")
    _fiyat_tazele()

    # 2. Hedef kontrolu (varsa bildirim)
    print("[2/5] Hedef kontrolü...")
    _hedef_kontrolu()

    # 3. Fiyat alarmi (ani hareketler)
    print("[3/5] Fiyat alarmı...")
    _fiyat_alarmi()

    # 4. X paylasim kontrolu (varsa bildirim)
    print("[4/5] X paylasim kontrolü (@koraygetiri)...")
    _x_kontrolu()

    # 5. Trend tazele
    print("[5/5] Trend basligi tazeleniyor...")
    _trend_tazele()

    print("\nSaatlik guncelleme tamamlandi.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

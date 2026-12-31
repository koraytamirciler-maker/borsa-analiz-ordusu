"""
BUNU PAYLAŞ Bildirimi (Hazır Gönderi - Kopyala-Yapıştır)

KULLANICI ISTERI: "Bana gelen bildirimler direkt her şey hazır olacak
şekilde belirli saat dilimleri arasında gelmeli... sadece ben ekstra
okuyup düzenleme yapmak istemiyorum, direkt olarak kullanıcıya
ulaştırmak istiyorum."

NE YAPAR?
---------------------------------
Belirli saat pencerelerinde, SADECE paylasilacak metni iceren,
grafikli bir bildirim gonderir. Metin SON haliDIR - duzenleme gerekmez.

ZAMANLAR (Europe/Istanbul):
  09:00 -> BUNU PAYLAS: haftalik gunun KENDI metni (takvim/karne/
           portfoy/temettu egitimi) - analiz gununde gonderim yok
  16:30 -> BUNU PAYLAS: temettu tweet'i (dun aksami uretilen)
  21:00 -> Gun Ozeti (bulut_ozet.py - RAPOR, metin icermez)
  21:30 -> BUNU PAYLAS: gunun taze borsa analizi (grafikle)

KULLANIM (workflow paylas.yml cagirir):
    python paylas_bildirimi.py 09
    python paylas_bildirimi.py 16
    python paylas_bildirimi.py 21
"""

from __future__ import annotations

import sys
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional, Tuple

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent))

ROOT = Path(__file__).resolve().parent
X_PAYLASIM = ROOT / "x_paylasim"


def _okuma(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except Exception:  # noqa: BLE001
        return ""


def _temiz_metin(text: str) -> str:
    """Paylasilabilir metni ayiklar (artik bloglar elenir)."""
    try:
        from bulut_ozet import _temiz_tweet

        return _temiz_tweet(text)
    except Exception:  # noqa: BLE001
        return text.strip()


def _gun_dosyasi(klasor: str, desen: str, geriye_gun: int = 0) -> Optional[Path]:
    """Bugunun, yoksa dunku dosyasini bulur (geriye_gun=1 → dün)."""
    for g in range(geriye_gun + 1):
        tarih = (datetime.now() - timedelta(days=g)).strftime("%Y-%m-%d")
        aday = X_PAYLASIM / klasor / desen.format(tarih)
        if aday.exists():
            return aday
    return None


# ------------------------------------------------------------------
# ICERIK SECIMI
# ------------------------------------------------------------------
def _plan_metni() -> str:
    """Bugunun haftalik plan metnini CANLI uretir (gun dogru olmali)."""
    from icerik_plani import plan_for, takvim_tweet, karne_tweet, \
        portfoy_tweet, dividend_research_tweet

    plan = plan_for()
    tur = plan.get("type", "hisse_analizi")
    if tur == "takvim":
        return takvim_tweet()
    if tur == "karne":
        return karne_tweet()
    if tur == "portfoy":
        return portfoy_tweet()
    if tur == "temettu_egitim":
        return dividend_research_tweet()
    return ""  # analiz gunu: plan metni yok


def icerik_sec(slot: str) -> Tuple[str, str, Optional[Path]]:
    """(baslik_etiketi, metin, grafik) dondurur. Metin yoksa bos string."""
    from icerik_plani import plan_for

    plan_gunu = plan_for().get("type", "hisse_analizi") != "hisse_analizi"

    if slot == "09":
        # Sadece plan gunleri: haftalik duzenin KENDI metni (canli, dogru gun)
        if not plan_gunu:
            return "", "", None
        metin = _plan_metni()
        if metin:
            grafik = _gun_dosyasi("tweet_1_borsa", "grafik_1_{}.png", 1)
            return "haftalık plan içeriği", metin, grafik
        return "", "", None

    if slot == "16":
        # Temettu tweet'i: dun aksami uretilen (bugunku 21:00'de gelir)
        dosya = _gun_dosyasi("tweet_2_temettu", "tweet_2_{}.txt", 1)
        if dosya:
            return ("temettü tweet'i",
                    _temiz_metin(_okuma(dosya)),
                    _gun_dosyasi("tweet_2_temettu", "grafik_2_{}.png", 1))
        return "", "", None

    if slot == "21":
        # Gunun TAZE borsa analizi (21:00 pipeline'i az once uretti)
        dosya = _gun_dosyasi("tweet_1_borsa", "tweet_1_{}.txt", 0)
        if dosya:
            return ("borsa analizi",
                    _temiz_metin(_okuma(dosya)),
                    _gun_dosyasi("tweet_1_borsa", "grafik_1_{}.png", 0))
        return "", "", None

    return "", "", None


# ------------------------------------------------------------------
# BILDIRIM
# ------------------------------------------------------------------
def gonder(slot: str) -> bool:
    etiket, metin, grafik = icerik_sec(slot)
    if not metin.strip():
        print(f"[{slot}] Gonderilecek icerik yok - atlandi.")
        return False

    # Metin SADECE paylasilacak hali olmali: baslik/etiket harici bos satir yok
    govde = metin.strip()

    # ntfy ~4KB limiti
    if len(govde.encode("utf-8")) > 3800:
        govde = govde[:3800]

    from advanced.telefon_bildirim import send_push

    baslik = f"✅ BUNU PAYLAŞ · {etiket}"
    ok = send_push(
        baslik,
        govde,
        tags="white_check_mark",
        priority=5,          # en yuksek oncelik - hemen gorulsun
        image=str(grafik) if grafik and grafik.exists() else None,
    )
    print(f"[{slot}] Bildirim: {'gönderildi ✓' if ok else 'BAŞARISIZ'}")
    if grafik and grafik.exists():
        print(f"  Grafik: {grafik.name}")
    return ok


if __name__ == "__main__":
    slot = sys.argv[1] if len(sys.argv) > 1 else \
        ("09" if datetime.now().hour == 9 else "16")
    if slot not in ("09", "16", "21"):
        print("Kullanım: python paylas_bildirimi.py [09|16|21]")
        raise SystemExit(2)
    basarili = gonder(slot)
    raise SystemExit(0 if basarili else 1)

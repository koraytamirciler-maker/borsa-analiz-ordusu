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
# Paylasim saatleri (Europe/Istanbul) - basliga yazilir, kullanici
# hangi saatte paylasacagini bildirimde gorur
PAYLASIM_SAATLERI = {"09": "09:00", "16": "16:30", "21": "21:30"}


def gonder(slot: str) -> bool:
    from advanced.telefon_bildirim import send_push

    saat = PAYLASIM_SAATLERI.get(slot, "")

    # --- X KEŞİF KURALI: günlük 2 paylaşım limiti ---
    try:
        import x_kesif_kurallari as kesif
    except Exception:  # noqa: BLE001
        kesif = None

    karar = {"karar": "GONDER", "gerekce": ""}
    if kesif is not None:
        karar = kesif.paylasim_karari(slot)
        if karar["karar"] == "ATLA":
            ok_atla = send_push(
                f"⛔ GÜNLÜK PAYLAŞIM LİMİTİ · {saat}",
                karar["gerekce"],
                tags="no_entry",
                priority=4,
            )
            print(f"[{slot}] Limit nedeniyle ATLANDI: {ok_atla}")
            if not ok_atla:
                # Uyarı gidemedi -> fail-open: içerik yine de gitsin
                print(f"[{slot}] Uyarı push'u başarısız - içerik gönderiliyor.")
            else:
                return True

    etiket, metin, grafik = icerik_sec(slot)
    if not metin.strip():
        print(f"[{slot}] Gonderilecek icerik yok - atlandi.")
        return False

    # Metin SADECE paylasilacak hali olmali: baslik/etiket harici bos satir yok
    govde = metin.strip()

    # X keşif kuralı: en fazla 2 etiket (fazlası spam sayılıyor)
    if kesif is not None:
        govde = kesif.etiket_kisitle(govde)

    # ntfy ~4KB limiti
    if len(govde.encode("utf-8")) > 3800:
        govde = govde[:3800]
    var_gorsel = bool(grafik and grafik.exists())

    # --- 1) METIN BILDIRIMI (gorselsiz) ---
    # iPhone'da gorselli bildirimde metin gorunmuyor; metin her zaman
    # ayri ve gorselsiz gonderilir ki okunabilsin/kopyalansin.
    baslik = f"✅ BUNU PAYLAŞ · {saat} · {etiket}"
    ok_metin = send_push(
        baslik,
        govde,
        tags="white_check_mark",
        priority=5,          # en yuksek oncelik - hemen gorulsun
    )
    print(f"[{slot}] Metin bildirimi: {'gönderildi ✓' if ok_metin else 'BAŞARISIZ'}")
    print(f"  Başlık: {baslik}")

    # Sayacı güncelle (X keşif kuralı: günlük 2 paylaşım limiti)
    if ok_metin and kesif is not None:
        kesif.paylasim_kaydet(slot)

    # 3. paylaşım uyarısı (araştırma verisi yetersizken deney sürer)
    if ok_metin and karar.get("karar") == "GONDER_UYARILI":
        send_push(
            "⚠️ GÜNLÜK PAYLAŞIM LİMİTİ aşıldı",
            karar.get("gerekce", "")
            + "\nAraştırma verisi yetersiz olduğu için içerik gönderildi; "
            "veri yeterli olunca bu slot otomatik ayıklanacak.",
            tags="warning",
            priority=4,
        )

    # --- 2) GRAFIK BILDIRIMI (ayni anda, icerigi paylasim saatiyle) ---
    ok_grafik = True
    if var_gorsel:
        grafik_govde = (
            f"📊 Paylaşım saati: {saat} (İstanbul)\n"
            f"Grafik: {grafik.name}\n"
            f"Tweet metni: yukarıdaki \"{etiket}\" bildiriminde (kopyala-yapıştır)."
        )
        ok_grafik = send_push(
            f"📊 Grafik · {saat} paylaşımı",
            grafik_govde,
            tags="chart_with_upwards_trend",
            priority=5,
            image=str(grafik),
        )
        print(f"[{slot}] Grafik bildirimi: {'gönderildi ✓' if ok_grafik else 'BAŞARISIZ'}")
        print(f"  Grafik: {grafik.name}")

    return ok_metin and ok_grafik


if __name__ == "__main__":
    slot = sys.argv[1] if len(sys.argv) > 1 else \
        ("09" if datetime.now().hour == 9 else "16")
    if slot not in ("09", "16", "21"):
        print("Kullanım: python paylas_bildirimi.py [09|16|21]")
        raise SystemExit(2)
    etiket, metin, _ = icerik_sec(slot)
    if not metin.strip():
        # Icerik yok NORMAL durumdur (tatil / analiz gunu) - hata sayilmaz
        print(f"[{slot}] Gonderilecek icerik yok - atlandi (normal).")
        raise SystemExit(0)
    basarili = gonder(slot)
    raise SystemExit(0 if basarili else 1)

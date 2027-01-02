"""
X Keşif Kuralları — Merkezi Kural Modülü (X Discovery Rules)

KAYNAK: X'in @koraygetiri hesabına verdiği "Neden Keşfedilmiyorsun?"
tavsiyeleri (2027-01). TÜM BOTLAR bu dosyayı tek kaynak olarak okur.

KURALLAR:
  1. GÜNÜNLÜK LİMİT: Günde en fazla 2 kaliteli paylaşım.
     (5-6 paylaşım → algoritma aynı hesaptan art arda paylaşımı cezalandırır)
  2. SORU + KENDİ ANALİZİ: Her paylaşımda soru olsun; sadece haber/quote
     yetmez, kendi fikri/analizi eklenecek.
  3. ETİKET: En fazla 2 hashtag (#Borsa gibi arama için faydalı,
     fazlası spam sayılır).
  4. "TAKİP EDİN" RİCASI YOK (X'in "Yapma" listesi).
  5. NİŞ ODAK: vergi, temettü, ABD hisse analizi — her konuya atlama
     (savaş + borsa + vergi + AI karışımı keşfedilmeyi zorlaştırır).
  6. İLK 30 DAKİKA: Paylaşımdan sonra ilk 30 dk içinde gelen
     yanıtlara cevap ver (erken etkileşim = keşif sinyali).
  7. GÖRSELLİ + KISA ANALİZ tercih edilir (vergi dilimi paylaşımı gibi).

KULLANAN BOTLAR:
  - paylas_bildirimi.py        -> günlük limit (2) + etiket kırpma
  - agents/x_post_reviewer.py  -> metin incelemesine keşif kontrolleri
  - agents/x_growth_agent.py   -> büyüme ipuçları (yazma ajanı eğitimi)
  - x_zaman_plani.py           -> plan notları + 30 dakika kuralı

DURUM DOSYALARI (data/):
  - paylasim_sayaci.json   -> bugünün gönderilen slotları (limit sayacı)
  - x_zaman_onerisi.json   -> araştırma botunun 16:30 vs 21:30 kararı
"""

from __future__ import annotations

import json
import re
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

if __package__ in (None, ""):
    import sys

    sys.path.insert(0, str(Path(__file__).resolve().parent))

import config as cfg

# ==================================================================
# KURALLAR (X tavsiyeleri — tek kaynak)
# ==================================================================
GUNLUK_PAYLASIM_LIMITI = 2
MAKS_ETIKET = 2

ODAK_KONULARI = [
    "vergi", "temettü", "temettu", "abd hisse", "hisse analizi",
    "getiri", "portföy", "portfoy", "fon", "kazanç", "bilanço",
]

# Niş dışı konular (finans çerçevesi yoksa paylaşım önerilmez)
ODAK_DISI_KELIMELER = [
    "savaş", "savas", "iran", "israil", "ukrayna", "füze", "fuze",
    "saldırı", "saldiri", "çatışma", "catisma", "jeopolitik",
]

# Finans çerçevesi (odak dışı kelime varsa ama bunlar da varsa sorun yok)
FINANS_KELIMELER = [
    "hisse", "borsa", "temettü", "temettu", "vergi", "getiri",
    "fiyat", "piyasa", "fed", "faiz", "dolar", "nasdaq", "portföy",
    "portfoy", "analiz", "kazanç", "kazanc", "bilanço", "bilanco",
    "yatırım", "yatirim", "endeks", "boz", "petrol", "brent", "enerji",
]

# X'in "Yapma" listesi: takip ricası
YASAK_RICA_DESENI = re.compile(
    r"(takip\s+edin|takipçi\s+ol|takip\s+etmeyi\s+unutma|"
    r"takibi\s+kaçırm|takibi\s+kacir|beni\s+takip|"
    r"bizi\s+takip|follow\s+me|follow\s+us)",
    re.IGNORECASE,
)


# ==================================================================
# DURUM DOSYALARI
# ==================================================================
def _sayac_dosyasi() -> Path:
    return cfg.DATA_DIR / "paylasim_sayaci.json"


def _oneri_dosyasi() -> Path:
    return cfg.DATA_DIR / "x_zaman_onerisi.json"


def _bugun() -> str:
    return datetime.now().strftime("%Y-%m-%d")


def sayaci_oku() -> Dict[str, Any]:
    """Bugünün paylasim sayacini okur (gun degisince sifirlanir)."""
    try:
        veri = json.loads(_sayac_dosyasi().read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        veri = {}
    if veri.get("gun") != _bugun():
        return {"gun": _bugun(), "gonderilen": []}
    return veri


def paylasim_kaydet(slot: str) -> None:
    """Basarili bir BUNU PAYLAS bildirimini sayaca yazar."""
    veri = sayaci_oku()
    kayit = {
        "slot": slot,
        "saat": datetime.now().strftime("%H:%M"),
        "at": datetime.now().isoformat(timespec="seconds"),
    }
    if kayit not in veri["gonderilen"]:
        veri["gonderilen"].append(kayit)
    try:
        _sayac_dosyasi().write_text(
            json.dumps(veri, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
    except Exception as exc:  # noqa: BLE001
        print(f"[kesif] sayac yazilamadi: {exc}")


def oneri_oku() -> Dict[str, Any]:
    """Araştırma botunun 16:30 vs 21:30 kararini okur.

    Varsayilan (veri yok): yeterli_veri=False -> limit asiminda
    3. slot icerikle birlikte UYARILI gonderilir (deney surer).
    """
    bos = {
        "yeterli_veri": False,
        "en_iyi_slot": None,
        "zayif_slot": None,
        "gerekce": "",
        "guncelleme": None,
    }
    try:
        veri = json.loads(_oneri_dosyasi().read_text(encoding="utf-8"))
        if isinstance(veri, dict):
            bos.update({k: veri.get(k, bos.get(k)) for k in bos})
            return bos
    except Exception:  # noqa: BLE001
        pass
    return bos


# ==================================================================
# GÜNLÜK PAYLAŞIM LİMİTİ (kural 1) — paylas_bildirimi kullanır
# ==================================================================
def paylasim_karari(slot: str) -> Dict[str, str]:
    """Bu slot gönderilmeli mi? -> {"karar": ..., "gerekce": ...}

    Kararlar:
      GONDER            -> normal gönder
      ATLA              -> içerik yerine limit uyarısı gönder
      GONDER_UYARILI    -> gönder ama 3. paylaşım uyarısı ekle
                           (araştırma verisi yetersizken deney sürer)
    """
    sayac = sayaci_oku()
    gonderilen = [k.get("slot") for k in sayac.get("gonderilen", [])]
    sayi = len(gonderilen)
    oneri = oneri_oku()
    yeterli = bool(oneri.get("yeterli_veri"))
    en_iyi = oneri.get("en_iyi_slot")
    zayif = oneri.get("zayif_slot")

    # --- Limit DOLDU ---
    if sayi >= GUNLUK_PAYLASIM_LIMITI:
        if yeterli and en_iyi and slot != en_iyi:
            return {
                "karar": "ATLA",
                "gerekce": (
                    f"Günlük {GUNLUK_PAYLASIM_LIMITI} paylaşım limiti doldu "
                    f"({', '.join(str(s) for s in gonderilen)} gönderildi).\n"
                    f"Araştırma: en iyi slot {en_iyi} — bugün o zaten gitti, "
                    "bu slot yarına bırakıldı.\n"
                    "X kuralı: günde 1-2 kaliteli paylaşım."
                ),
            }
        if yeterli and en_iyi and slot == en_iyi:
            # Güçlü slot limit dolu olsa da gider mi? HAYIR — sert limit 2.
            # (Zayıf slot daha önce atlanmıştıysa bu duruma düşülmez.)
            return {
                "karar": "ATLA",
                "gerekce": (
                    f"Günlük {GUNLUK_PAYLASIM_LIMITI} paylaşım limiti doldu "
                    f"({', '.join(str(s) for s in gonderilen)}).\n"
                    "X kuralı: günde 1-2 kaliteli paylaşım — bu slot yarına "
                    "planlandı."
                ),
            }
        # Veri yetersiz -> deney: içerik + uyarı (kullanıcı seçimi)
        return {
            "karar": "GONDER_UYARILI",
            "gerekce": (
                f"X günde {GUNLUK_PAYLASIM_LIMITI} diyor ama bugün {sayi + 1}. "
                "paylaşım — araştırma verisi yetersiz, deney sürüyor."
            ),
        }

    # --- Limit İÇİ ama ARAŞTIRMA zayıf slotu gösteriyor ---
    # (Yerini güçlü slota ayır: bugün zaten 1 paylaşım gittiyse)
    if (
        yeterli
        and zayif
        and en_iyi
        and slot == zayif
        and slot != en_iyi
        and sayi > 0
        and en_iyi not in gonderilen
    ):
        return {
            "karar": "ATLA",
            "gerekce": (
                f"Araştırma kararı: bu slot ({slot}) zayıf görünüyor, "
                f"yerine {en_iyi} slota yer bırakıldı.\n"
                f"Araştırma notu: {oneri.get('gerekce', '')[:200]}\n"
                "X kuralı: günde 1-2 kaliteli paylaşım."
            ),
        }

    return {"karar": "GONDER", "gerekce": ""}


# ==================================================================
# ETİKET KISITLAMA (kural 3) — paylas_bildirimi kullanır
# ==================================================================
def etiket_kisitle(metin: str, maks: int = MAKS_ETIKET) -> str:
    """En fazla `maks` hashtag bırakir; fazlasini siler."""
    bulunan = list(re.finditer(r"#\w+", metin))
    if len(bulunan) <= maks:
        return metin
    silinecek = bulunan[maks:]  # sondan itibaren fazlalik
    for m in reversed(silinecek):
        bas, bit = m.span()
        # Onceki boslugu da temizle
        while bas > 0 and metin[bas - 1] == " ":
            bas -= 1
        metin = metin[:bas] + metin[bit:]
    return metin


# ==================================================================
# METİN KONTROLÜ (kural 2/3/4/5) — x_post_reviewer kullanır
# ==================================================================
def kesif_kontrolu(tweet: str, prefix: str = "") -> List[Dict[str, Any]]:
    """Tek bir tweet'i X keşif kurallarına göre inceler.

    Dönüş: reviewer ile aynı şema -> {type, severity, detail, fix}
    """
    hatalar: List[Dict[str, Any]] = []
    text = tweet.strip()
    if not text:
        return hatalar

    # 3) Etiket fazlalığı (en fazla 2)
    etiketler = re.findall(r"#\w+", text)
    if len(etiketler) > MAKS_ETIKET:
        hatalar.append({
            "type": "KEŞİF · ETİKET FAZLALIĞI",
            "severity": "UYARI",
            "detail": (
                f"{prefix}{len(etiketler)} etiket: "
                + " ".join(etiketler)
                + f" — X tavsiyesi: en fazla {MAKS_ETIKET}, fazlası spam."
            ),
            "fix": f"En fazla {MAKS_ETIKET} etiket bırak.",
        })

    # 4) "Takip edin" ricası (X'in Yapma listesi)
    m = YASAK_RICA_DESENI.search(text)
    if m:
        hatalar.append({
            "type": "KEŞİF · TAKİP RİCASI",
            "severity": "HATA",
            "detail": (
                f"{prefix}Takip ricası bulundu: \"{m.group(0)}\" — "
                "X bunu spam sayıyor."
            ),
            "fix": "Takip ricasını kaldır, yerine soru/kendi fikrini koy.",
        })

    # 5) Niş odak: savaş/jeopolitik + finans çerçevesi yoksa
    #    (etiketler içerik sayılmaz - #Borsa'ya sarılan savaş haberi
    #    finans çerçevesi değildir)
    dusuk = text.lower()
    govdesiz = re.sub(r"#\w+", " ", dusuk)
    odak_disi = [k for k in ODAK_DISI_KELIMELER if k in dusuk]
    finans_var = any(k in govdesiz for k in FINANS_KELIMELER)
    if odak_disi and not finans_var:
        hatalar.append({
            "type": "KEŞİF · ODAK DIŞI",
            "severity": "UYARI",
            "detail": (
                f"{prefix}Konu niş dışında: {', '.join(odak_disi[:3])} — "
                "X tavsiyesi: vergi/temettü/ABD hisse odağında kal."
            ),
            "fix": "Konuyu finans çerçevesine bağla ya da paylaşmadan bırak.",
        })

    # 2) Kendi analizi: çok kısa + soru yok + veri yok
    if len(text) < 80 and "?" not in text and not re.search(r"\d", text):
        hatalar.append({
            "type": "KEŞİF · ANALİZ EKSİK",
            "severity": "UYARI",
            "detail": (
                f"{prefix}Çok kısa ({len(text)} krk) ve soru/rakam yok — "
                "X: tek cümlelik haber yeterli değil, kendi analizini ekle."
            ),
            "fix": "Kendi fikrini/verini ekle ve sonuna soru koy.",
        })

    return hatalar


# ==================================================================
# ÖĞRENME İPUÇLARI (tüm kurallar) — x_growth_agent kullanır
# ==================================================================
def ogrenme_ipuclari() -> List[str]:
    """X keşif kurallarından büyüme ipuçları (Turkce)."""
    return [
        (
            f"🔎 X KEŞİF KURALI: Günde en fazla {GUNLUK_PAYLASIM_LIMITI} "
            "kaliteli paylaşım — art arda çok paylaşım algoritma "
            "tarafından cezalandırılır."
        ),
        (
            "💬 Her tweet'te SORU + KENDİ FİKRİN olsun — sadece haber/quote "
            "yetmez; \"Sizce $CVX alınır mı?\" tarzı sorular işe yarar."
        ),
        (
            f"🏷️ En fazla {MAKS_ETIKET} etiket (#Borsa + bir tanesi) — "
            "fazlası spam sayılır, arama için ikisi yeterli."
        ),
        (
            "🚫 \"Takip edin\" diye rica etme — X'in Yapma listesinde."
        ),
        (
            "🎯 Nişinde kal: vergi, temettü, ABD hisse analizi — "
            "her konuya atlama (savaş + borsa + AI karışımı keşfi zorlaştırır)."
        ),
        (
            "⏱️ Paylaşımdan SONRA ilk 30 dakika: gelen yanıtlara hemen "
            "cevap ver — erken etkileşim keşif sinyalidir."
        ),
        (
            "🖼️ Görselli + kısa analiz tercih edilir (vergi dilimi "
            "paylaşımı gibi)."
        ),
    ]


# ==================================================================
# TEST / CLI
# ==================================================================
if __name__ == "__main__":
    print("=== X KEŞİF KURALLARI ===")
    for ipucu in ogrenme_ipuclari():
        print(f"  {ipucu}")

    print("\n=== LİMİT DURUMU ===")
    sayac = sayaci_oku()
    print(f"  Bugün gönderilen: {len(sayac['gonderilen'])}/"
          f"{GUNLUK_PAYLASIM_LIMITI} -> {sayac['gonderilen']}")
    for s in ("09", "16", "21"):
        karar = paylasim_karari(s)
        print(f"  slot {s}: {karar['karar']}"
              + (f" | {karar['gerekce'][:70]}" if karar["gerekce"] else ""))

    print("\n=== ÖRNEK METİN KONTROLÜ ===")
    ornek = (
        "#IranWar #Borsa #Yatirim #YapayZeka İran gerçekten saldırıyor, "
        "takip edin!"
    )
    for h in kesif_kontrolu(ornek, prefix="Paylaşım: "):
        print(f"  [{h['severity']}] {h['type']}: {h['detail']}")
    print(f"  kırpılmış: {etiket_kisitle(ornek)}")

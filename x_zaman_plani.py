"""
X Zaman Plani Ajani (Paylasim / Yorum / RT Hatirlaticisi)

NEDEN OLUSTURULDU?
---------------------------------
Kullanici istegi: "X'te en iyi bu konularda hangi saatlerde neler
yapmaliyim? Yorum mu yapmaliyim, RT mi? Hatirlat bana."

ARASTIRMA KAYNAĞI (Buffer, 8.7 milyon gonderi analizi, 2026):
  - En iyi genel etkileşim: hafta ici 09:00-11:00 (yerel saat)
  - En iyi gunler: Çarşamba, Salı, Perşembe
  - En kotu gunler: Cumartesi, Cuma
  - En kotu saatler: aksam 18:00-23:00 (genel icerikte dusuk etkileşim)
  - Icerik gonderiminden sonra yoruma donmek etkileşimi ~%8 artirir

BUNUN YANINA BORSÖZELI PENCERELER (TRT, sistemimizin POSTING_WINDOWS):
  - 16:30-18:00 ABD acilisi (EN GUCLU paylasim)
  - 21:30-23:00 Guc Saati (kapanisa dogru ozet)
  - 23:00-24:00 Kapanis sonrasi (temettu / ertesi gun)

KURAL: Bildirimler TAM TURKCE. Grafik ekli gonderilir.
"""

from __future__ import annotations

import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent))

import config as cfg

# ------------------------------------------------------------------
# GUNLUK ZAMAN PLANI (TRT saatleri)
# ------------------------------------------------------------------
# her satir: (baslangic_saat, bitis_saat, islem_etiketi, ne_yapilacak, kaynak)
GUNLUK_PLAN: List[Dict[str, Any]] = [
    {
        "start": 8.0,
        "end": 9.0,
        "action": "YORUM TURU",
        "what": (
            "İlk 30 dakika: rakip/büyük hesapların gönderilerine "
            "ANLAMLI yorum yaz (kopyala-yapıştır değil, 2-3 cümlelik "
            "fikir). Yorum = ücretsiz görünürlük."
        ),
        "why": "Buffer: hafta içi 09:00-11:00 en yüksek etkileşim penceresi",
    },
    {
        "start": 9.0,
        "end": 11.0,
        "action": "PAYLAŞIM (genel içerik)",
        "what": (
            "Eğitim/takvim/temettü içeriğini burada paylaş. "
            "Sabah rutini olan yatırımcılar feed'i açıyor."
        ),
        "why": "8.7M gönderi analizi: 09:00-11:00 haftanın en güçlü saati",
    },
    {
        "start": 11.0,
        "end": 14.0,
        "action": "YORUM + ETKİLEŞİM",
        "what": (
            "Kendi gönderilerine gelen yorumlara CEVAP VER (etkileşimi "
            "%8 artırır). Sonra 5-10 ilgili hesabı beğen + yorum."
        ),
        "why": "Algoritma: cevaplanan yorumlar öne çıkar",
    },
    {
        "start": 14.0,
        "end": 16.5,
        "action": "HAZIRLIK",
        "what": (
            "ABD öncesi: günün analizini GÖZDEN GEÇİR, grafikleri hazırla. "
            "16:20'de hazır ol - açılış dalgasını kaçırma."
        ),
        "why": "Piyasa açılışından 1 saat önce hazırlık penceresi",
    },
    {
        "start": 16.5,
        "end": 18.0,
        "action": "⭐ PAYLAŞIM (EN GÜÇLÜ)",
        "what": (
            "GÜNLÜK ANALİZ TWEET'İNİ + GRAFİĞİ burada paylaş. "
            "ABD açılıyor, tüm gözler burada - en yüksek görünürlük."
        ),
        "why": "Sistem skoru 98/100 - açılış hareketi trend oluşturur",
    },
    {
        "start": 18.0,
        "end": 19.0,
        "action": "YORUM TURU (İLK 30 DK KRİTİK)",
        "what": (
            "Paylaşımdan SONRA İLK 30 DAKİKA: gelen tüm yorumlara CEVAP "
            "VER (erken etkileşim keşif sinyalidir). Sonra beğeni/yorum "
            "turuna devam et."
        ),
        "why": "X: ilk 30 dk'daki yanıtlar algoritma keşfini tetikler",
    },
    {
        "start": 19.0,
        "end": 21.5,
        "action": "RT + BEĞENİ",
        "what": (
            "Büyük hesapların AÇILIŞ yorumlarını RT et + kendi "
            "takipçi kitlenle etkileşim. İçerik üretme, dinlen."
        ),
        "why": "Öğleden sonra pencere (skor 70) - pasif etkileşim saati",
    },
    {
        "start": 21.5,
        "end": 23.0,
        "action": "⭐ PAYLAŞIM (GÜÇ SAATİ)",
        "what": (
            "Günün ÖZETİ / kazanç-kayıp içeriği. Kapanışa 1 saat kala "
            "en yoğun işlem saati."
        ),
        "why": "Sistem skoru 92/100 - kapanış analizleri tutar",
    },
    {
        "start": 23.0,
        "end": 24.0,
        "action": "TEMETTÜ / ERTESİ GÜN",
        "what": (
            "Temettü içeriği veya ertesi gün beklentisi. "
            "Son paylaşımdan sonra yorumları da cevaplamayı unutma."
        ),
        "why": "Kapanış sonrası pencere (skor 85) - son fiyatlar netleşir",
    },
]

# Haftanin gunleri icin ek not (Buffer analizi)
GUN_NOTU = {
    0: "Pazartesi: Haftaya giriş - ortalama etkileşim",
    1: "Salı: ⭐ HAFTANIN EN İYİ 2. GÜNÜ - en iyi içeriğini bugüne koy",
    2: "Çarşamba: ⭐ HAFTANIN EN İYİ GÜNÜ - 09:00-11:00 kritik",
    3: "Perşembe: ⭐ HAFTANIN EN İYİ 3. GÜNÜ - güçlü etkileşim",
    4: "Cuma: ⚠️ ZAYIF GÜN - sadece zorunlu içerik, beklentiyi düşük tut",
    5: "Cumartesi: ⚠️ EN ZAYIF GÜN - içerik paylaşma, sadece yorum/RT",
    6: "Pazar: ⚠️ Düşük etkileşim - haftalık plan paylaşılabilir",
}


# ------------------------------------------------------------------
# PLAN URETIMI
# ------------------------------------------------------------------
def su_anki_pencere(now: Optional[datetime] = None) -> Optional[Dict[str, Any]]:
    now = now or datetime.now()
    h = now.hour + now.minute / 60
    for p in GUNLUK_PLAN:
        if p["start"] <= h < p["end"]:
            return p
    return None


def sonraki_pencere(now: Optional[datetime] = None) -> Optional[Dict[str, Any]]:
    now = now or datetime.now()
    h = now.hour + now.minute / 60
    gelecek = [p for p in GUNLUK_PLAN if p["start"] > h]
    return gelecek[0] if gelecek else GUNLUK_PLAN[0]


def _saat_str(saat: float) -> str:
    s = int(saat)
    d = int(round((saat - s) * 60))
    return f"{s:02d}:{d:02d}"


def build_plan(now: Optional[datetime] = None) -> str:
    """Gunun tam zaman planini TURKCE metin olarak uretir."""
    now = now or datetime.now()
    gun_adi = [
        "Pazartesi", "Salı", "Çarşamba", "Perşembe",
        "Cuma", "Cumartesi", "Pazar",
    ][now.weekday()]

    simdi = su_anki_pencere(now)
    sonraki = sonraki_pencere(now)

    lines: List[str] = []
    lines.append(
        f"🕐 X ZAMAN PLANI — {now.strftime('%d.%m.%Y')} {gun_adi}"
    )
    lines.append(f"Şu an: {now.strftime('%H:%M')}")
    lines.append("")

    if simdi:
        lines.append(f"👉 ŞİMDİ: {simdi['action']}")
        lines.append(f"   {simdi['what']}")
        lines.append("")

    if sonraki and sonraki is not simdi:
        lines.append(
            f"⏭ Sıradaki: {_saat_str(sonraki['start'])} — "
            f"{sonraki['action']}"
        )
        lines.append("")

    lines.append("— GÜNÜN TAM PLANI (TRT) —")
    for p in GUNLUK_PLAN:
        isaret = "👉" if p is simdi else "  "
        lines.append(
            f"{isaret} {_saat_str(p['start'])}-{_saat_str(p['end'])} "
            f"{p['action']}"
        )

    lines.append("")
    lines.append(f"📅 {GUN_NOTU[now.weekday()]}")
    lines.append("")
    lines.append("KISA KURALLAR:")
    lines.append("• Paylaşım → sabah 09-11 veya açılış 16:30-18:00")
    lines.append(
        "• GÜNDE EN FAZLA 2 paylaşım (X keşif kuralı: 5-6 paylaşım "
        "cezalandırılır)"
    )
    lines.append(
        "• Her paylaşımda SORU + kendi analizi; en fazla 2 etiket; "
        "\"takip edin\" deme"
    )
    lines.append(
        "• Yorum → paylaşımdan SONRA İLK 30 DAKİKA içinde (kritik)"
    )
    lines.append("• RT → 19:00-21:30 (dinlenme saati, pasif etkileşim)")
    lines.append("• Akşam 18:00-23:00 genel içerikte ZAYIF - ısrar etme")
    lines.append("• En iyi günler: Çarşamba > Salı > Perşembe")
    lines.append("• Niş odak: vergi, temettü, ABD hisse analizi")
    lines.append("")
    lines.append("Yatırım tavsiyesi değildir.")

    return "\n".join(lines)


def build_kisa_hatirlatma(now: Optional[datetime] = None) -> tuple[str, str]:
    """Kisa bildirim: (baslik, metin) - su an ne yapilacak + sonraki."""
    now = now or datetime.now()
    simdi = su_anki_pencere(now)
    sonraki = sonraki_pencere(now)

    baslik = f"X Planı — {now.strftime('%H:%M')}"
    parts: List[str] = []
    if simdi:
        parts.append(f"👉 ŞİMDİ: {simdi['action']}")
        parts.append(simdi["what"])
    if sonraki and sonraki is not simdi:
        parts.append("")
        parts.append(
            f"⏭ {_saat_str(sonraki['start'])}: {sonraki['action']}"
        )
    parts.append("")
    parts.append(GUN_NOTU[now.weekday()])
    return baslik, "\n".join(parts)


# ------------------------------------------------------------------
# BILDIRIM
# ------------------------------------------------------------------
def bildir(kisa: bool = True, gorsel: Optional[str] = None) -> bool:
    """Telefona zaman plani bildirimi gonderir (grafik ekli)."""
    from advanced.telefon_bildirim import send_push

    if kisa:
        baslik, metin = build_kisa_hatirlatma()
    else:
        baslik = "X Zaman Planı — Bugün"
        metin = build_plan()

    return send_push(baslik, metin, tags="clock3", priority=3, image=gorsel)


# Hatirlatma gonderilecek saatler (TRT) - her saat basi spam olmasin
# 17 ve 22: paylasimdan SONRA ilk 30 dakika yanit hatirlatmasi (X kurali)
HATIRLATMA_SAATLERI = {8, 9, 11, 14, 16, 17, 18, 19, 21, 22, 23}


def _ilk_30dk_hatirlatmasi(saat: int) -> Optional[tuple]:
    """16:30/21:30 paylasimindan sonraki ilk 30 dk icin ozel mesaj.

    Dönüş: (baslik, metin) ya da bu saatte ozel mesaj yoksa None.
    """
    if saat == 17:
        return (
            "⏱ İlk 30 dakika · 16:30 paylaşımı",
            "16:30 paylaşımına gelen yanıtlara ŞİMDİ cevap ver.\n"
            "X kuralı: paylaşımdan sonraki ilk 30 dakikadaki erken "
            "etkileşim keşif sinyalidir — görünürlüğü bu pencere belirler.\n"
            "Günde en fazla 2 paylaşım: bugün 2. slot 21:30'da.",
        )
    if saat == 22:
        return (
            "⏱ İlk 30 dakika · 21:30 paylaşımı",
            "21:30 paylaşımına gelen yanıtlara ŞİMDİ cevap ver.\n"
            "X kuralı: ilk 30 dakikadaki erken etkileşim keşif "
            "sinyalidir.\n"
            "Bugünkü paylaşımlar tamam — yarına kadar yeni paylaşım yok."
        )
    return None


def bildir_saatlik() -> bool:
    """Saatlik gorev icin: sadece uygun saatte hatirlatma gonderir.

    Donen: True = gonderildi, False = bu saatte gonderim yapilmadi.
    """
    now = datetime.now()
    if now.hour not in HATIRLATMA_SAATLERI:
        return False
    # Ayni saatte tekrar gondermemek icin durum dosyasi
    durum = cfg.DATA_DIR / "x_zaman_durum.json"
    try:
        import json

        if durum.exists():
            eski = json.loads(durum.read_text(encoding="utf-8"))
            if eski.get("last_at", "").startswith(now.strftime("%Y-%m-%dT%H")):
                return False
        durum.write_text(
            json.dumps(
                {"last_at": now.isoformat(timespec="minutes")},
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )
    except Exception:  # noqa: BLE001
        pass

    # Once ozel mesaj (ilk 30 dk yanit kurali), yoksa normal plan
    ozel = _ilk_30dk_hatirlatmasi(now.hour)
    if ozel:
        from advanced.telefon_bildirim import send_push

        baslik, metin = ozel
        return send_push(baslik, metin, tags="hourglass", priority=4)

    return bildir(kisa=True)


if __name__ == "__main__":
    # CLI: tam plan yazdir / istege bagli bildir
    if "--bildir" in sys.argv:
        ok = bildir(kisa=False)
        print(f"Bildirim: {'gonderildi' if ok else 'basarisiz'}")
    elif "--saatlik" in sys.argv:
        ok = bildir_saatlik()
        print(
            "Hatirlatma: gonderildi"
            if ok
            else "Bu saatte gonderim yok (uygun saatte tekrar dene)"
        )
    else:
        print(build_plan())

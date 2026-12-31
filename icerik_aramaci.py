"""
İçerik Aşı Ajanı (Araştırmacı)

NEDEN OLUSTURULDU?
---------------------------------
Kullanici istegi: "Bu planda neler paylaşmam gerektiğini sürekli
araştırarak bana hazır yapmam gerekenleri söylesin, bildirimde bana
bulsun ve göndersin."

NE YAPAR?
---------------------------------
1. Ucretsiz kaynaklardan (API ANAHTARI YOK) gunun konularini tarar:
   - Yahoo Finance trend hisseleri
   - CNBC / MarketWatch basliklari (RSS)
   - yfinance haber akisi
2. Haftalik duzene (icerik_plani) gore BUGUNUN gununu dikkate alir
   (Pazartesi takvim, Carsamba temettu egitimi, Cuma karne ...)
3. 2-3 ADET HAZIR PAYLASIM FIKRI uretir (kopyala-yapistir metin)
4. Istersen telefona bildirim olarak gonderir

KULLANIM:
    python icerik_aramaci.py            # yazdir
    python icerik_aramaci.py --bildir   # telefona gonder
    python icerik_aramaci.py --sabah    # 09:00 paylasim saatinde gonder
"""

from __future__ import annotations

import re
import sys
import xml.etree.ElementTree as ET
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional
from urllib.request import Request, urlopen

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent))

import config as cfg

OUT_DIR = Path(__file__).resolve().parent / "x_paylasim" / "icerik"

# Ucretsiz RSS kaynaklari (anahtar gerektirmez)
RSS_KAYNAKLARI = [
    ("CNBC", "https://www.cnbc.com/id/100003114/device/rss/rss.html"),
    ("MarketWatch", "https://feeds.content.dowjones.io/public/rss/mw_topstories"),
    ("Yahoo Finance", "https://feeds.finance.yahoo.com/rss/2.0/headline?s=^GSPC&region=US&lang=en-US"),
]

# Turkce cekirdek anahtar kelimeler - hangi baslik one cikar?
ONCELIKLI_KELIMELER = {
    "temettu": ["dividend", "payout", "yield"],
    "bilanco": ["earnings", "revenue", "quarter", "eps", "profit"],
    "fed": ["fed", "powell", "rate", "inflation", "fomc"],
    "enerji": ["oil", "crude", "energy", "opec", "gas"],
    "teknoloji": ["ai", "chip", "nvidia", "semiconductor", "tech"],
    "banka": ["bank", "goldman", "jpmorgan", "morgan stanley"],
    "saglik": ["pharma", "drug", "health", "fda", "hospital"],
}

# Kategori -> Turkce baslik
KATEGORI_TR = {
    "temettu": "TEMETTÜ",
    "bilanco": "BİLANÇO",
    "fed": "FED / MAKRO",
    "enerji": "ENERJİ",
    "teknoloji": "TEKNOLOJİ / YAPAY ZEKÂ",
    "banka": "BANKACILIK",
    "saglik": "SAĞLIK",
    "genel": "GENEL PİYASA",
}


# ------------------------------------------------------------------
# 1) HABER TOPLAMA
# ------------------------------------------------------------------
def _rss_indir(url: str, timeout: int = 12) -> List[Dict[str, str]]:
    """RSS akisindan basliklari cekir (ucuz ve anahtarsiz)."""
    basliklar: List[Dict[str, str]] = []
    try:
        req = Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urlopen(req, timeout=timeout) as resp:
            kok = ET.fromstring(resp.read())
        for item in kok.iter("item"):
            bas = item.findtext("title") or ""
            bag = item.findtext("link") or ""
            if bas.strip():
                basliklar.append({"title": bas.strip(), "link": bag.strip()})
    except Exception:  # noqa: BLE001
        pass
    return basliklar


def _yfinance_haberler() -> List[Dict[str, str]]:
    """Yahoo Finance gunun one cikan haberleri (yfinance, anahtarsiz)."""
    sonuclar: List[Dict[str, str]] = []
    try:
        import yfinance as yf

        # Gunun trend hisseleri
        try:
            trend = yf.trending_tickers("US")
            ticker_list = [
                t for t in (trend if isinstance(trend, list) else [])[:5]
            ]
        except Exception:  # noqa: BLE001
            ticker_list = []
        for tk in ticker_list:
            kod = getattr(tk, "symbol", None) or (
                tk.get("symbol", "") if isinstance(tk, dict) else ""
            )
            if kod:
                sonuclar.append(
                    {"title": f"Trend: ${kod} bugün gündemde", "link": ""}
                )
    except Exception:  # noqa: BLE001
        pass
    return sonuclar


def haberleri_topla() -> List[Dict[str, str]]:
    """Tum kaynaklardan basliklari birlestirir ve tekillestirir."""
    tum: List[Dict[str, str]] = []
    for _, url in RSS_KAYNAKLARI:
        tum.extend(_rss_indir(url))
    tum.extend(_yfinance_haberler())

    gorulen: set = set()
    benzersiz: List[Dict[str, str]] = []
    for h in tum:
        key = h["title"].lower()[:60]
        if key in gorulen:
            continue
        gorulen.add(key)
        benzersiz.append(h)
    return benzersiz


# ------------------------------------------------------------------
# 2) KATEGORILESTIRME
# ------------------------------------------------------------------
def kategorize_et(baslik: str) -> str:
    low = baslik.lower()
    en_cok = ("genel", 0)
    for kat, kelimeler in ONCELIKLI_KELIMELER.items():
        skor = sum(1 for k in kelimeler if k in low)
        if skor > en_cok[1]:
            en_cok = (kat, skor)
    return en_cok[0]


def gunun_konulari(haberler: List[Dict[str, str]], limit: int = 6) -> List[Dict[str, str]]:
    """Kategoriye gore one cikan basliklari secer (her kategoriden en fazla 2)."""
    puanli: List[tuple] = []
    for h in haberler:
        kat = kategorize_et(h["title"])
        puan = 0
        low = h["title"].lower()
        for kelimeler in ONCELIKLI_KELIMELER.values():
            puan += sum(1 for k in kelimeler if k in low)
        puanli.append((puan, kat, h))

    puanli.sort(key=lambda x: -x[0])
    secilen: List[Dict[str, str]] = []
    sayac: Dict[str, int] = {}
    for puan, kat, h in puanli:
        if puan == 0:
            continue
        if sayac.get(kat, 0) >= 2:
            continue
        sayac[kat] = sayac.get(kat, 0) + 1
        h2 = dict(h)
        h2["kategori"] = kat
        secilen.append(h2)
        if len(secilen) >= limit:
            break

    # Kategori tuketilmisse genel basliklarla tamamla
    if len(secilen) < 3:
        for puan, kat, h in puanli:
            if h in [s for s in secilen]:
                continue
            h2 = dict(h)
            h2["kategori"] = kat
            secilen.append(h2)
            if len(secilen) >= limit:
                break
    return secilen


# ------------------------------------------------------------------
# 3) HAZIR PAYLASIM FIKRI URETIMI
# ------------------------------------------------------------------
def _ilk_cumle(baslik: str) -> str:
    """Basliktan Turkce bir acilis cumlesi uretir (yakin ceviri + yorum)."""
    # Basligi Turkceye cevirmek yerine kisa bir ozet + kendi yorumumuz
    temiz = re.sub(r"\s+", " ", baslik).strip()
    if len(temiz) > 110:
        temiz = temiz[:110].rsplit(" ", 1)[0] + "…"
    return temiz


def fikirleri_uret(haberler: List[Dict[str, str]]) -> List[Dict[str, str]]:
    """Haftalik duzene gore bugun icin 2-3 hazir paylasim fikri uretir."""
    from icerik_plani import plan_for

    plan = plan_for()
    tur = plan.get("type", "hisse_analizi")
    etiket = plan.get("type_label", "")
    konular = gunun_konulari(haberler)

    fikirler: List[Dict[str, str]] = []

    # FIKIR 1: Haftalik duzen + gunun trend konusu
    if konular:
        k = konular[0]
        kat_adi = KATEGORI_TR.get(k.get("kategori", "genel"), "PİYASA")
        fikirler.append(
            {
                "baslik": f"1️⃣ {kat_adi} köşesi — {etiket}",
                "metin": (
                    f"📊 {kat_adi} GÜNDEMİ\n\n"
                    f"Günün öne çıkan başlığı: {_ilk_cumle(k['title'])}\n\n"
                    f"Bu gelişme bizim açımızdan önemli çünkü "
                    f"portföy takibimizde bu alanı hafta boyunca "
                    f"izliyoruz.\n\n"
                    f"Sizce bu gelişme piyasayı nasıl etkiler? 👇\n"
                    f"#{kat_adi.replace(' ', '').replace('/', '')} "
                    f"#Borsa #Yatirim\nYatırım tavsiyesi değildir."
                ),
            }
        )

    # FIKIR 2: Ikinci kategori (farkli aci)
    if len(konular) > 1:
        k2 = konular[1]
        kat2 = KATEGORI_TR.get(k2.get("kategori", "genel"), "PİYASA")
        fikirler.append(
            {
                "baslik": f"2️⃣ {kat2} soru-cevap — etkileşim",
                "metin": (
                    f"💬 {kat2} — SORU\n\n"
                    f"Başlık: {_ilk_cumle(k2['title'])}\n\n"
                    f"Takipçilerimize sorumuz: Bu durum sizin "
                    f"yatırım kararınızı değiştirir mi?\n\n"
                    f"A — Değiştirir, pozisyon küçültürüm\n"
                    f"B — Değiştirmez, uzun vadeli bakarım\n"
                    f"C — Henüz veri eksik, beklerim\n\n"
                    f"Yorumlarda yazın 👇\n"
                    f"#{kat2.replace(' ', '').replace('/', '')} #Borsa\n"
                    f"Yatırım tavsiyesi değildir."
                ),
            }
        )

    # FIKIR 3: Gune ozel (haftalik planin kendi turu icin ipucu)
    ipuc_map = {
        "takvim": (
            "3️⃣ Takvim ipucu",
            "📅 Bu hafta takvimdeki bir tarihi seçip tek satırlık "
            "hatırlatma paylaşın: 'Bu hafta X açıklıyor — radarımızda.'",
        ),
        "temettu_egitim": (
            "3️⃣ Temettü örneği",
            "🎓 Basit bir örnek: 'Ayda 1.000 $ biriktiren biri "
            "%6 verimli hisselerle yılda 600 $ temettü alır' — "
            "kendi hesabınızı ekleyin.",
        ),
        "karne": (
            "3️⃣ Şeffaflık turu",
            "📇 Bu haftanın en iyi ve en kötü tahminini yan yana "
            "koyun — şeffaflık güven kazandırır.",
        ),
        "portfoy": (
            "3️⃣ Portföy sorusu",
            "💼 '1.000 $ tek hisseye mi, 5'li sepete mi?' sorusunu "
            "hafta sonu etkileşimi için kullanın.",
        ),
        "hisse_analizi": (
            "3️⃣ Günün analizi ipucu",
            "📈 Analiz tweet'ini açılış saatinde (16:30-18:00) "
            "grafikle paylaşın, ardından 1 saat yorumlara cevap verin.",
        ),
    }
    baslik3, metin3 = ipuc_map.get(
        tur, ("3️⃣ Genel ipucu", "Bugün plana sadık kalın.")
    )
    fikirler.append({"baslik": baslik3, "metin": metin3})

    return fikirler


# ------------------------------------------------------------------
# 4) RAPOR + BILDIRIM
# ------------------------------------------------------------------
def rapor_uret() -> str:
    """Gunun arastirma raporunu TURKCE metin olarak uretir."""
    haberler = haberleri_topla()
    konular = gunun_konulari(haberler)
    fikirler = fikirleri_uret(haberler)

    from icerik_plani import plan_for

    plan = plan_for()
    today = datetime.now()

    satirlar: List[str] = []
    satirlar.append(f"🔍 ARAŞTIRMA — {today.strftime('%d.%m.%Y')}")
    satirlar.append(f"📋 Bugünün planı: {plan.get('type_label', '-')}")
    satirlar.append("")

    if konular:
        satirlar.append("— GÜNÜN KONULARI (ücretsiz kaynak taraması) —")
        for k in konular[:5]:
            kat = KATEGORI_TR.get(k.get("kategori", "genel"), "PİYASA")
            bas = k["title"]
            if len(bas) > 90:
                bas = bas[:90].rsplit(" ", 1)[0] + "…"
            satirlar.append(f"• [{kat}] {bas}")
        satirlar.append("")
    else:
        satirlar.append("(Bugün kaynaklardan başlık çekilemedi)")
        satirlar.append("")

    satirlar.append("— HAZIR PAYLAŞIM FİKİRLERİ —")
    for f in fikirler:
        satirlar.append("")
        satirlar.append(f["baslik"])
        satirlar.append(f["metin"])

    satirlar.append("")
    satirlar.append("Kaynaklar: CNBC, MarketWatch, Yahoo Finance (ücretsiz)")
    return "\n".join(satirlar)


def raporu_kaydet(metin: str) -> Path:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    path = OUT_DIR / f"oneri_{datetime.now().strftime('%Y-%m-%d')}.txt"
    path.write_text(metin, encoding="utf-8")
    return path


def bildir(sabah: bool = False) -> bool:
    """Telefona arastirma raporu gonderir (grafikli, tam Turkce)."""
    if sabah:
        # 11:00 yorum/etkilesim penceresi disinda gonderme
        if datetime.now().hour != 11:
            return False

    from advanced.telefon_bildirim import send_push

    metin = rapor_uret()
    raporu_kaydet(metin)

    # Grafik varsa ekle (gunun grafigi)
    today = datetime.now().strftime("%Y-%m-%d")
    gorsel = None
    for aday in (
        Path(__file__).resolve().parent / "x_paylasim" / "tweet_1_borsa"
        / f"grafik_1_{today}.png",
        Path(__file__).resolve().parent / "x_paylasim" / "tweet_2_temettu"
        / f"grafik_2_{today}.png",
    ):
        if aday.exists():
            gorsel = str(aday)
            break

    baslik = (
        f"🔍 Hazır Paylaşım Fikirleri — {datetime.now().strftime('%d.%m')}"
    )
    # ntfy ~4KB limiti
    if len(metin.encode("utf-8")) > 3900:
        metin = metin[:3900]
    return send_push(baslik, metin, tags="mag", priority=3, image=gorsel)


if __name__ == "__main__":
    if "--bildir" in sys.argv:
        ok = bildir()
        print(f"Bildirim: {'gönderildi' if ok else 'gönderilemedi'}")
    elif "--sabah" in sys.argv:
        ok = bildir(sabah=True)
        print(
            "Araştırma raporu: gönderildi"
            if ok
            else "Bu saatte gönderim yok (11:00'de tekrar dene)"
        )
    else:
        metin = rapor_uret()
        raporu_kaydet(metin)
        print(metin)

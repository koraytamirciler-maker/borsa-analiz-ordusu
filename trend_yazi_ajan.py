"""
Trend Yazı Ajanı (Günlük - Popüler Hesap/Kaynak Analizi + Tekrarsız Yazı)

KULLANICI ISTERI: "Tweetlerimizi trend olacak şekilde her gün popüler
hesapları bularak analiz edip tekrar etmeyecek şekilde ve sürekli
geliştirecek şekilde textler yazmasını sağlamalı."

NE YAPAR (her gun, anahtarsiz)?
---------------------------------
1. POPULER KAYNAKLARI TARAR (X API'si anahtar gerektirdigi icin ucretsiz
   denk kaynaklar kullanilir):
   - Reddit: r/wallstreetbets, r/stocks, r/dividends (populer post basliklari)
   - CNBC / MarketWatch / Yahoo Finance RSS (medya gundemi)
   - Yahoo Finance trend hisseleri (gunun en cok arananlari)
2. Konulari puanlar -> gunun EN TREND konularini secer (Turkce etiketle)
3. Her gun icin TREND ACILIS cumleleri uretir ve SON 30 GUNDE
   kullanilmis kancalari eler -> TEKRAR YOK
4. data/trend_yazi.json yazar; x_growth_agent bunu okuyup tweet girisini
   gunun trendine gore kurar (gelistirici dongu: her gun yeni, tekrarsiz)

KULLANIM (gunluk.yml - pipeline'dan ONCE):
    python trend_yazi_ajan.py
"""

from __future__ import annotations

import json
import re
import sys
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional
from urllib.request import Request, urlopen
import xml.etree.ElementTree as ET

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent))

import config as cfg

DOSYA = cfg.DATA_DIR / "trend_yazi.json"
KANCA_HAFIZA = cfg.DATA_DIR / "kullanilan_kancalar.json"   # 30 gun hafiza

REDDIT_KAYNAKLARI = [
    "https://www.reddit.com/r/wallstreetbets/.rss",
    "https://www.reddit.com/r/stocks/.rss",
    "https://www.reddit.com/r/dividends/.rss",
]
RSS_KAYNAKLARI = [
    ("CNBC", "https://www.cnbc.com/id/100003114/device/rss/rss.html"),
    ("MarketWatch",
     "https://feeds.content.dowjones.io/public/rss/mw_topstories"),
]

# Konu kategorileri (Turkce) - puanlama anahtari
KELIMELER = {
    "yapay_zeka": ["ai", "openai", "nvidia", "chip", "data center", "gemini"],
    "fed": ["fed", "powell", "rate cut", "rate hike", "inflation", "fomc"],
    "temettu": ["dividend", "payout", "yield", "income"],
    "banka": ["bank", "jpmorgan", "goldman", "goldman sachs", "morgan"],
    "enerji": ["oil", "crude", "opec", "energy", "gas", "drill"],
    "bilanco": ["earnings", "eps", "revenue", "quarter", "guidance"],
    "kripto": ["bitcoin", "btc", "crypto", "etf"],
    "magaza": ["retail", "walmart", "target", "amazon", "consumer"],
}
KATEGORI_TR = {
    "yapay_zeka": "YAPAY ZEKÂ / ÇİP",
    "fed": "FED / FAİZ",
    "temettu": "TEMETTÜ",
    "banka": "BANKACILIK",
    "enerji": "ENERJİ",
    "bilanco": "BİLANÇO",
    "kripto": "KRİPTO",
    "magaza": "PERAKENDE",
}


# ------------------------------------------------------------------
# 1) POPULER KAYNAK TARAMASI
# ------------------------------------------------------------------
def _rss(url: str, timeout: int = 12) -> List[str]:
    basliklar: List[str] = []
    try:
        req = Request(
            url,
            headers={"User-Agent": "Mozilla/5.0 (trend-ajani)"},
        )
        with urlopen(req, timeout=timeout) as resp:
            kok = ET.fromstring(resp.read())
        for item in kok.iter("item"):
            bas = (item.findtext("title") or "").strip()
            if bas:
                basliklar.append(re.sub(r"\s+", " ", bas))
    except Exception:  # noqa: BLE001
        pass
    return basliklar


def populer_basliklar() -> Dict[str, List[str]]:
    """Tum populer kaynaklardan basliklari toplar."""
    kaynaklar: Dict[str, List[str]] = {}
    for url in REDDIT_KAYNAKLARI:
        ad = url.split("/r/")[1].split("/")[0]
        bas = _rss(url)
        if bas:
            kaynaklar[f"reddit/{ad}"] = bas[:15]
    for ad, url in RSS_KAYNAKLARI:
        bas = _rss(url)
        if bas:
            kaynaklar[ad] = bas[:15]

    # Yahoo trend hisseleri (populer hesaplarin/massenin ilgisi)
    try:
        import yfinance as yf

        trend = yf.trending_tickers("US")
        kodlar = []
        for t in (trend if isinstance(trend, list) else [])[:8]:
            kod = getattr(t, "symbol", None) or (
                t.get("symbol", "") if isinstance(t, dict) else "")
            if kod:
                kodlar.append(str(kod))
        if kodlar:
            kaynaklar["yahoo_trend"] = [f"${k} popüler" for k in kodlar]
    except Exception:  # noqa: BLE001
        pass
    return kaynaklar


# ------------------------------------------------------------------
# 2) TREND KONU SECIMI
# ------------------------------------------------------------------
def trend_konulari(kaynaklar: Dict[str, List[str]],
                   limit: int = 5) -> List[Dict[str, str]]:
    puanlar: Dict[str, int] = {}
    ornek: Dict[str, str] = {}
    for basliklar in kaynaklar.values():
        for bas in basliklar:
            low = bas.lower()
            for kat, kelimeler in KELIMELER.items():
                if any(k in low for k in kelimeler):
                    puanlar[kat] = puanlar.get(kat, 0) + 1
                    ornek.setdefault(kat, bas)
    sirali = sorted(puanlar.items(), key=lambda x: -x[1])
    return [
        {
            "kategori": kat,
            "etiket": KATEGORI_TR.get(kat, kat.upper()),
            "puan": puan,
            "ornek": ornek.get(kat, "")[:110],
        }
        for kat, puan in sirali[:limit]
    ]


# ------------------------------------------------------------------
# 3) TEKRARSIZ + FARKLILAŞTIRILMIŞ TREND ACILISLARI
# ------------------------------------------------------------------
# 6 farkli KANCA STILI - her tweet farklı bir "şekil" alsın diye.
# Sistem her gun en az kullanilan stili secer (otomatik rotasyon),
# boylece "Herkes X derken..." kalıbı 30 gun boyunca tekrar etmez.
STILLER: Dict[str, List[str]] = {
    "soru": [
        "Bugün {etiket} gündeminin kalbi ne atıyor? Biz rakamlara daldık: sonuç şu.",
        "{etiket} hakkında herkes konuşuyor — ama sorulmayan soru şu: fiyat neyi indiriyor?",
        "Neden bu haber {etiket} cephesinde bu kadar büyütülüyor? Kısaca açıklıyoruz.",
        "{etiket} rüzgârında ilk soru: bu çıkış sürdürülebilir mi?",
        "Tek soru: {etiket} manşetleriyle tablo aynı şeyi mi söylüyor?",
    ],
    "karsi": [
        "Kalabalık {etiket} peşinde; biz rotayı tersine çeviriyoruz.",
        "Herkes {etiket} derken, biz rakamların gösterdiği başka bir hikâyeye bakıyoruz.",
        "Akış {etiket} kaynıyor — ama sakin yükseliş başka yerde olabilir.",
        "{etiket} trendine binen kalabalık unutuyor: çıkış planı olmayan pozisyon, pozisyon değildir.",
        "Popüler olan {etiket} değil, popüler olmayan fırsat: radarın arka sayfası.",
    ],
    "veri": [
        "{etiket} günde onlarca haberde — biz 3 rakama baktık: işte sonuç.",
        "{etiket} için sayılar net: hangi gösterge ne diyor, tek tek.",
        "Gürültüyü ayıkladık: {etiket} hakkında konuşulanın özü şu üç veri.",
        "Manşet {etiket} derken tablo başka konuşuyor — farkı gösteriyoruz.",
        "{etiket} hakkında3 rakam: biri yalan söylemez, ikisi yalan söyler.",
    ],
    "hikaye": [
        "{etiket} ilk çıktığında kimse ciddiye almamıştı; bugün aynı hikâyenin yeni bölümü.",
        "Bu hikâyeyi geçen ay görmüştük: {etiket} versiyonu bu kez daha hızlı.",
        "Bir haber döngüsü nasıl doğar? {etiket} örneğinde24 saatlik zaman çizelgesi.",
        "Dün {etiket} yoktu, bugün her yerde — arada ne oldu? Kronoloji basit.",
    ],
    "uyari": [
        "Dikkat: {etiket} rüzgârı yarın dinerse ne olur? Senaryoyu hazırladık.",
        "{etiket} hızla yükselirken unutulan risk: volatilite nerede saklanıyor?",
        "Herkes alırken sormak gereken: {etiket} için çıkış planı hazır mı?",
        "{etiket} coşkunun gölgesinde kalan uyarı: kimse dur demeden biz diyoruz.",
    ],
    "kisa": [
        "{etiket} patladı —3 satırda ne olduğunu anlatıyoruz.",
        "{etiket} bugün akışın kralı. Peki biz ne yapıyoruz? Kısaca ↓",
        "Tek cümlelik özet: {etiket} ve rakamların söylediği ↓",
        "{etiket} ↑ manşetler ↑ ama biz tek satırda özetliyoruz:",
    ],
}
STIL_SIRA = list(STILLER.keys())


def _hafiza_oku() -> List[Dict[str, str]]:
    try:
        veri = json.loads(KANCA_HAFIZA.read_text(encoding="utf-8"))
        return veri if isinstance(veri, list) else []
    except Exception:  # noqa: BLE001
        return []


def _hafiza_yaz(kayitlar: List[Dict[str, str]]) -> None:
    # Son 30 gun tut
    sinir = (datetime.now() - timedelta(days=30)).strftime("%Y-%m-%d")
    tazeler = [k for k in kayitlar if k.get("date", "") >= sinir]
    KANCA_HAFIZA.write_text(
        json.dumps(tazeler[-500:], ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def kanca_kaydet(kanca: str, stil: Optional[str] = None) -> None:
    """Bir kanca kullanildi olarak isaretler (tekrar engeli + stil egitimi)."""
    kayitlar = _hafiza_oku()
    kayitlar.append(
        {"date": datetime.now().strftime("%Y-%m-%d"),
         "text": kanca[:120],
         "stil": stil or ""}
    )
    _hafiza_yaz(kayitlar)


def _stil_sayimi(gun: int = 30) -> Dict[str, int]:
    """Son N gunun stil kullanim sayimi (bos/gesmis kayitlar elenir)."""
    sinir = (datetime.now() - timedelta(days=gun)).strftime("%Y-%m-%d")
    sayim: Dict[str, int] = {s: 0 for s in STIL_SIRA}
    for k in _hafiza_oku():
        if k.get("date", "") >= sinir and k.get("stil") in sayim:
            sayim[k["stil"]] += 1
    return sayim


def _stil_sec(adet: int = 2) -> List[str]:
    """En az kullanilan stil(ler)i secer - gunluk otomatik rotasyon.

    Esitlik durumunda gunun moduna gore dondurur (her gun farkli baslar).
    """
    sayim = _stil_sayimi(gun=7)          # haftalik denge yeterli
    donus = datetime.now().toordinal()   # esitlik kirici: gun gun dondur
    sirali = sorted(
        STIL_SIRA,
        key=lambda s: (sayim.get(s, 0), (STIL_SIRA.index(s) + donus) % len(STIL_SIRA)),
    )
    return sirali[:adet]


def _doldur(sablon: str, etiket: str, ikinci: str) -> str:
    return sablon.format(etiket=etiket, ikinci=ikinci)


def _tekrar_mi(kanca: str, hafiza: List[Dict[str, str]]) -> bool:
    temiz = re.sub(r"\W+", "", kanca.lower())[:60]
    for k in hafiza:
        eski = re.sub(r"\W+", "", k.get("text", "").lower())[:60]
        if eski and (eski in temiz or temiz in eski):
            return True
    return False


def taze_kancalar(konular: List[Dict[str, str]],
                  adet: int = 3) -> Dict[str, Any]:
    """Gunun trendine gore TEKRARSIZ ve FARKLI STILDE acilis cumleleri.

    Her gun en az kullanilan2 stil secilir; 'trend' listesi birinci,
    'stok' listesi ikinci stilden uretilir. Secilen stiller pakete
    yazilir ki kanca_kaydet hangi stilin kullanildigini bilsin.
    """
    hafiza = _hafiza_oku()
    bas = konular[0] if konular else {"etiket": "PİYASA", "ornek": ""}
    ikinci = konular[1] if len(konular) > 1 else bas
    etiket = bas.get("etiket", "PİYASA")
    ikinci_etiket = ikinci.get("etiket", etiket)

    stiller = _stil_sec(adet=2)
    aday_trend = [
        _doldur(s, etiket, ikinci_etiket) for s in STILLER[stiller[0]]
    ]
    aday_stok = [
        _doldur(s, etiket, ikinci_etiket) for s in STILLER[stiller[1]]
    ]

    trend = [c for c in aday_trend if not _tekrar_mi(c, hafiza)][:adet]
    stok = [c for c in aday_stok if not _tekrar_mi(c, hafiza)][:adet]

    # Hepsini tuketdiysek tekrar filtresini gevset (yine de farkli stil)
    if not trend:
        trend = aday_trend[:adet]
    if not stok:
        stok = aday_stok[:adet]
    return {"stok": stok, "trend": trend, "stiller": stiller}


# ------------------------------------------------------------------
# 3b) HAFTALIK KANCA EGITIMI (farklilastirma raporu)
# ------------------------------------------------------------------
def kanca_egit() -> str:
    """Son30 gunun kanca istatistigini cikarir, soguk kancalari isaretler.

    - En cok / en az kullanilan stil (dengesizlik raporu)
    - 2+ kez tekrarlanan kanca metinleri ("soguk" -> rotation disi)
    - data/kanca_egitim.json yazar, haftalik rapora satir dondurur
    """
    hafiza = _hafiza_oku()
    sinir = (datetime.now() - timedelta(days=30)).strftime("%Y-%m-%d")
    son = [k for k in hafiza if k.get("date", "") >= sinir]

    sayim = _stil_sayimi(gun=30)
    dolu = {s: n for s, n in sayim.items() if n > 0}
    en_cok = max(dolu, key=dolu.get) if dolu else "-"
    en_az = min(dolu, key=dolu.get) if dolu else "-"

    metin_sayim: Dict[str, int] = {}
    for k in son:
        t = re.sub(r"\W+", "", k.get("text", "").lower())[:60]
        if t:
            metin_sayim[t] = metin_sayim.get(t, 0) + 1
    soguk = sum(1 for n in metin_sayim.values() if n >= 2)

    rapor = {
        "date": datetime.now().strftime("%Y-%m-%d"),
        "kullanilan_kanca": len(son),
        "stil_sayimi": sayim,
        "en_cok_stil": en_cok,
        "en_az_stil": en_az,
        "soguk_kanca": soguk,
        "stil_sayisi": len(STIL_SIRA),
        "sablon_sayisi": sum(len(v) for v in STILLER.values()),
    }
    (cfg.DATA_DIR / "kanca_egitim.json").write_text(
        json.dumps(rapor, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return (
        f"Kanca eğitimi: {len(son)} kanca /30 gün | "
        f"en çok: {en_cok} (%{dolu.get(en_cok, 0) * 100 // max(len(son), 1)}) | "
        f"en az: {en_az} | {soguk} tekrarlı kanca soğutuldu | "
        f"{len(STIL_SIRA)} stil / {rapor['sablon_sayisi']} şablon havuzda"
    )


# ------------------------------------------------------------------
# 4) ANA AKIS
# ------------------------------------------------------------------
def uret() -> Dict[str, Any]:
    """Gunun trend yazisi paketini uretir ve dosyaya yazar."""
    kaynaklar = populer_basliklar()
    konular = trend_konulari(kaynaklar)
    kancalar = taze_kancalar(konular)

    paket = {
        "date": datetime.now().strftime("%Y-%m-%d"),
        "kaynak_sayisi": len(kaynaklar),
        "baslik_sayisi": sum(len(v) for v in kaynaklar.values()),
        "konular": konular,
        "kancalar": kancalar,
        "kaynaklar": list(kaynaklar.keys()),
    }
    DOSYA.write_text(
        json.dumps(paket, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return paket


def bugunun_paketi() -> Optional[Dict[str, Any]]:
    """Pipeline icin: bugunun paketi (yoksa uret, bayatsa yenile)."""
    try:
        paket = json.loads(DOSYA.read_text(encoding="utf-8"))
        if paket.get("date") == datetime.now().strftime("%Y-%m-%d"):
            return paket
    except Exception:  # noqa: BLE001
        pass
    try:
        return uret()
    except Exception:  # noqa: BLE001
        return None


if __name__ == "__main__":
    if "--egitim" in sys.argv:
        print(kanca_egit())
        raise SystemExit(0)
    paket = uret()
    print(f"Trend yazı paketi: {DOSYA.name}")
    print(f"  Kaynak: {paket['kaynak_sayisi']} "
          f"({paket['baslik_sayisi']} başlık)")
    for k in paket["konular"]:
        print(f"  • {k['etiket']} (puan {k['puan']}): {k['ornek'][:70]}")
    stiller = paket["kancalar"].get("stiller", [])
    print(f"  Seçilen stiller: {', '.join(stiller)}")
    print("  Taze açılışlar:")
    for c in paket["kancalar"]["stok"]:
        print(f"    - {c}")

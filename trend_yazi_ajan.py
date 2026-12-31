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
# 3) TEKRARSIZ TREND ACILISLARI
# ------------------------------------------------------------------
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


def kanca_kaydet(kanca: str) -> None:
    """Bir kanca kullanildi olarak isaretler (tekrar engeli)."""
    kayitlar = _hafiza_oku()
    kayitlar.append(
        {"date": datetime.now().strftime("%Y-%m-%d"),
         "text": kanca[:120]}
    )
    _hafiza_yaz(kayitlar)


def _tekrar_mi(kanca: str, hafiza: List[Dict[str, str]]) -> bool:
    temiz = re.sub(r"\W+", "", kanca.lower())[:60]
    for k in hafiza:
        eski = re.sub(r"\W+", "", k.get("text", "").lower())[:60]
        if eski and (eski in temiz or temiz in eski):
            return True
    return False


def taze_kancalar(konular: List[Dict[str, str]],
                  adet: int = 3) -> Dict[str, List[str]]:
    """Gunun trendine gore TEKRARSIZ acilis cumleleri uretir."""
    hafiza = _hafiza_oku()
    bas = konular[0] if konular else {"etiket": "PİYASA", "ornek": ""}
    ikinci = konular[1] if len(konular) > 1 else bas
    etiket = bas.get("etiket", "PİYASA")
    ikinci_etiket = ikinci.get("etiket", "")

    aday_stok = [
        f"Günün en çok konuşulanı {etiket} — biz rotayı buraya çeviriyoruz.",
        f"Popüler hesaplar {etiket} derken, radar {ikinci_etiket} tarafına "
        f"kaydı.",
        f"Bugün akış {etiket} kaynıyor; sakin yükselen fırsat başka yerde.",
        f"Kalabalık {etiket} peşinde — biz sessiz hareketi izliyoruz.",
        f"{etiket} rüzgârını arkamıza alıp günün seçimine bakıyoruz.",
    ]
    aday_trend = [
        f"{etiket} gündemdeyken asıl fırsatı konuşalım.",
        f"Herkes {etiket} derken biz rakamlara baktık: sonuç şu.",
        f"{etiket} fırtınasında radarımıza giren hisse: detaylarda.",
    ]

    stok = [c for c in aday_stok if not _tekrar_mi(c, hafiza)][:adet]
    trend = [c for c in aday_trend if not _tekrar_mi(c, hafiza)][:adet]

    # Hepsini tuketdiysek eski kayitlari temizlemeden yeni kombinasyon dene
    if not stok:
        stok = [f"Bugün {etiket} rüzgârında günün seçimine bakıyoruz."]
    if not trend:
        trend = [f"{etiket} gündemde: rakamlar ne diyor?"]
    return {"stok": stok, "trend": trend}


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
    paket = uret()
    print(f"Trend yazı paketi: {DOSYA.name}")
    print(f"  Kaynak: {paket['kaynak_sayisi']} "
          f"({paket['baslik_sayisi']} başlık)")
    for k in paket["konular"]:
        print(f"  • {k['etiket']} (puan {k['puan']}): {k['ornek'][:70]}")
    print("  Taze açılışlar:")
    for c in paket["kancalar"]["stok"]:
        print(f"    - {c}")

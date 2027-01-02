"""
Populer Finans Icerik Ajani - GUNUN POPULER TWEET/ICERIK BILDIRIMI (Turkce)

KULLANICI ISTERI: "Populer tweetleri Turkceye cevir ve oyle tek bildirim
halinde ilet, Turkce karakterler ile."

NE YAPAR (her gun, anahtarsiz, ucretsiz)?
-----------------------------------------
1. POPULER ICERIK TARAMASI (calisan RSS kaynaklari):
   - Yahoo Finance, CNBC, MarketWatch, Investing, SeekingAlpha
2. Icerikleri FINANS kategorisine gore puanlar, en populer 3'unu secer
3. 30 GUNDE TEKRAR YOK (populer_hafiza.json)
4. SECILEN BASLIKLARI Google Translate (gtx, anahtarsiz) ile TURKCEYE
   cevirir; ceviriler onbellekte tutulur (populer_ceviri.json)
5. TEK BILDIRIM: Turkce basliklar + gunun kanca stiliyle hazir tweet acisi
   (trend_yazi_ajan STILLER havuzundan, tekrarsiz)

ZAMAN: canli.yml her saat calisir; bu script SADECE saat 15'te gonderir
   (15:17 - ABD acilisindan hemen once, gundem taze)

KULLANIM:
    python populer_tweet_bildirimi.py          # saat kapaliysa atlar
    python populer_tweet_bildirimi.py --test   # kapagi yok say, hemen gonder
"""

from __future__ import annotations

import json
import re
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional
from urllib.parse import quote
from urllib.request import Request, urlopen
import xml.etree.ElementTree as ET

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent))

import config as cfg

DOSYA = cfg.DATA_DIR / "populer_icerik.json"
HAFIZA = cfg.DATA_DIR / "populer_hafiza.json"
CEVIRI = cfg.DATA_DIR / "populer_ceviri.json"
GONDERIM_SAATI = 15   # 15:17 (canli.yml :17'de calisir)

# Test edilmis, calisan ucretsiz RSS kaynaklari
RSS_KAYNAKLARI = [
    ("Yahoo Finance",
     "https://feeds.finance.yahoo.com/rss/2.0/headline"
     "?s=^GSPC&region=US&lang=en-US"),
    ("CNBC",
     "https://www.cnbc.com/id/100003114/device/rss/rss.html"),
    ("MarketWatch",
     "https://feeds.content.dowjones.io/public/rss/mw_topstories"),
    ("Investing",
     "https://www.investing.com/rss/news_25.rss"),
    ("Investing-ETF",
     "https://www.investing.com/rss/news_301.rss"),
    ("SeekingAlpha",
     "https://seekingalpha.com/market_currents.xml"),
]

# Finansal ilgi kategorileri (trend_yazi_ajan ile ayni anahtar)
try:
    from trend_yazi_ajan import (  # type: ignore
        KELIMELER, KATEGORI_TR, _stil_sec, STILLER, _doldur,
    )
except Exception:  # noqa: BLE001
    KELIMELER, KATEGORI_TR = {}, {}
    _stil_sec = None
    STILLER = {}
    _doldur = lambda s, a, b: s  # noqa: E731


# ------------------------------------------------------------------
# 1) TARAMA
# ------------------------------------------------------------------
def _get(url: str, timeout: int = 12) -> bytes:
    req = Request(url, headers={"User-Agent": "Mozilla/5.0 (populer-finans)"})
    with urlopen(req, timeout=timeout) as resp:
        return resp.read()


def _rss_detay(ad: str, url: str, limit: int = 12) -> List[Dict[str, Any]]:
    """RSS basliklari + linkleri (siralama: en taze/en ustte)."""
    urunler: List[Dict[str, Any]] = []
    try:
        kok = ET.fromstring(_get(url))
        for i, item in enumerate(list(kok.iter("item"))[:limit]):
            bas = (item.findtext("title") or "").strip()
            link = (item.findtext("link") or "").strip()
            if not bas:
                continue
            urunler.append({
                "kaynak": ad,
                "baslik": re.sub(r"\s+", " ", bas)[:200],
                "puan": max(1, 50 - i * 3),   # ustteki haber daha taze
                "url": link,
            })
    except Exception:  # noqa: BLE001
        pass
    return urunler


def tara() -> List[Dict[str, Any]]:
    tum: List[Dict[str, Any]] = []
    for ad, url in RSS_KAYNAKLARI:
        tum.extend(_rss_detay(ad, url))
    return tum


# ------------------------------------------------------------------
# 2) KATEGORI + POPULERLIK PUANLAMA (30 gun tekrar yok)
# ------------------------------------------------------------------
def kategori_bul(baslik: str) -> str:
    low = baslik.lower()
    for kat, kelimeler in KELIMELER.items():
        if any(k in low for k in kelimeler):
            return KATEGORI_TR.get(kat, kat.upper())
    return "PİYASA"


def _hafiza_oku() -> List[Dict[str, str]]:
    try:
        veri = json.loads(HAFIZA.read_text(encoding="utf-8"))
        return veri if isinstance(veri, list) else []
    except Exception:  # noqa: BLE001
        return []


def _temizle(metin: str) -> str:
    return re.sub(r"\W+", "", metin.lower())[:60]


def puanla(urunler: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    hafiza = _hafiza_oku()
    gorulen = set()
    for u in urunler:
        temiz = _temizle(u["baslik"])
        u["kategori"] = kategori_bul(u["baslik"])
        # finans kategorisi bonusu + tazelik puani
        u["toplam"] = u["puan"] + (25 if u["kategori"] != "PİYASA" else 0)
        u["_temiz"] = temiz
        if temiz in gorulen or _tekrar_mi(temiz, hafiza):
            u["_ele"] = True
        gorulen.add(temiz)
    return sorted([u for u in urunler if not u.get("_ele")],
                  key=lambda x: -x["toplam"])


def _tekrar_mi(temiz: str, hafiza: List[Dict[str, str]]) -> bool:
    for k in hafiza:
        eski = k.get("hash", "")
        if eski and (eski in temiz or temiz in eski):
            return True
    return False


def hafiza_yaz(urunler: List[Dict[str, Any]]) -> None:
    kayitlar = _hafiza_oku()
    bugun = datetime.now().strftime("%Y-%m-%d")
    for u in urunler:
        kayitlar.append({"date": bugun, "hash": u["_temiz"],
                         "baslik": u["baslik"][:80]})
    sinir = (datetime.now() - timedelta(days=30)).strftime("%Y-%m-%d")
    tazeler = [k for k in kayitlar if k.get("date", "") >= sinir]
    HAFIZA.write_text(json.dumps(tazeler[-300:], ensure_ascii=False, indent=2),
                      encoding="utf-8")


# ------------------------------------------------------------------
# 3) TURKCEYE CEVIRI (Google gtx - anahtarsiz) + onbellek
# ------------------------------------------------------------------
def _ceviri_oku() -> Dict[str, str]:
    try:
        veri = json.loads(CEVIRI.read_text(encoding="utf-8"))
        return veri if isinstance(veri, dict) else {}
    except Exception:  # noqa: BLE001
        return {}


def turkceye_cevir(metin: str) -> str:
    """EN -> TR cevirisi. Anahtarsiz Google gtx; onbellek ile tekrar yok."""
    anahtar = metin.strip()
    if not anahtar:
        return ""
    onbellek = _ceviri_oku()
    if anahtar in onbellek:
        return onbellek[anahtar]
    try:
        url = (
            "https://translate.googleapis.com/translate_a/single"
            "?client=gtx&sl=en&tl=tr&dt=t&q=" + quote(anahtar[:400])
        )
        ham = _get(url, timeout=12)
        veri = json.loads(ham.decode("utf-8"))
        sonuc = "".join(s[0] for s in veri[0] if s and s[0]).strip()
        if sonuc:
            onbellek[anahtar] = sonuc
            if len(onbellek) > 400:
                onbellek = dict(list(onbellek.items())[-400:])
            CEVIRI.write_text(
                json.dumps(onbellek, ensure_ascii=False, indent=1),
                encoding="utf-8",
            )
            time.sleep(0.25)
            return sonuc
    except Exception:  # noqa: BLE001
        pass
    return ""   # ceviri basarisizsa ham baslik kullanilir


# ------------------------------------------------------------------
# 4) TEK BILDIRIM (Turkce) + hazir tweet acisi
# ------------------------------------------------------------------
def hazir_tweet(secilen: List[Dict[str, Any]]) -> str:
    """Gunun en az kullanilan kanca stiliyla Turkce tweet acisi."""
    ilk = secilen[0]
    kategori = ilk["kategori"]
    stil = None
    if _stil_sec:
        try:
            stiller = _stil_sec(adet=1)
            stil = stiller[0] if stiller else None
        except Exception:  # noqa: BLE001
            stil = None
    sablonlar = STILLER.get(stil or "veri") or STILLER.get("veri") or [
        "{etiket} gündeminde rakamlar ne diyor? Kısaca ↓"
    ]
    aci = _doldur(sablonlar[0], kategori, kategori)

    hashtag = "#" + re.sub(r"\W+", "", kategori.split()[0]).upper()
    satirlar = [
        f"🔥 GÜNÜN EN ÇOK KONUŞULANI:",
        f"“{ilk['baslik_tr'] or ilk['baslik']}”",
        "",
        aci,
        "",
        f"#Borsa #Yatirim {hashtag}",
    ]
    return "\n".join(satirlar)


def uret(adet: int = 3) -> Optional[Dict[str, Any]]:
    tum = tara()
    if not tum:
        return None
    sirali = puanla(tum)
    secilen = sirali[:adet]
    if not secilen:
        return None

    # Secilenleri Turkceye cevir (tek tek, onbellekli)
    for u in secilen:
        u["baslik_tr"] = turkceye_cevir(u["baslik"])

    paket = {
        "date": datetime.now().strftime("%Y-%m-%d"),
        "kaynak_sayisi": len({u["kaynak"] for u in tum}),
        "icerik_sayisi": len(tum),
        "secilen": [
            {k: u[k] for k in ("kaynak", "baslik", "baslik_tr", "puan",
                               "kategori", "url")}
            for u in secilen
        ],
        "hazir_tweet": hazir_tweet(secilen),
    }
    DOSYA.write_text(json.dumps(paket, ensure_ascii=False, indent=2),
                     encoding="utf-8")
    hafiza_yaz(secilen)
    return paket


def gonder(paket: Dict[str, Any]) -> bool:
    from advanced.telefon_bildirim import send_push

    satirlar = []
    for i, u in enumerate(paket["secilen"], 1):
        baslik_tr = u.get("baslik_tr") or u["baslik"]
        satirlar.append(
            f"{i}) [{u['kaynak']} · {u['kategori']}]\n   {baslik_tr}"
        )
    govde = (
        "GÜNÜN POPÜLER FİNAS İÇERİKLERİ (Türkçe)\n"
        + "\n".join(satirlar)
        + "\n\n--- HAZIR TWEET ---\n"
        + paket["hazir_tweet"]
    )
    if len(govde.encode("utf-8")) > 3800:
        govde = govde[:3800]
    return send_push(
        f"🔥 GÜNÜN POPÜLER FİNASİ · {datetime.now().strftime('%H:%M')}",
        govde,
        tags="fire",
        priority=4,
    )


def main() -> int:
    test = "--test" in sys.argv
    if not test and datetime.now().hour != GONDERIM_SAATI:
        print(f"Saat kapali (sadece {GONDERIM_SAATI}:00'da gonderilir).")
        return 0
    paket = uret()
    if not paket:
        print("Populer icerik bulunamadi - gonderim yok.")
        return 1
    print(f"Kaynak: {paket['kaynak_sayisi']} | "
          f"icerik: {paket['icerik_sayisi']} | secilen: "
          f"{len(paket['secilen'])}")
    for u in paket["secilen"]:
        tr = u.get("baslik_tr") or ""
        print(f"  • [{u['kaynak']}] {(tr or u['baslik'])[:75]}")
    ok = gonder(paket)
    print(f"Bildirim: {'gönderildi ✓' if ok else 'BAŞARISIZ'}")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())

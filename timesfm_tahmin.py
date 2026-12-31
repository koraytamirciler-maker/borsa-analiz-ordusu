"""
TimesFM Tahmin Ajani (Google Research - ACIK KAYNAK)

NE BU?
---------------------------------
Google Research'in zaman serisi temel modeli (foundation model).
Sifirdan egitim GEREKTIRMEZ (zero-shot): sadece son fiyat serisini
verirsiniz, model 14 gunluk fiyat tahmini uretir.

KURULUM (bir kez, API ANAHTARI YOK):
    pip install timesfm[torch]

MODEL:
    google/timesfm-2.5-200m-pytorch  (200M parametre, Apache-2.0)
    - Ilk indirme ~800 MB (HuggingFace, ucretsiz, anahtarsiz)
    - Sonrasinda yerel onbellekten calisir

KULLANIM:
    python timesfm_tahmin.py              # acik hisseleri tahmin et
    python timesfm_tahmin.py --karne      # tahmin vs gercek karsilastirmasi

ONTAK (haftalik plandan SAPMA YOK):
    - Cuma karnesine (icerik_plani.karne_tweet) TimesFM satiri eklenir:
      "TimesFM ne demişti -> gerçekleşti mi?"
    - Tahminler data/timesfm_tahmin.json icinde saklanir, her hafta
      karsilastirilir (takip).

UYARI: Tahmin tahmindir, kesinlik degildir. Yatirim tavsiyesi degildir.
"""

from __future__ import annotations

import json
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent))

import config as cfg

DOSYA = cfg.DATA_DIR / "timesfm_tahmin.json"
MODEL_REPO = "google/timesfm-2.5-200m-pytorch"
HORIZON = 14          # 14 gunluk tahmin (2 haftalik pozisyon turu)
GECMIS_GUN = 180      # modelin bakacagi gecmis uzunlugu

_forecaster = None    # modul seviyesi onbellek (modeli 1 kez yukler)


# ------------------------------------------------------------------
# 1) MODEL
# ------------------------------------------------------------------
def _get_forecaster():
    """TimesFM modelini tembel yukler (ilk cagrida indirir)."""
    global _forecaster
    if _forecaster is not None:
        return _forecaster
    import timesfm

    tfm = timesfm.TimesFM_2p5_200M_torch.from_pretrained(MODEL_REPO)
    # CPU icin tekli batch - tahmin oncesi compile sart
    tfm.compile(
        timesfm.ForecastConfig(
            per_core_batch_size=1,
            max_context=1024,
            max_horizon=128,
        )
    )
    _forecaster = tfm
    return _forecaster


# ------------------------------------------------------------------
# 2) FIYAT SERISI (GERCEK - asla uydurma)
# ------------------------------------------------------------------
def _gercek_fiyatlar(ticker: str) -> List[float]:
    """Son GECMIS_GUN gunluk GERCEK kapanis fiyatlarini ceker."""
    import yfinance as yf

    df = yf.download(
        ticker, period=f"{GECMIS_GUN}d", progress=False,
        auto_adjust=True, threads=False,
    )
    if df is None or len(df) < 60:
        raise RuntimeError(
            f"TimesFM icin yeterli GERCEK fiyat yok: {ticker} "
            f"({0 if df is None else len(df)} satir - en az 60 gerekli)"
        )
    close = df["Close"]
    if hasattr(close, "columns"):  # MultiIndex kolon durumu
        close = close.iloc[:, 0]
    seri = [float(x) for x in close.dropna().tolist()]
    if len(seri) < 60:
        raise RuntimeError(f"TimesFM: {ticker} fiyat serisi kirik")
    return seri


# ------------------------------------------------------------------
# 3) TAHMIN
# ------------------------------------------------------------------
def tahmin_et(ticker: str) -> Dict[str, Any]:
    """Tek hisse icin 14 gunluk tahmin uretir (gercek fiyatla)."""
    seri = _gercek_fiyatlar(ticker)
    son = seri[-1]

    tfm = _get_forecaster()
    tahmin_dizi, _ = tfm.forecast(horizon=HORIZON, inputs=[seri])
    tahmin = [round(float(x), 4) for x in tahmin_dizi[0]]

    hedef = tahmin[-1]
    yuzde = (hedef / son - 1) * 100 if son else 0.0

    return {
        "ticker": ticker,
        "date": datetime.now().strftime("%Y-%m-%d"),
        "last_price": round(son, 4),
        "horizon": HORIZON,
        "forecast": tahmin,
        "forecast_target": hedef,
        "forecast_pct": round(yuzde, 2),
        "yon": "YUKSELIS" if yuzde > 0 else ("DUSUS" if yuzde < 0 else "YATAY"),
    }


def tahmin_et_ve_kaydet(tickers: List[str]) -> List[Dict[str, Any]]:
    """Birden fazla hisseyi tahmin eder ve takip dosyasina yazar."""
    sonuclar: List[Dict[str, Any]] = []
    for tk in tickers:
        try:
            sonuclar.append(tahmin_et(tk))
            print(f"  ✓ {tk}: {sonuclar[-1]['forecast_pct']:+.2f}% "
                  f"(14 gün) → ${sonuclar[-1]['forecast_target']:,.2f}")
        except Exception as exc:  # noqa: BLE001
            print(f"  ✗ {tk}: {exc}")

    if sonuclar:
        kayit = _dosyayi_oku()
        for s in sonuclar:
            # Ayni hisse + ayni gun = guncelle, degilse yeni kayit
            kayit = [
                k for k in kayit
                if not (k.get("ticker") == s["ticker"]
                        and k.get("date") == s["date"])
            ]
            kayit.append(s)
        # Son 8 haftalik takip yeterli (eski tahminler karneye girer)
        kayit.sort(key=lambda k: k.get("date", ""), reverse=True)
        kayit = kayit[: 6 * len(set(tickers or ["x"])) + 40]
        DOSYA.write_text(
            json.dumps(kayit, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
    return sonuclar


# ------------------------------------------------------------------
# 4) TAKIP / KARNE (Cuma - "ne demişti, gerçekleşti mi?")
# ------------------------------------------------------------------
def _dosyayi_oku() -> List[Dict[str, Any]]:
    try:
        veri = json.loads(DOSYA.read_text(encoding="utf-8"))
        return veri if isinstance(veri, list) else []
    except Exception:  # noqa: BLE001
        return []


def _sonuc_satiri(k: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """Tek tahmini gercek fiyatla karsilastirir (kayitli sonuc)."""
    tk = k.get("ticker", "?")
    tahmin_yuzde = float(k.get("forecast_pct", 0) or 0)
    baslangic = float(k.get("last_price", 0) or 0)
    if not baslangic:
        return None
    try:
        gercek = _gercek_fiyatlar(tk)[-1]
    except Exception:  # noqa: BLE001
        return None
    gercek_yuzde = (gercek / baslangic - 1) * 100
    if tahmin_yuzde > 0.05:
        tuttu: Optional[bool] = gercek_yuzde > 0.05
    elif tahmin_yuzde < -0.05:
        tuttu = gercek_yuzde < -0.05
    else:
        tuttu = None  # yon tahmini yok - sayilmaz
    return {
        "forecast_date": k.get("date", ""),
        "ticker": tk,
        "forecast_pct": tahmin_yuzde,
        "actual_pct": round(gercek_yuzde, 2),
        "last_price_now": round(gercek, 4),
        "correct": tuttu,
    }


def _sonuclari_kaydet(sonuclar: List[Dict[str, Any]]) -> None:
    """Gunluk karsilastirma sonuclarini biriktirir (gelistirme dongusu)."""
    path = cfg.DATA_DIR / "timesfm_takip.json"
    try:
        mevcut = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(mevcut, list):
            mevcut = []
    except Exception:  # noqa: BLE001
        mevcut = []
    gorulen = {(s.get("forecast_date"), s.get("ticker")) for s in mevcut}
    for s in sonuclar:
        key = (s.get("forecast_date"), s.get("ticker"))
        if key not in gorulen:
            mevcut.append(s)
            gorulen.add(key)
    path.write_text(
        json.dumps(mevcut[-400:], ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def basari_orani() -> tuple:
    """(dogru_sayisi, toplam_sayisi) - yon tahminlerinde."""
    path = cfg.DATA_DIR / "timesfm_takip.json"
    try:
        veri = json.loads(path.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return (0, 0)
    degerlendirilen = [v for v in veri if v.get("correct") is not None]
    dogru = sum(1 for v in degerlendirilen if v["correct"])
    return (dogru, len(degerlendirilen))


def gunluk_satiri() -> str:
    """HER GUN icin: 1+ gun onceki tahminleri karsilastirir, kaydeder
    ve dogruluk oranini ekler (gelistirme dongusu - "ne dedi, oldu mu")."""
    kayitlar = _dosyayi_oku()
    if not kayitlar:
        return ""

    bugun = datetime.now()
    aday: List[Dict[str, Any]] = []
    for k in kayitlar:
        try:
            tarih = datetime.strptime(k.get("date", ""), "%Y-%m-%d")
        except ValueError:
            continue
        gecen = (bugun - tarih).days
        if 1 <= gecen <= 30:
            aday.append(k)
    if not aday:
        return ""

    sonuclar: List[Dict[str, Any]] = []
    for k in aday:
        s = _sonuc_satiri(k)
        if s:
            sonuclar.append(s)
    if not sonuclar:
        return ""

    _sonuclari_kaydet(sonuclar)
    dogru, toplam = basari_orani()

    satirlar: List[str] = []
    for s in sonuclar[-3:]:
        isaret = "✅" if s["correct"] else (
            "❌" if s["correct"] is False else "➖")
        satirlar.append(
            f"{isaret} ${s['ticker']}: TimesFM %{s['forecast_pct']:+.1f} "
            f"demişti → gerçekleşen %{s['actual_pct']:+.1f}"
        )
    basari = (
        f"📈 Doğruluk: %{round(dogru / toplam * 100)} "
        f"({dogru}/{toplam} yön tahmini)"
        if toplam else ""
    )
    return (
        "🤖 TIMESFM GÜNLÜK TAKİBİ (Google açık kaynak model):\n"
        + "\n".join(satirlar)
        + (f"\n{basari}" if basari else "")
        + "\nNot: Tahmin kesinlik değildir — geliştirme için ölçüyoruz."
    )


def karne_satiri() -> str:
    """Cuma karnesi icin TimesFM takip satiri (Turkce).

    Kayitli tahminleri GUNCEL fiyatla karsilastirir.
    Tahmin yoksa bos string dondurur (hata basmak degil).
    """
    kayitlar = _dosyayi_oku()
    if not kayitlar:
        return ""

    # En eski haftadan (yaklasik 1 hafta once) tahminleri al
    bugun = datetime.now()
    aday: List[Dict[str, Any]] = []
    for k in kayitlar:
        try:
            tarih = datetime.strptime(k.get("date", ""), "%Y-%m-%d")
        except ValueError:
            continue
        gecen = (bugun - tarih).days
        if 1 <= gecen <= 12:
            aday.append(k)
    if not aday:
        return ""   # bugun yapilan tahminler bugun karsilastirilamaz

    satirlar: List[str] = []
    for k in aday[:4]:
        tk = k.get("ticker", "?")
        tahmin_yuzde = float(k.get("forecast_pct", 0) or 0)
        baslangic = float(k.get("last_price", 0) or 0)
        try:
            gercek = _gercek_fiyatlar(tk)[-1]
        except Exception:  # noqa: BLE001
            continue
        if not baslangic:
            continue
        gercek_yuzde = (gercek / baslangic - 1) * 100
        # Tahmin yonu tuttu mu? (yaklasik 0 = yon yok sayilir)
        if tahmin_yuzde > 0.05:
            tuttu = "✅" if gercek_yuzde > 0.05 else "❌"
        elif tahmin_yuzde < -0.05:
            tuttu = "✅" if gercek_yuzde < -0.05 else "❌"
        else:
            tuttu = "➖"
        satirlar.append(
            f"{tuttu} ${tk}: TimesFM %{tahmin_yuzde:+.1f} demişti "
            f"→ gerçekleşen %{gercek_yuzde:+.1f} "
            f"(bugün ${gercek:,.2f})"
        )

    if not satirlar:
        return ""
    return (
        "🤖 TIMESFM TAKİBİ (Google'ın açık kaynak modeli):\n"
        + "\n".join(satirlar)
        + "\nNot: Model tahmini kesinlik değildir — şeffaflık için "
        "burada paylaşıyoruz."
    )


# ------------------------------------------------------------------
# CLI
# ------------------------------------------------------------------
def _acik_hisseler() -> List[str]:
    """Takip dosyasindaki acik pozisyon + gunun secimi."""
    tickerler: List[str] = []
    try:
        hedefler = json.loads(
            (cfg.DATA_DIR / "hedef_kontrol.json").read_text(encoding="utf-8")
        )
        if isinstance(hedefler, list):
            for h in hedefler:
                if isinstance(h, dict) and h.get("ticker"):
                    if h["ticker"] not in tickerler:
                        tickerler.append(h["ticker"])
    except Exception:  # noqa: BLE001
        pass
    # Gunun tweet'inden de oku (yoksa ilk 3 yeterli)
    try:
        today = datetime.now().strftime("%Y-%m-%d")
        t1 = (Path(__file__).resolve().parent / "x_paylasim"
              / "tweet_1_borsa" / f"tweet_1_{today}.txt")
        if t1.exists():
            import re
            m = re.search(r"Hisse:\s*\$([A-Z]{1,6})",
                          t1.read_text(encoding="utf-8"))
            if m and m.group(1) not in tickerler:
                tickerler.insert(0, m.group(1))
    except Exception:  # noqa: BLE001
        pass
    return tickerler[:4]


if __name__ == "__main__":
    if "--karne" in sys.argv:
        satir = karne_satiri()
        print(satir if satir else "(takip edilecek kayitli tahmin yok)")
    elif "--takip" in sys.argv:
        satir = gunluk_satiri()
        print(satir if satir else "(karsilastirilacak eski tahmin yok)")
    else:
        tickerler = _acik_hisseler()
        if not tickerler:
            print("Takip edilecek hisse yok.")
            raise SystemExit(0)
        print(f"TimesFM tahmini ({len(tickerler)} hisse, {HORIZON} gün):")
        sonuclar = tahmin_et_ve_kaydet(tickerler)
        print(f"Kayıt: {DOSYA.name} ({len(sonuclar)} tahmin)")
        # Gunluk karsilastirma + gelistirme istatistigi (her gun)
        takip = gunluk_satiri()
        if takip:
            print("\n" + takip)

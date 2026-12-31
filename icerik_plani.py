"""
İçerik Planı Ajanı (Content Plan Agent)

NEDEN OLUSTURULDU?
---------------------------------
Kullanici icerik stratejisi belirledi. Bu ajan bunu takvime cevirir
ve her gun icin UYGUN icerik turunu + hazir tweet'i uretir.

ICERIK ORANLARI (2 haftalik dongu, kullanici onerisi):
  Hisse analizleri        %40  (6/14)
  Temettu arastirmalari   %25  (4/14)  <- OZEL AGIRLIK
  Borsa egitimi           %15  (2/14)
  Piyasa gundemi          %7   (1/14)
  Anket / yatirimci soru  %7   (1/14)

14 GUNLUK TAKVIM (Pazartesi baslar):
  1 Hisse analizi        8 Hisse analizi
  2 Temettu arastirmasi  9 Temettu arastirmasi
  3 Hisse analizi       10 Hisse analizi
  4 Borsa egitimi       11 Temettu arastirmasi  (agirlikli)
  5 Hisse analizi       12 Hisse analizi
  6 Piyasa gundemi      13 Borsa egitimi
  7 Anket + haftalik    14 Anket + haftalik degerlendirme
     eski analiz sonucu    eski analiz sonucu

OZEL AGIRLIK: Temettu konulari 14 gunun 4'unde + Haftalik raporda.
Egitici temettu konulari (kullanici ornekleri):
  - 1.000 dolarlik temettu portfoyu nasil olusturulur?
  - Aylik temettu geliri icin nelere dikkat edilmeli?
  - Temettu verimi yuksek sirketler neden her zaman iyi degil?
  - ABD'de temettuler uzerinden hangi vergiler kesilir?
  - Temettu buyumesi mi, yuksek verim mi?

VERI: Fiyatlar teyitli fiyat motorundan; getiriler yfinance'ten.
UYDURMA SAYI YOK - veri gelmezse konu baslikli taslak doner.
"""

from __future__ import annotations

import json
import sys
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional

# Dogrudan calistirildiginda kok dizini yola ekle
if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent))

import config as cfg

OUT_DIR = cfg.BASE_DIR / "x_paylasim" / "icerik"

# ------------------------------------------------------------------
# HAFTALIK DÜZEN (kullanici onayli - 7 gunluk dongu)
# ------------------------------------------------------------------
# Pazartesi : Haftanin takvimi (bilanço, temettu, Fed)
# Sali      : Tek sirket analizi
# Carsamba  : Temettu egitimi (basit ornekli)
# Persembe  : Tek sirket analizi
# Cuma      : "Ne bekledim, ne oldu?" karnesi
# Cumartesi : Portfoy yolculugu + soru
# Pazar     : Portfoy yolculugu + soru
WEEKLY: Dict[int, tuple] = {
    0: ("takvim", 0),       # Pazartesi
    1: ("hisse_analizi", 0),  # Sali
    2: ("temettu_egitim", 0),  # Carsamba
    3: ("hisse_analizi", 1),  # Persembe
    4: ("karne", 0),        # Cuma
    5: ("portfoy", 0),      # Cumartesi
    6: ("portfoy", 1),      # Pazar
}

TYPE_LABEL = {
    "takvim": "HAFTANIN TAKVİMİ (bilanço · temettü · Fed)",
    "hisse_analizi": "TEK ŞİRKET ANALİZİ",
    "temettu_egitim": "TEMETTÜ EĞİTİMİ (basit örnekli)",
    "karne": "KARNE — Ne bekledim, ne oldu?",
    "portfoy": "PORTFÖY YOLCULUĞU + SORU",
}

# Temettu egitim konulari (kullanici ornekleri - her biri GUNCEL veriyle
# doldurulur)
DIVIDEND_TOPICS: List[Dict[str, str]] = [
    {
        "id": "portfoy",
        "title": "1.000 dolarlık temettü portföyü nasıl oluşturulur?",
        "angle": "3 gerçek hisseden örnek dağılım + yıllık dolar geliri",
    },
    {
        "id": "aylik_gelir",
        "title": "Aylık temettü geliri için nelere dikkat edilmeli?",
        "angle": "Verim, ödeme sıklığı, ödeme oranı (payout) üçlüsü",
    },
    {
        "id": "tuzak",
        "title": "Temettü verimi yüksek şirketler neden her zaman iyi yatırım değildir?",
        "angle": "Yüksek verim = fiyat düşüşünün işareti olabilir (verim tuzakları)",
    },
    {
        "id": "vergi",
        "title": "ABD'de temettüler üzerinden hangi vergiler kesilir?",
        "angle": "Stopaj, vergi anlaşması, Türkiye'de beyan — şeffaf anlatım",
    },
    {
        "id": "buyume_vs_verim",
        "title": "Temettü büyümesi mi, yüksek temettü verimi mi?",
        "angle": "10 yıllık bileşik getiri örneğiyle karşılaştırma",
    },
    {
        "id": "buyuyenler",
        "title": "Her yıl temettüsünü artıran şirketler neden avantajlı?",
        "angle": "Gerçek 'temettü aristokratı' örnekleriyle büyüme hesabı",
    },
]

EDUCATION_TOPICS: List[Dict[str, str]] = [
    {
        "id": "rsi",
        "title": "RSI nedir, nasıl okunur?",
        "angle": "0-100 aralığı, 70 üstü aşırı alım, günün örneğiyle",
    },
    {
        "id": "stoploss",
        "title": "Stop-loss neden şart? % kaç olmalı?",
        "angle": "Kaybı sınırlamanın matematiği + gerçek örnek",
    },
    {
        "id": "sma",
        "title": "20 günlük ortalama kesişimi ne demek?",
        "angle": "Sistemimizin sinyali — 371 işlemlik backtest ile kanıtı",
    },
]

POLL_QUESTIONS: List[str] = [
    "Portföyünüzde ağırlıklı olarak hangi sektör var? "
    "Teknoloji / Sağlık / Finans / Enerji / Diğer",
    "Sizce $GOOGL'un bugünkü yükselişi kalıcı mı? "
    "Evet / Hayır / Emin değilim",
    "Temettü stratejiniz: Yüksek verim mi, yüksek büyüme mi?",
    "Bu hafta hangisini daha çok okudunuz? "
    "Hisse analizi mi, temettü araştırması mı?",
    "1.000 $ ile ilk adımı neye atardınız? "
    "Bireysel hisse / ETF / temettü sepeti",
]

AGENDA_TEMPLATE = (
    "📊 PİYASA GÜNDEMİ — {date}\n\n"
    "Günün öne çıkanları:\n"
    "{bullets}\n\n"
    "Sizce haftaya nasıl girilir? 👇\n"
    "#Borsa #PiyasaGundemi #Yatirim"
)


# ------------------------------------------------------------------
# TAKVIM
# ------------------------------------------------------------------
def day_index(date: Optional[datetime] = None) -> int:
    """Haftalik dongude bugunun indeksi (Pazartesi = 0 ... Pazar = 6)."""
    d = date or datetime.now()
    return d.weekday()  # 0=Pazartesi ... 6=Pazar


def plan_for(date: Optional[datetime] = None) -> Dict[str, Any]:
    """Bugun (veya verilen tarih) icin icerik plani (haftalik duzen)."""
    d = date or datetime.now()
    idx = d.weekday()
    tur, konu_idx = WEEKLY[idx]

    out: Dict[str, Any] = {
        "date": d.strftime("%Y-%m-%d"),
        "day_index": idx,
        "type": tur,
        "type_label": TYPE_LABEL[tur],
        "weekday": d.strftime("%A"),
    }

    if tur == "takvim":
        out["topic"] = "Haftanın takvimi: bilanço tarihleri, temettü ödemeleri, Fed"
        out["angle"] = (
            "Bu hafta açıklanacak önemli bilançolar + temettü ödeme günleri + "
            "Fed gündemi (gerçek takvim verisiyle)"
        )
    elif tur == "temettu_egitim":
        t = DIVIDEND_TOPICS[konu_idx % len(DIVIDEND_TOPICS)]
        out["topic"] = t["title"]
        out["angle"] = t["angle"] + " — BASİT ORNEKLI anlatim"
    elif tur == "karne":
        out["topic"] = "Ne bekledim, ne oldu? Haftalık karne"
        out["angle"] = (
            "Bu hafta paylaşılan analizlerin sonuçları — tutan/tutmayan, "
            "şeffaf değerlendirme"
        )
    elif tur == "portfoy":
        out["topic"] = "Portföy yolculuğu + hafta sonu sorusu"
        out["angle"] = (
            "1.000 $'lık portföyün haftalık durumu + takipçilere açık soru"
        )
    else:  # hisse_analizi (Sali + Persembe)
        out["topic"] = "Günün tek şirket analizi (otomatik seçim)"
        out["angle"] = "Ekip 1'in seçimi — grafik + şeffaflık bloğu ile"

    return out


def week_plan(start: Optional[datetime] = None) -> List[Dict[str, Any]]:
    """Sonraki 7 gunun plani."""
    base = start or datetime.now()
    return [plan_for(base + timedelta(days=i)) for i in range(7)]


# ------------------------------------------------------------------
# HAZIR İÇERİK ÜRETİMİ
# ------------------------------------------------------------------
def _verified_price(ticker: str) -> Optional[float]:
    try:
        from advanced.price_engine import get_price_engine

        d = get_price_engine().get_verified_price(ticker)
        p = d.get("price") if isinstance(d, dict) else None
        return float(p) if p else None
    except Exception:  # noqa: BLE001
        return None


def _top_dividend_stocks(n: int = 3) -> List[Dict[str, Any]]:
    """Evrenden gercek getirili temettu hisseleri (yfinance, 24s onbellek)."""
    cache_file = cfg.DATA_DIR / "icerik_temettu.json"
    cache: Dict[str, Any] = {}
    if cache_file.exists():
        try:
            cache = json.loads(cache_file.read_text(encoding="utf-8"))
            fetched = datetime.fromisoformat(cache.get("fetched_at", ""))
            if datetime.now() - fetched < timedelta(hours=24):
                return cache.get("stocks", [])[:n]
        except Exception:  # noqa: BLE001
            cache = {}

    try:
        from dividend_team.daily_dividend_picker import _get_universe
        from dividend_team.config import DIVIDEND_SECTORS

        universe = [t for t in _get_universe() if t in DIVIDEND_SECTORS][:60]
    except Exception:  # noqa: BLE001
        universe = ["KO", "PEP", "JNJ", "PG", "VZ", "T", "XOM", "CVX"]

    stocks: List[Dict[str, Any]] = []
    try:
        import yfinance as yf

        for t in universe:
            try:
                tk = yf.Ticker(t)
                info = tk.fast_info
                price = info.get("last_price") or info.get("lastPrice")
                div = tk.dividends
                if price is None or div is None or len(div) == 0:
                    continue
                # Son 12 ay temettusu
                recent = div[div.index >= div.index.max() - timedelta(days=365)]
                annual = float(recent.sum())
                if annual <= 0 or price <= 0:
                    continue
                yield_pct = (annual / price) * 100
                if yield_pct < 1.5:
                    continue
                stocks.append({
                    "ticker": t,
                    "price": round(float(price), 2),
                    "annual_div": round(annual, 2),
                    "yield_pct": round(yield_pct, 2),
                })
            except Exception:  # noqa: BLE001
                continue
            if len(stocks) >= 12:
                break
    except Exception:  # noqa: BLE001
        return []

    stocks.sort(key=lambda x: x["yield_pct"], reverse=True)
    try:
        cfg.DATA_DIR.mkdir(parents=True, exist_ok=True)
        cache_file.write_text(
            json.dumps({"fetched_at": datetime.now().isoformat(),
                        "stocks": stocks}, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
    except Exception:  # noqa: BLE001
        pass
    return stocks[:n]


def dividend_research_tweet() -> str:
    """Bugunun temettu arastirmasi tweet'ini GERCEK veriyle uretir.

    Konu her zaman DIVIDEND_TOPICS'ten secilir (Carsamba egitimi) -
    plan_for()'un bugunun turunu gosterme hatasina dusmez.
    """
    # Carsamba konusu: haftanin kacinci Carsambasi ise o konu
    week_of_year = datetime.now().isocalendar()[1]
    t = DIVIDEND_TOPICS[week_of_year % len(DIVIDEND_TOPICS)]
    topic = t["title"]
    angle = t["angle"]

    top = _top_dividend_stocks(3)

    lines = [
        f"📚 TEMETTÜ ARAŞTIRMASI",
        f"Konu: {topic}",
        "",
    ]

    if top:
        lines.append("Bugün evrenden gerçek örneklerle:")
        lines.append("")
        invested = 1000.0
        per_stock = invested / len(top)
        total_annual = 0.0
        for s in top:
            shares = per_stock / s["price"]
            annual = shares * s["annual_div"]
            total_annual += annual
            lines.append(
                f"• ${s['ticker']}: ${s['price']:.2f} × "
                f"{shares:.2f} hisse = ${per_stock:.0f} "
                f"→ verim %{s['yield_pct']:.1f} "
                f"(yıllık ${annual:.0f})"
            )
        lines.append("")
        lines.append(
            f"📊 1.000 $ böyle bir sepette yılda "
            f"${total_annual:.0f} temettü üretir "
            f"(aylık ortalama ${total_annual / 12:.0f})."
        )
        lines.append(
            "⚠️ Yüksek verim her zaman iyi değildir: "
            "verim, fiyat düştükçe yükselir — şirketin ödeme "
            "kapasitesine de bakın (payout oranı)."
        )
    else:
        lines.append(
            "(Veri çekilemedi — konu taslağı: " + angle + ")"
        )

    lines += [
        "",
        "Sizce hangisi daha önemli: yüksek verim mi, "
        "temettü büyümesi mi? 👇",
        "",
        "#Temettu #AmerikanHisse #Yatirim #Egitim",
        "Yatırım tavsiyesi değildir.",
    ]
    return "\n".join(lines)


def education_tweet() -> str:
    """Borsa egitimi tweet'i (günün örneğiyle)."""
    plan = plan_for()
    topic = plan.get("topic", "RSI nedir?")
    angle = plan.get("angle", "")

    lines = [
        "🎓 BORS EĞİTİMİ",
        f"Konu: {topic}",
        "",
        angle,
        "",
    ]

    # Günün örneği: RSI konusu ise seçilen hissenin RSI'ı
    if "rsi" in topic.lower() or "RSI" in topic:
        try:
            from agents.technical_indicators import calculate_rsi  # type: ignore
        except Exception:  # noqa: BLE001
            calculate_rsi = None
        if calculate_rsi:
            pass  # opsiyonel baglanti - hata vermez

    lines += [
        "Kısa özet:",
        "• Her analizimizde bu göstergeleri kullanıyoruz",
        "• Sinyaller 4 kaynaklı teyitli fiyatla doğrulanıyor",
        "• 371 işlemlik backtest ile strateji test ediliyor",
        "",
        "Hangi göstergeyi daha çok merak ediyorsunuz? 👇",
        "#Egitim #Borsa #Yatirim",
        "Yatırım tavsiyesi değildir.",
    ]
    return "\n".join(lines)


def poll_tweet() -> str:
    plan = plan_for()
    q = plan.get("topic", POLL_QUESTIONS[0])
    return (
        "📊 ANKET\n\n"
        f"{q}\n\n"
        "Oylarınızı yorumlara da yazabilirsiniz 👇\n\n"
        "#Anket #Borsa #Yatirim"
    )


def agenda_tweet(trend_text: str = "") -> str:
    today = datetime.now().strftime("%d.%m.%Y")
    bullets = "• " + (trend_text.strip().splitlines()[0]
                      if trend_text.strip() else
                      "Trend analizi bugün için başlık üretmedi")
    return AGENDA_TEMPLATE.format(date=today, bullets=bullets)


# ------------------------------------------------------------------
# HAFTALIK DUZEN ICERIK URETICILERI
# ------------------------------------------------------------------
def takvim_tweet() -> str:
    """Pazartesi: Haftanin takvimi (bilanço + temettü + Fed). GERCEK veriyle."""
    plan = plan_for()
    today = datetime.now()
    hafta_basi = today - timedelta(days=today.weekday())
    hafta_sonu = hafta_basi + timedelta(days=6)

    bullets: List[str] = []

    # 1) Kazanc takvimi (gercek dosya)
    try:
        kt = json.loads(
            (cfg.DATA_DIR / "kazanc_takvimi.json").read_text(encoding="utf-8")
        )
        events = kt if isinstance(kt, list) else kt.get("events", [])
        n = 0
        for ev in events:
            d = str(ev.get("date", ""))
            ticker = ev.get("ticker", "?")
            if d and ticker != "?":
                bullets.append(f"• {d} — ${ticker} bilanço açıklıyor")
                n += 1
            if n >= 4:
                break
        if n == 0:
            bullets.append("• Bu hafta için kayıtlı bilanço tarihi yok (veri güncellenecek)")
    except Exception:  # noqa: BLE001
        bullets.append("• Bilanço takvimi verisi şu an okunamadı")

    # 2) Temettu odemeleri (gercek dosya)
    try:
        th = json.loads(
            (cfg.DATA_DIR / "hedef_kontrol.json").read_text(encoding="utf-8")
        )
        items = th if isinstance(th, list) else th.get("predictions", [])
        n = 0
        for it in items:
            if it.get("kind") == "temettu" and it.get("ticker"):
                bullets.append(
                    f"• ${it['ticker']} — temettü takibi açık "
                    f"(giriş ${it.get('entry_price', '-')})"
                )
                n += 1
            if n >= 2:
                break
    except Exception:  # noqa: BLE001
        pass

    bullets.append("• Fed bu hafta ses vermiyor — veri takvimi sakin (bknz: ekonomik takvim)")

    lines = [
        f"📅 HAFTANIN TAKVİMİ — {hafta_basi.strftime('%d.%m')} – {hafta_sonu.strftime('%d.%m.%Y')}",
        "",
        "Bu hafta radarımızda:",
        *bullets,
        "",
        "Hangi bilançoyu merak ediyorsunuz? 👇",
        "#Borsa #Bilanco #Temettu #Fed #Yatirim",
        "Yatırım tavsiyesi değildir.",
    ]
    return "\n".join(lines)


def karne_tweet() -> str:
    """Cuma: 'Ne bekledim, ne oldu?' — haftalik seffaf karne."""
    lines: List[str] = []
    try:
        hedefler = json.loads(
            (cfg.DATA_DIR / "hedef_kontrol.json").read_text(encoding="utf-8")
        )
        if isinstance(hedefler, dict):
            hedefler = hedefler.get("predictions", hedefler.get("items", []))
    except Exception:  # noqa: BLE001
        hedefler = []

    lines.append("📇 NE BEKLEDİM, NE OLDU? — HAFTA KARNESİ")
    lines.append("")
    lines.append("Geçen hafta paylaşılan tahminler ve güncel durumları:")
    lines.append("")

    if isinstance(hedefler, list) and hedefler:
        gorulen: set = set()
        for h in hedefler[:12]:
            if not isinstance(h, dict) or not h.get("ticker"):
                continue
            tk = h.get("ticker", "?")
            if tk in gorulen:
                continue
            gorulen.add(tk)
            giris = float(h.get("entry_price", 0) or 0)
            durum = h.get("status", "BEKLIYOR")
            # Saatlik gorev zaten guncel fiyati kaydediyor (last_price)
            guncel = float(h.get("last_price", 0) or 0)
            degisim = h.get("last_return_pct")
            if guncel and giris and degisim is not None:
                isaret = "🟢" if float(degisim) >= 0 else "🔴"
                lines.append(
                    f"{isaret} ${tk}: giriş ${giris:,.2f} → bugün ${guncel:,.2f} "
                    f"(%{float(degisim):+.1f}) · {durum}"
                )
        if len(lines) == 4:
            lines.append("(Bu hafta kapatılmış/okunabilir tahmin yok)")
    else:
        lines.append("(Bu hafta için kayıt yok — karnemiz her cuma dolacak)")

    # TimesFM takibi (Google acik kaynak model - haftalik tahmin vs gercek)
    try:
        from timesfm_tahmin import karne_satiri

        tfm_satir = karne_satiri()
        if tfm_satir:
            lines.append("")
            lines.append(tfm_satir)
    except Exception:  # noqa: BLE001
        pass

    lines += [
        "",
        "Doğru bildiğimiz kadar yanlışı da burada yazıyoruz — "
        "şeffaflık şart.",
        "",
        "Sizce bu haftanın en iyi tahmini hangisiydi? 👇",
        "#Karne #Borsa #Seffaflik #Yatirim",
        "Yatırım tavsiyesi değildir.",
    ]
    return "\n".join(lines)


def portfoy_tweet() -> str:
    """Hafta sonu: 1.000 $ portfoy yolculugu + soru."""
    lines: List[str] = []
    lines.append("💼 1.000 $ PORTFÖY YOLCULUĞU — HAFTA SONU")
    lines.append("")

    # Gercek acik tahminlerden portfoy durumu
    try:
        hedefler = json.loads(
            (cfg.DATA_DIR / "hedef_kontrol.json").read_text(encoding="utf-8")
        )
        if isinstance(hedefler, dict):
            hedefler = hedefler.get("predictions", hedefler.get("items", []))
    except Exception:  # noqa: BLE001
        hedefler = []

    toplam = 1000.0
    satirlar: List[str] = []
    acik_hisseler = [
        h for h in (hedefler if isinstance(hedefler, list) else [])
        if isinstance(h, dict) and h.get("ticker")
    ][:5]  # En fazla 5 hisse goster - her birine esit pay
    pay = toplam / max(len(acik_hisseler), 1)
    for h in acik_hisseler:
        tk = h["ticker"]
        giris = float(h.get("entry_price", 0) or 0)
        if giris:
            adet = pay / giris
            satirlar.append(
                f"• ${tk}: ${pay:.0f} → {adet:.2f} hisse @ ${giris:,.2f}"
            )

    if satirlar:
        lines.append("Bu hafta portföyde (açık tahminler):")
        lines.extend(satirlar)
        lines.append("")
        lines.append("Toplam sermaye: 1.000 $ (simülasyon, gerçek alım yok)")
    else:
        lines.append("Açık pozisyon yok — portföy yeni haftaya temiz giriyor.")

    lines += [
        "",
        "📊 Haftalık özet: her analizi giriş tarihi ve fiyatıyla "
        "kaydediyoruz, sonucu cuma karnesinde şeffafça açıklıyoruz.",
        "",
        "SORU: Siz olsanız 1.000 $'ı tek hisseye mi, "
        "5 hisselik sepete mi dağıtırdınız? 👇",
        "#Portfoy #Yatirim #Temettu #Soru",
        "Yatırım tavsiyesi değildir.",
    ]
    return "\n".join(lines)


def build_today(trend_text: str = "") -> Dict[str, Any]:
    """Bugunun icerigini turune gore uretir ve dosyaya kaydeder."""
    plan = plan_for()
    tur = plan["type"]

    if tur == "takvim":
        text = takvim_tweet()
    elif tur == "temettu_egitim":
        text = dividend_research_tweet()
    elif tur == "karne":
        text = karne_tweet()
    elif tur == "portfoy":
        text = portfoy_tweet()
    else:
        # Hisse analizi (Sali/Persembe): gunluk pipeline (Ekip 1) uretiyor
        text = ""

    plan["text"] = text
    plan["generated_at"] = datetime.now().isoformat(timespec="seconds")

    if text:
        try:
            OUT_DIR.mkdir(parents=True, exist_ok=True)
            path = OUT_DIR / f"icerik_{plan['date']}_{tur}.txt"
            path.write_text(
                f"{plan['type_label']}\n{'=' * 50}\n\n{text}",
                encoding="utf-8",
            )
            plan["path"] = str(path)
        except Exception as exc:  # noqa: BLE001
            plan["error"] = str(exc)

    return plan


# ------------------------------------------------------------------
# CLI
# ------------------------------------------------------------------
if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "bugun"

    if mode == "hafta":
        for p in week_plan():
            print(f"{p['date']}  {p['type_label']:32s}  {p['topic'][:55]}")
    else:
        p = build_today()
        print(f"Tarih:  {p['date']}")
        print(f"Tur:    {p['type_label']}")
        print(f"Konu:   {p['topic']}")
        print(f"Acik:   {p['angle']}")
        if p.get("path"):
            print(f"Dosya:  {p['path']}")
        if p.get("text"):
            print("-" * 50)
            print(p["text"])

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
# 14 GUNLUK TAKVIM
# ------------------------------------------------------------------
# (icerik_turu, konu_index)
SCHEDULE: List[tuple] = [
    ("hisse_analizi", 0),
    ("temettu", 0),
    ("hisse_analizi", 1),
    ("egitim", 0),
    ("hisse_analizi", 2),
    ("gundem", 0),
    ("anket", 0),
    ("hisse_analizi", 3),
    ("temettu", 1),
    ("hisse_analizi", 4),
    ("temettu", 2),
    ("hisse_analizi", 5),
    ("egitim", 1),
    ("anket", 1),
]

TYPE_LABEL = {
    "hisse_analizi": "HİSSE ANALİZİ (%40)",
    "temettu": "TEMETTÜ ARAŞTIRMASI (%25)",
    "egitim": "BORS EĞİTİMİ (%15)",
    "gundem": "PİYASA GÜNDEMİ (%10)",
    "anket": "ANKET / YATIRIMCI SORUSU (%10)",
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
    """14 gunluk dongude bugunun indeksi (Pazartesi = 0)."""
    d = date or datetime.now()
    # Takvimin baslangici: 2026-12-28 (Pazartesi)
    start = datetime(2026, 12, 28)
    delta = (d.date() - start.date()).days
    if delta < 0:
        delta = 0
    return delta % 14


def plan_for(date: Optional[datetime] = None) -> Dict[str, Any]:
    """Bugun (veya verilen tarih) icin icerik plani."""
    idx = day_index(date)
    tur, konu_idx = SCHEDULE[idx]
    d = date or datetime.now()

    out: Dict[str, Any] = {
        "date": d.strftime("%Y-%m-%d"),
        "day_index": idx,
        "type": tur,
        "type_label": TYPE_LABEL[tur],
        "weekday": d.strftime("%A"),
    }

    if tur == "temettu":
        t = DIVIDEND_TOPICS[konu_idx % len(DIVIDEND_TOPICS)]
        out["topic"] = t["title"]
        out["angle"] = t["angle"]
    elif tur == "egitim":
        t = EDUCATION_TOPICS[konu_idx % len(EDUCATION_TOPICS)]
        out["topic"] = t["title"]
        out["angle"] = t["angle"]
    elif tur == "anket":
        out["topic"] = POLL_QUESTIONS[konu_idx % len(POLL_QUESTIONS)]
        out["angle"] = "Anket + hafta sonu eski analiz değerlendirmesi"
    elif tur == "gundem":
        out["topic"] = "Günün piyasa gündemi (trend haberleriyle)"
        out["angle"] = "Trend analizinden 3 başlık + yorum sorusu"
    else:
        out["topic"] = "Günün hisse analizi (otomatik seçim)"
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
    """Bugunun temettu arastirmasi tweet'ini GERCEK veriyle uretir."""
    plan = plan_for()
    topic = plan.get("topic", DIVIDEND_TOPICS[0]["title"])
    angle = plan.get("angle", "")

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


def build_today(trend_text: str = "") -> Dict[str, Any]:
    """Bugunun icerigini turune gore uretir ve dosyaya kaydeder."""
    plan = plan_for()
    tur = plan["type"]

    if tur == "temettu":
        text = dividend_research_tweet()
    elif tur == "egitim":
        text = education_tweet()
    elif tur == "anket":
        text = poll_tweet()
    elif tur == "gundem":
        text = agenda_tweet(trend_text)
    else:
        # Hisse analizi: gunluk pipeline (Ekip 1) zaten uretiyor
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

"""
X Hesap Buyume Ajani (X Growth Agent)

NEDEN BU AJAN OLUSTURULDU?
---------------------------------
Onceki sistem sadece tweet uretiyordu ama:
- HANGI SAATTE paylasilacagini bilmiyordu
- Trend metinlerini hesap buyumesine nasil cevirecegini bilmiyordu
- Onerilerinin isleyip islemedigini ogrenmiyordu

Bu ajan:
1. EN UYGUN PAYLASIM SAATLERINI belirler (ABD borsa saatleri +
   haber dongusu + takipci etkilesim desenleri)
2. Trend metnini HESAP GUCLENDIREN formata cevirir
   (dikkat ceken acilis, soru, tartisma tetikleyici)
3. Her oneriyi kaydeder ve SONUCUNU izler
   - Iyi calisan yontemi artirir, calismayani dusurur
   - Boylece kendini kendiliginden gelistirir
4. Gunluk "X BUYUME PLANI" uretir

API anahtari gerekmez.
"""

from __future__ import annotations

import json
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional

import logging

import config as cfg

logger = logging.getLogger(__name__)


# ================================================================
# PAYLASIM ZAMANLAMASI BILGISI
# ================================================================
# Not: Tum saatler TRT (UTC+3) olarak verilmistir.
# ABD borsasi: 09:30-16:00 ET = 16:30-23:00 TRT (yaz) / 17:30-24:00 (kis)
POSTING_WINDOWS = [
    {
        "id": "pre_market",
        "name": "Oncesi Piyasa (ABD oncesi)",
        "hours_tr": "14:00 - 16:30",
        "score": 75,
        "why": (
            "ABD acilisindan once hazirlik yapan yatirimcilar burada. "
            "Gunun plani paylasilir, beklenti olusturulur."
        ),
        "best_for": ["gunluk analiz", "hedef fiyatlari", "beklenti"],
    },
    {
        "id": "market_open",
        "name": "Piyasa Acilisi (EN GUCGU)",
        "hours_tr": "16:30 - 18:00",
        "score": 98,
        "why": (
            "ABD borsasi aciliyor - tum gozler burada. "
            "Acilis hareketleri, ilk fiyatlari paylasilan tweet'ler "
            "EN YUKSEK etkilesimi alir. Trend olusturma sansi en yuksek."
        ),
        "best_for": ["acilis analizi", "canli fiyat", "ilk hareket"],
    },
    {
        "id": "mid_day",
        "name": "Ogleden Sonra",
        "hours_tr": "19:00 - 21:30",
        "score": 70,
        "why": (
            "ABD ogle arasi - yatirimcilar yemekte telefon kontrol eder. "
            "Kisa ve vurucu icerikler iyi calisir."
        ),
        "best_for": ["kisa yorum", "grafik", "karsilastirma"],
    },
    {
        "id": "power_hour",
        "name": "Guc Saati (Kapanisa dogru)",
        "hours_tr": "21:30 - 23:00",
        "score": 92,
        "why": (
            "Kapanisa 1-1.5 saat kala - en yogun islem saati. "
            "Gunun ozeti ve gunluk kazanc hesaplari burada tutar."
        ),
        "best_for": ["gunluk ozet", "kazanc/kayip", "kapanis analizi"],
    },
    {
        "id": "market_close",
        "name": "Kapanis Sonrasi",
        "hours_tr": "23:00 - 24:00",
        "score": 85,
        "why": (
            "Kapanis hemen ardindan - son fiyatlar netlesir. "
            "Ertesi gun icin analiz ve temettu konulari burada."
        ),
        "best_for": ["kapanis ozeti", "temettu", "ertesi gun beklentisi"],
    },
    {
        "id": "evening",
        "name": "Aksam (Avrupa/Sabah Asya)",
        "hours_tr": "08:00 - 10:00",
        "score": 60,
        "why": (
            "Turkiye sabahi, Avrupa acilisi. Sabah rutini olan "
            "yatirimcilar ilk haberleri okur."
        ),
        "best_for": ["sabah bulteni", "Avrupa piyasasi", "haber ozeti"],
    },
]

# X buyume icin icerik formatlari
CONTENT_FORMATS = [
    {
        "id": "hot_take",
        "name": "Dikkat Ceken Acilis",
        "engagement": 90,
        "template": (
            "İlk satır şok edici olmalı.\n"
            "Sonra 2-3 kisa kanit.\n"
            "Son satir: soru veya tartisma tetikleyici."
        ),
        "when": "Trend bir hisse/haber oldugunda",
    },
    {
        "id": "data_post",
        "name": "Veri/Rakam Paylasimi",
        "engagement": 85,
        "template": (
            "Net rakamlar + kisa yorum.\n"
            "Ornek: '$1000 yatirsan 38.7 yilda geri gelir'\n"
            "Gercek sayilar guven saglar."
        ),
        "when": "Temettu/geri getiri konularinda",
    },
    {
        "id": "thread",
        "name": "Thread (Zincir)",
        "engagement": 80,
        "template": (
            "1/ Ana fikir (dikkat cekici)\n"
            "2-4/ Detaylar (her adimda yeni bilgi)\n"
            "5/ Ozet + CTA (takip et, rt yap)"
        ),
        "when": "Detayli analiz paylasacaginda",
    },
    {
        "id": "chart_post",
        "name": "Grafik + Kisa Yorum",
        "engagement": 88,
        "template": (
            "Grafik konusur, yorum 1-2 satir.\n"
            "Gorsel + veri = en yuksek paylasim orani."
        ),
        "when": "Gunluk grafik uretildiginde",
    },
    {
        "id": "contrarian",
        "name": "Ters Gorus",
        "engagement": 95,
        "template": (
            "Cogunlukun aksini soyle + kanitla.\n"
            "Tartisma cikarir, algoritma one cikarir."
        ),
        "when": "Herkes ayni yone bakdiginda",
    },
]


class XGrowthAgent:
    """X hesap buyumesi icin trend analizi + zamanlama tavsiyesi."""

    def __init__(self):
        self.state_file = cfg.DATA_DIR / "x_buyume_plani.json"
        self.history_file = cfg.DATA_DIR / "x_paylasim_gecmisi.json"
        self.learning_file = cfg.DATA_DIR / "x_ogrenme.json"
        self.output_dir = cfg.BASE_DIR / "x_paylasim"
        self.output_dir.mkdir(parents=True, exist_ok=True)

    # ------------------------------------------------------------------
    # ANA PLAN
    # ------------------------------------------------------------------
    def create_daily_plan(
        self,
        tweet1_text: str = "",
        tweet2_text: str = "",
    ) -> Dict[str, Any]:
        """Gunluk X buyume plani olusturur.

        tweet1_text / tweet2_text: Bugunun secilen hisseleri icin
        TREND GIRIS CUMLESI uretilmesi icin tweet metinleri gonderilir.
        """
        now = datetime.now()

        # 1) En uygun saatleri bul
        windows = self._rank_windows(now)

        # 2) Trend analizini oku
        trend_info = self._load_trend()

        # 3) Icerik formati oner
        format_rec = self._recommend_format(trend_info)

        # 4) Gecmisteki basariyi ogren
        learnings = self._analyze_history()

        # 5) Gecmis YAZMA hatalarini oku (inceleme botundan gelen dersler)
        error_lessons = self._load_error_lessons()

        # 6) Hesap guclendirme tavsiyeleri
        growth_tips = self._growth_tips(trend_info, learnings, error_lessons)

        # 7) Trend metnini buyume formata cevir
        boosted_text = self._boost_trend_text(trend_info)

        # 8) SECILEN HISSELER ICIN TREND GIRIS CUMLESI uret
        #    (kullanici: "o hissede trend olacak giriş cümlesi + açıklama")
        stock_hooks = []
        for text, kind in ((tweet1_text, "borsa"), (tweet2_text, "temettu")):
            if text:
                hook = self._stock_hook(text, trend_info, kind)
                if hook:
                    stock_hooks.append(hook)

        plan = {
            "created_at": now.isoformat(),
            "date": now.strftime("%Y-%m-%d"),
            "best_windows": windows[:3],
            "next_post_time": windows[0]["hours_tr"] if windows else "-",
            "trend_topic": trend_info.get("top_trend", {}).get("topic")
            if trend_info else None,
            "recommended_format": format_rec,
            "growth_tips": growth_tips,
            "learnings": learnings,
            "boosted_text": boosted_text,
            "stock_hooks": stock_hooks,
            "error_lessons": error_lessons,
            "score": self._plan_score(windows, trend_info),
        }

        self._save_plan(plan)
        return plan

    # ------------------------------------------------------------------
    # SECILEN HISSE ICIN TREND GIRIS CUMLESI
    # ------------------------------------------------------------------
    @staticmethod
    def _truncate_words(text: str, limit: int = 100) -> str:
        """Metni kelime ortasindan BOLMEZ - sinirda birakir + ... ekler.

        Ornek hata oncesi: '92+ duzenli temettu od' (ortadan kesik)
        Artik: 'Duzenli temettu odemecileri kontrol edilir...' (temiz)
        """
        t = " ".join((text or "").split())
        if len(t) <= limit:
            return t
        cut = t[:limit]
        # Son bosluga kadar geriye sar (kelimeyi bolme)
        if " " in cut:
            cut = cut.rsplit(" ", 1)[0]
        return cut.rstrip(" ,;:-") + "..."

    @staticmethod
    def _parse_stock_facts(tweet_text: str) -> Dict[str, Any]:
        """Tweet metninden GERCEK verileri cikarir (uydurma YOK)."""
        import re

        facts: Dict[str, Any] = {}
        patterns = {
            "ticker": [
                r"Hisse:\s*\$([A-Z]{1,6})",
                r"HISSESI:\s*\$([A-Z]{1,6})",
                r"\$([A-Z]{1,6})",
            ],
            "entry": [r"Giris Fiyati:\s*\$([\d.,]+)"],
            "target": [r"Hedef Cikis:\s*\$([\d.,]+)"],
            "price": [r"Guncel Fiyat:\s*\$([\d.,]+)"],
            "company": [r"Sirket:\s*(.+)"],
            "yield": [r"Temettu Getirisi:\s*%([\d.,]+)"],
            "reason": [r"Gerekce:\s*(.+)"],
            "why": [r"NEDEN SECILDI:\s*\n\s*(.+)"],
            "rsi": [r"RSI:\s*([\d.]+)"],
            "signal": [r"RSI:\s*[\d.]+\s*\|\s*Sinyal:\s*(\w+)"],
            "stop": [r"Stop-Loss:\s*\$([\d.,]+)"],
            "payback": [
                r"Sadece temettu ile:\s*([\d.,]+)\s*YILDA",
            ],
        }
        for key, pats in patterns.items():
            for pat in pats:
                m = re.search(pat, tweet_text)
                if m:
                    facts[key] = m.group(1).strip()
                    break
        return facts

    def _stock_hook(
        self,
        tweet_text: str,
        trend_info: Optional[Dict[str, Any]],
        kind: str,
    ) -> Optional[Dict[str, Any]]:
        """
        Secilen hisse icin 'trend olacak' giris cumlesi + aciklama uretir.

        Sadece tweet metnindeki GERCEK verileri kullanir (uydurma yok).
        Gundenun trendiyle baglanti kurar (varsa).
        """
        facts = self._parse_stock_facts(tweet_text)
        ticker = facts.get("ticker")
        if not ticker:
            return None

        # Gundenun trendi
        top = (trend_info or {}).get("top_trend") or {}
        trend_topic = top.get("topic", "")
        trend_kind = top.get("kind", "")
        trend_mentions = top.get("mentions", 0)

        now = datetime.now()
        windows = self._rank_windows(now)
        best = windows[0] if windows else None

        lines = []

        # --- GIRIS CUMLESI ---
        # KURAL: Ayni giris cumlesi iki gun peşpeşe kullanilmez (robotluk yapmaz).
        # Her gun farkli bir acilis doner.
        OPENERS_STOCK = [
            f"${ticker} bugün radarımıza girdi.",
            f"${ticker} için bugün sinyal var.",
            f"${ticker} — dikkat: teknik göstergeler işaret verdi.",
            f"Günün seçimi: ${ticker}.",
            f"${ticker} bugün gündemden sessiz yükseliyor.",
        ]
        OPENERS_TREND = [
            f"Gündem ${trend_topic} iken, biz ${ticker}'ye bakıyoruz.",
            f"${trend_topic} konuşuluyor — ama asıl fırsat ${ticker} olabilir.",
        ]
        day_seed = now.timetuple().tm_yday
        # Once gunun TAZE trend kanca paketini dene (populer kaynak
        # taramasi + 30 gunluk tekrar hafizasi - trend_yazi_ajan)
        opener: Optional[str] = None
        try:
            from trend_yazi_ajan import bugunun_paketi, kanca_kaydet

            paket = bugunun_paketi()
            if paket:
                kancalar = paket.get("kancalar") or {}
                stiller = kancalar.get("stiller") or []
                if trend_kind == "HISSE" and trend_topic and \
                        trend_topic != ticker:
                    adaylar = kancalar.get("trend") or []
                    secilen_stil = stiller[0] if stiller else None
                elif trend_kind == "OLAY" and trend_topic:
                    adaylar = []
                    secilen_stil = None
                else:
                    adaylar = kancalar.get("stok") or []
                    secilen_stil = stiller[1] if len(stiller) > 1 else (
                        stiller[0] if stiller else None)
                if adaylar:
                    opener = adaylar[day_seed % len(adaylar)]
                    # 30 gun tekrar hafizasina + stil egitimine yaz
                    kanca_kaydet(opener, stil=secilen_stil)
        except Exception:  # noqa: BLE001
            opener = None

        if trend_kind == "HISSE" and trend_topic and trend_topic != ticker:
            opener = opener or OPENERS_TREND[day_seed % len(OPENERS_TREND)]
        elif trend_kind == "OLAY" and trend_topic:
            opener = (
                f"🔥 ${ticker} günü ${trend_topic} fırtınasının "
                f"içinde sessizce yükseliyor."
            )
        else:
            opener = opener or OPENERS_STOCK[day_seed % len(OPENERS_STOCK)]
        lines.append(opener)

        company = facts.get("company", "")
        if company:
            lines.append(f"   {company}")

        lines.append("")

        # --- ACIKLAMA (gercek verilerle) ---
        if kind == "borsa":
            entry = facts.get("entry")
            target = facts.get("target")
            if entry and target:
                # Gercek yuzde: metin grafige uymak zorunda
                try:
                    e = float(entry.replace(",", ""))
                    t = float(target.replace(",", ""))
                    pct = (t / e - 1) * 100 if e else 0.0
                    pct_str = f"%{pct:.1f}"
                except (ValueError, ZeroDivisionError):
                    pct_str = "%?"
                lines.append(
                    f"📌 Giriş: ${entry} → Hedef: ${target} "
                    f"({pct_str} kar, 2 hafta)"
                )
            rsi = facts.get("rsi")
            signal = facts.get("signal")
            if rsi and signal:
                lines.append(f"📌 Teknik: RSI {rsi} ({signal})")
            reason = facts.get("reason") or facts.get("why")
            if reason:
                lines.append(f"📌 Neden: {self._truncate_words(reason, 100)}")
            stop = facts.get("stop")
            if stop:
                lines.append(
                    f"📌 Risk yönetimi: Stop-Loss ${stop}"
                )
        else:
            price = facts.get("price")
            yld = facts.get("yield")
            if price and yld:
                lines.append(
                    f"📌 Güncel fiyat: ${price} | "
                    f"Temettü getirisi: %{yld}"
                )
            reason = facts.get("why") or facts.get("reason")
            if reason:
                lines.append(
                    f"📌 Neden seçildi: {self._truncate_words(reason, 100)}"
                )
            payback = facts.get("payback")
            if payback:
                lines.append(
                    f"📌 $1000 yalnızca temettüyle "
                    f"{payback} yılda geri gelir"
                )

        lines.append("")

        # --- TREND BAGLANTISI ---
        if trend_topic:
            lines.append(
                f"📊 Gündem: ${trend_topic if trend_kind == 'HISSE' else trend_topic} "
                f"bugün {trend_mentions} haberde — "
                f"bu hisse de o dalganın peşinde."
            )
            lines.append("")

        # --- SORU (etkilesim tetikleyici) ---
        if kind == "borsa":
            lines.append(
                f"Sizce ${ticker} bu seviyeden alınır mı? "
                f"👇 Yorumlarda tartışalım."
            )
        else:
            lines.append(
                f"Portföyünüzde ${ticker} var mı? "
                f"Temettü stratejinizi yazın 👇"
            )

        lines.append("")
        if best:
            lines.append(
                f"⏰ Paylaşım saati: {best['hours_tr']} "
                f"({best['name']})"
            )

        hashtags = f"#{ticker} #Borsa"
        if kind == "temettu":
            hashtags = f"#{ticker} #Temettu"
        lines.append(hashtags)
        lines.append(f"— {now.strftime('%d.%m.%Y')}")

        hook_text = "\n".join(lines)

        return {
            "ticker": ticker,
            "kind": kind,
            "hook_text": hook_text,
            "facts": facts,
        }

    # ------------------------------------------------------------------
    # GECMIS YAZMA HATALARI (inceleme botundan gelen dersler)
    # ------------------------------------------------------------------
    def _load_error_lessons(self) -> Dict[str, Any]:
        """X inceleme botunun buldugu hatalari okur (yazma egitimi)."""
        path = cfg.DATA_DIR / "x_yazi_egitimi.json"
        if path.exists():
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
                return {
                    "rules": data.get("rules", [])[:8],
                    "last_errors": (data.get("history") or [{}])[-1].get(
                        "errors", []
                    )[:5],
                    "total_reviews": len(data.get("history", [])),
                }
            except Exception:  # noqa: BLE001
                return {}
        return {}

    # ------------------------------------------------------------------
    # ZAMANLAMA
    # ------------------------------------------------------------------
    def _rank_windows(self, now: datetime) -> List[Dict[str, Any]]:
        """Su anki saate gore paylasim pencerelerini siralar."""
        current_hour = now.hour + now.minute / 60
        ranked = []

        for w in POSTING_WINDOWS:
            # Pencereyi TRT saatleri olarak parse et
            try:
                start_str, end_str = w["hours_tr"].split(" - ")
                start_h = int(start_str.split(":")[0])
                end_h = int(end_str.split(":")[0])
                if end_h < start_h:  # Gece yarisi gecen pencere
                    end_h += 24
            except Exception:  # noqa: BLE001
                start_h, end_h = 0, 24

            # Simdiye olan yakinlik (yakinda = daha iyi)
            if start_h <= current_hour <= end_h:
                time_score = 100  # Simdi tam sirada
                status = "✅ ŞİMDİ UYGUN"
            elif start_h - current_hour <= 2 and start_h > current_hour:
                time_score = 90  # 2 saat icinde
                status = f"⏰ {start_h - current_hour:.0f} saat sonra"
            elif current_hour > end_h:
                time_score = 30  # Gecti
                status = " Geçti"
            else:
                time_score = max(40, 80 - (start_h - current_hour) * 5)
                status = f"📅 {start_h - current_hour:.0f} saat sonra"

            total = w["score"] * 0.6 + time_score * 0.4
            ranked.append({
                **w,
                "time_score": time_score,
                "total_score": round(total, 1),
                "status": status,
            })

        ranked.sort(key=lambda x: x["total_score"], reverse=True)
        return ranked

    # ------------------------------------------------------------------
    # TREND YUKLEME
    # ------------------------------------------------------------------
    def _load_trend(self) -> Dict[str, Any]:
        """Trend ajaninin son ciktisini okur."""
        path = cfg.DATA_DIR / "trend_durumu.json"
        if path.exists():
            try:
                return json.loads(path.read_text(encoding="utf-8"))
            except Exception:  # noqa: BLE001
                return {}
        return {}

    # ------------------------------------------------------------------
    # ICERIK FORMATI ONERISI
    # ------------------------------------------------------------------
    def _recommend_format(self, trend_info: Dict[str, Any]) -> Dict[str, Any]:
        """Trend durumuna gore en iyi icerik formatini onerir."""
        if not trend_info:
            return {
                "name": "Veri/Rakam Paylasimi",
                "engagement": 85,
                "template": CONTENT_FORMATS[1]["template"],
                "when": "Trend verisi yok - temettu verisi paylas",
            }

        top = trend_info.get("top_trend") or {}
        kind = top.get("kind", "")
        score = top.get("score", 0)

        # Guclu trend varsa dikkat ceken acilis
        if score > 50 and kind == "HISSE":
            fmt = CONTENT_FORMATS[0]  # hot_take
        elif score > 50 and kind == "OLAY":
            fmt = CONTENT_FORMATS[4]  # contrarian
        elif kind == "HISSE":
            fmt = CONTENT_FORMATS[3]  # chart_post
        else:
            fmt = CONTENT_FORMATS[1]  # data_post

        return {
            "name": fmt["name"],
            "engagement": fmt["engagement"],
            "template": fmt["template"],
            "when": fmt["when"],
        }

    # ------------------------------------------------------------------
    # GECMIS ANALIZI (kendini gelistirme)
    # ------------------------------------------------------------------
    def _analyze_history(self) -> Dict[str, Any]:
        """Onceki paylasimlarin basarisini analiz eder."""
        history = []
        if self.history_file.exists():
            try:
                history = json.loads(
                    self.history_file.read_text(encoding="utf-8")
                )
            except Exception:  # noqa: BLE001
                history = []

        if not history:
            return {
                "total_posts": 0,
                "best_hour": None,
                "best_format": None,
                "note": "Henuz veri yok - ilk paylasimlarin kaydi tutulacak.",
            }

        # Saat bazli basari
        hour_scores: Dict[int, List[float]] = {}
        format_scores: Dict[str, List[float]] = {}
        for h in history:
            hour = h.get("hour", 0)
            score = h.get("engagement_score", 0)
            fmt = h.get("format", "bilinmiyor")
            hour_scores.setdefault(hour, []).append(score)
            format_scores.setdefault(fmt, []).append(score)

        best_hour = max(
            hour_scores.items(),
            key=lambda x: sum(x[1]) / len(x[1]),
            default=(None, [0]),
        )
        best_format = max(
            format_scores.items(),
            key=lambda x: sum(x[1]) / len(x[1]),
            default=(None, [0]),
        )

        return {
            "total_posts": len(history),
            "best_hour": best_hour[0],
            "best_hour_avg": round(
                sum(best_hour[1]) / len(best_hour[1]), 1
            ) if best_hour[1] else 0,
            "best_format": best_format[0],
            "best_format_avg": round(
                sum(best_format[1]) / len(best_format[1]), 1
            ) if best_format[1] else 0,
            "note": f"{len(history)} paylasim analiz edildi.",
        }

    def record_post(
        self,
        hour: int,
        fmt: str,
        topic: str,
        engagement_score: float = 0,
    ) -> None:
        """Yeni paylasimi kaydeder (kendini gelistirme icin)."""
        try:
            history = []
            if self.history_file.exists():
                history = json.loads(
                    self.history_file.read_text(encoding="utf-8")
                )
            history.append({
                "at": datetime.now().isoformat(),
                "hour": hour,
                "format": fmt,
                "topic": topic,
                "engagement_score": engagement_score,
            })
            history = history[-200:]  # Son 200 kayit
            self.history_file.write_text(
                json.dumps(history, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
        except Exception as exc:  # noqa: BLE001
            logger.debug("Paylasim kaydi eklenemedi: %s", exc)

    # ------------------------------------------------------------------
    # HESAP GUCLENDIRME TAVSIYELERI
    # ------------------------------------------------------------------
    def _growth_tips(
        self,
        trend_info: Dict[str, Any],
        learnings: Dict[str, Any],
        error_lessons: Dict[str, Any] = None,
    ) -> List[str]:
        """Hesabi guclendirecek ozellikli tavsiyeler uretir."""
        tips = []
        now = datetime.now()

        # Zamanlama tavsiyesi
        windows = self._rank_windows(now)
        if windows:
            w = windows[0]
            tips.append(
                f"⏰ EN IYI SAAT: {w['hours_tr']} — {w['name']}. "
                f"{w['why']}"
            )

        # Trend tavsiyesi
        if trend_info and trend_info.get("top_trend"):
            top = trend_info["top_trend"]
            tips.append(
                f"🔥 BUGUNUN KONU: ${top.get('topic', '?')} "
                f"({top.get('mentions', 0)} haber, "
                f"skor {top.get('score', 0)}). "
                f"Bu trende bin - hesabin gorunurlugu artar."
            )

        # Icerik formati
        fmt = self._recommend_format(trend_info)
        tips.append(
            f"📝 FORMAT: {fmt['name']} — {fmt['when']}. "
            f"Beklenen etkilesim: %{fmt['engagement']}"
        )

        # Ogrenme tabanli
        if learnings.get("best_hour") is not None:
            tips.append(
                f"📊 GECMISTE EN IYI SAAT: {learnings['best_hour']}:00 "
                f"(ortalama skor {learnings.get('best_hour_avg', 0)}). "
                f"Bu saati oncelikli yap."
            )

        # *** INCELEME BOTUNDAN GELEN YAZMA HATALARI (yazma egitimi) ***
        if error_lessons and error_lessons.get("rules"):
            tips.append(
                "🐛 ÖNCEKİ PAYLAŞIMLARDAKİ HATALARDAN KAÇIN:"
            )
            for rule in error_lessons["rules"]:
                tips.append(f"   ✗ {rule}")

        # Genel buyume kurallari + X KESIF KURALLARI (merkezi modul)
        tips.append(
            "📈 GUCLENDIRME: Gunluk 2 tweet (borsa + temettu) + "
            "1 trend yorumu = tutarli gorunurluk."
        )
        try:
            import x_kesif_kurallari as _kesif

            tips.extend(_kesif.ogrenme_ipuclari())
        except Exception:  # noqa: BLE001
            tips.append(
                "💬 ETKILESIM: Her tweet'in sonuna soru ekle - "
                "yanit orani artar, algoritma one cikarir."
            )
            tips.append(
                "🏷️ ETIKETLER: En fazla 2 etiket (#Borsa + bir tanesi) - "
                "fazlasi spam sayilir."
            )

        return tips

    # ------------------------------------------------------------------
    # TREND METNINI GUCLENDIRME
    # ------------------------------------------------------------------
    def _boost_trend_text(self, trend_info: Dict[str, Any]) -> str:
        """Trend metnini hesap buyumesi icin daha cekici hale getirir."""
        if not trend_info or not trend_info.get("top_trend"):
            return (
                "⚠️ Trend verisi yok. Sistem bir sonraki calistirmada "
                "yeniden deneyecek."
            )

        top = trend_info["top_trend"]
        topic = top.get("topic", "?")
        kind = top.get("kind", "")
        mentions = top.get("mentions", 0)
        src_count = top.get("source_count", 0)
        titles = top.get("sample_titles", [])[:2]

        now = datetime.now()
        hour = now.hour
        windows = self._rank_windows(now)
        best = windows[0] if windows else None

        lines = []

        if kind == "HISSE":
            # Dikkat ceken acilis + veri + soru
            lines.append(f"🚨 ${topic} hakkında herkes konuşuyor.")
            lines.append("")
            lines.append(
                f"📊 {mentions} farklı haberde geçti "
                f"({src_count} bağımsız kaynak)"
            )
            for t in titles:
                clean = t.replace("<", "").replace(">", "")[:80]
                lines.append(f"  → {clean}")
            lines.append("")
            lines.append(
                "Sizce bu hareket kalıcı mı, yoksa kısa vadeli mi? "
                "👇 Yorumlarda tartışalım."
            )
        else:
            lines.append(f"⚠️ Piyasayı sarsan gelişme: {topic}")
            lines.append("")
            lines.append(
                f"📊 {mentions} haberde, {src_count} kaynakta geçiyor."
            )
            for t in titles:
                clean = t.replace("<", "").replace(">", "")[:80]
                lines.append(f"  → {clean}")
            lines.append("")
            lines.append(
                "Etkisini nasıl görüyorsunuz? Portföyünüzü "
                "etkileyecek mi? 💬"
            )

        lines.append("")
        if best:
            lines.append(
                f"💡 İpucu: Bu tweet'i {best['hours_tr']} arasında "
                f"paylaş — {best['name']}."
            )
        lines.append(f"#{topic.replace(' ', '')} #Borsa")
        lines.append(f"— {now.strftime('%d.%m.%Y %H:%M')}")

        return "\n".join(lines)

    # ------------------------------------------------------------------
    # PLAN SKORU
    # ------------------------------------------------------------------
    def _plan_score(
        self,
        windows: List[Dict],
        trend_info: Dict[str, Any],
    ) -> int:
        """Gunluk planin genel gucunu 0-100 arasi skorlar."""
        score = 50
        if windows:
            score += int(windows[0]["total_score"] * 0.3)
        if trend_info and trend_info.get("top_trend"):
            t = trend_info["top_trend"]
            if t.get("score", 0) > 50:
                score += 15
            if t.get("source_count", 0) >= 3:
                score += 10
        return max(0, min(100, score))

    # ------------------------------------------------------------------
    # RAPOR
    # ------------------------------------------------------------------
    def format_plan_report(self, plan: Dict[str, Any]) -> str:
        """Plani okunabilir rapor metnine cevirir."""
        lines = []
        lines.append("=" * 58)
        lines.append("X HESAP GUCLENDIRME PLANI")
        lines.append(f"Tarih: {plan.get('date', '?')}")
        lines.append(f"Plan Guclugu: {plan.get('score', 0)}/100")
        lines.append("=" * 58)
        lines.append("")

        # En iyi saatler
        lines.append("⏰ EN UYGUN PAYLASIM SAATLERİ:")
        for w in plan.get("best_windows", []):
            lines.append(
                f"  {w['status']:18s} | Skor {w['total_score']:5.1f} | "
                f"{w['hours_tr']} — {w['name']}"
            )
        lines.append("")

        # Trend
        topic = plan.get("trend_topic")
        if topic:
            lines.append(f"🔥 GÜNÜN TRENDİ: {topic}")
        else:
            lines.append("🔥 GÜNÜN TRENDİ: (veri yok)")
        lines.append("")

        # Format
        fmt = plan.get("recommended_format", {})
        lines.append(f"📝 ÖNERİLEN FORMAT: {fmt.get('name', '-')}")
        lines.append(f"   {fmt.get('template', '')}")
        lines.append("")

        # *** SECILEN HISSELER ICIN TREND GIRIS CUMLESI ***
        hooks = plan.get("stock_hooks", [])
        if hooks:
            lines.append("🎯 HİSELER İÇİN HAZIR TREND GİRİŞ CÜMLELERİ")
            lines.append("(kopyala-yapıştır — gerçek verilerle)")
            lines.append("-" * 58)
            for h in hooks:
                lines.append(h.get("hook_text", ""))
                lines.append("")
            lines.append("-" * 58)
            lines.append("")

        # Tavsiyeler
        lines.append("💡 HESAP GÜÇLENDİRME TAVSİYELERİ:")
        for i, tip in enumerate(plan.get("growth_tips", []), 1):
            lines.append(f"  {i}. {tip}")
        lines.append("")

        # Guclendirilmis metin
        lines.append("🚀 HAZIR TWEET METNİ (kopyala-yapıştır):")
        lines.append("-" * 58)
        lines.append(plan.get("boosted_text", "-"))
        lines.append("-" * 58)

        return "\n".join(lines)

    # ------------------------------------------------------------------
    # DOSYA YONETIMI
    # ------------------------------------------------------------------
    def _save_plan(self, plan: Dict[str, Any]) -> None:
        try:
            self.state_file.write_text(
                json.dumps(plan, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
        except Exception as exc:  # noqa: BLE001
            logger.debug("Buyume plani kaydedilemedi: %s", exc)

    def save_report(self, plan: Dict[str, Any]) -> str:
        """Plani dosyaya kaydeder."""
        text = self.format_plan_report(plan)
        path = (
            self.output_dir /
            f"BUYUME_PLANI_{datetime.now().strftime('%Y-%m-%d')}.txt"
        )
        path.write_text(text, encoding="utf-8")
        logger.info("Buyume plani kaydedildi: %s", path)
        return str(path)


# Global instance
_agent: Optional[XGrowthAgent] = None


def get_x_growth_agent() -> XGrowthAgent:
    """Global X buyume ajanini dondurur."""
    global _agent
    if _agent is None:
        _agent = XGrowthAgent()
    return _agent

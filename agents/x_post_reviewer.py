"""
X Paylasim Inceleme Botu (X Post Reviewer)

NEDEN BU AJAN OLUSTURULDU?
---------------------------------
Kullanici @koraygetiri hesabinda her paylasim yaptiginda:
1. YENI PAYLASIMI tespit eder (profil sayacindaki degisiklik)
2. PC'ye BILDIRIM gonderir - "yeni paylasimin var, hatalari incele"
3. Paylasim metnindeki HATALARI bulur:
   - 280 karakter siniri
   - Yazim/imin hatalari (Turkce karakter, bilinen yazim hatalari)
   - Etiket fazlaligi / tekrar
   - Soru/etkilesim eksikligi
   - Buyuk harf istismari
4. Bulunan hatalari data/x_yazi_egitimi.json'a YAZAR
   -> Buyume ajani bu dosyayi okur, yazma ajanini EGITIR
   -> Boylece sonraki tweet'ler ayni hatalari tekrarlamaz

ERISIM (API anahtari YOK):
1. FxTwitter public API -> profil + tweet sayaci (guvenilir)
2. Syndication Twitter -> tweet metinleri (rate-limit olabilir)
3. Manuel inbox -> data/x_inbox.txt'ye yapistirilan metin
   (bot metni cekemezse kullanici metni yapistirir, bot analiz eder)

BILDIRIM: bildirim_goster.ps1 / ozel x_bildirim.ps1 ile Windows toast.
"""

from __future__ import annotations

import json
import re
import subprocess
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import logging

import config as cfg

logger = logging.getLogger(__name__)

try:
    import requests
    HAS_REQUESTS = True
except ImportError:
    HAS_REQUESTS = False

# ================================================================
# BILINEN YAZIM HATALARI (Turkce - yaygin hatalar)
# ================================================================
TYPOS = {
    "temettu": "temettü",
    "temetu": "temettü",
    "yatirim": "yatırım",
    "yatirimci": "yatırımcı",
    "guclu": "güçlü",
    "sirket": "şirket",
    "dusuk": "düşük",
    "yuksek": "yüksek",
    "satis": "satış",
    "alis": "alış",
    "kazanc": "kazanç",
    "kazanc": "kazanç",
    "hisse": "hisse",  # dogru
    "borsa": "borsa",  # dogru
    "getiri": "getiri",  # dogru
    "beklenti": "beklenti",
    "risk": "risk",
    "odeme": "ödeme",
    "odeme": "ödeme",
    "yatirim tavsiyesi degildir": "yatırım tavsiyesi değildir",
    "degildir": "değildir",
    "puan": "puan",
    "hedef": "hedef",
    "zayif": "zayıf",
    "guvenli": "güvenli",
    "analiz": "analiz",
    "grafik": "grafik",
    "veri": "veri",
    "gunluk": "günlük",
    "haftalik": "haftalık",
    "yillik": "yıllık",
    "aylik": "aylık",
}

# Turkce karakter iceren kelimelerde ascii kullanimi tespiti
TURKISH_WORDS = {
    "yatirim": "yatırım",
    "temettu": "temettü",
    "guclu": "güçlü",
    "sirket": "şirket",
    "dusuk": "düşük",
    "yuksek": "yüksek",
    "satis": "satış",
    "kazanc": "kazanç",
    "odeme": "ödeme",
    "zayif": "zayıf",
    "gunluk": "günlük",
    "yillik": "yıllık",
    "aylik": "aylık",
    "hedefi": "hedefi",
    "bilgi": "bilgi",
    "icin": "için",
    "bir": "bir",
}


class XPostReviewer:
    """@koraygetiri paylasimlarini inceleyen, hatalari bildiren bot."""

    SCREEN_NAME = "koraygetiri"
    PROFILE_URL = f"https://api.fxtwitter.com/{SCREEN_NAME}"
    SYNDICATION_URL = (
        "https://syndication.twitter.com/srv/timeline-profile"
        f"/screen-name/{SCREEN_NAME}"
    )

    def __init__(self):
        self.state_file = cfg.DATA_DIR / "x_inceleme_durumu.json"
        self.lessons_file = cfg.DATA_DIR / "x_yazi_egitimi.json"
        self.inbox_file = cfg.DATA_DIR / "x_inbox.txt"
        self.output_dir = cfg.BASE_DIR / "x_paylasim" / "inceleme"
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.state_file.parent.mkdir(parents=True, exist_ok=True)

    # ==================================================================
    # ANA KONTROL
    # ==================================================================
    def check(self) -> Dict[str, Any]:
        """Her calismada cagrilir: yeni paylasim + hata incelemesi."""
        result: Dict[str, Any] = {
            "checked_at": datetime.now().isoformat(),
            "new_post": False,
            "post_count": None,
            "errors": [],
            "notified": False,
            "method": None,
        }

        # 1) Profil bilgisi - tweet sayisi
        profile = self._fetch_profile()
        if profile:
            result["post_count"] = profile.get("tweets")

        # 1b) Profil yoksa AKILLI ZAMAN ÇİZELGESİ zinciri devrede:
        #     nitter/RSSHub/Bing/syndication -> tweet ID'lerinden
        #     yeni paylaşım yakalanır (tek kaynağa bağımlılık biter)
        smart_items: Optional[List[Dict[str, Any]]] = None
        smart_src: Optional[str] = None
        if not profile:
            smart_items, smart_src = self._smart_recent()
            if smart_items:
                result["smart_source"] = smart_src
                ids = [
                    str(i.get("id")) for i in smart_items if i.get("id")
                ]
                if ids:
                    result["post_count"] = result["post_count"] or None
                    result["latest_tweet_id"] = ids[0]

        # 2) Yeni paylasim var mi?
        prev = self._load_state()
        new_post = False
        if profile and prev:
            old_count = prev.get("post_count")
            new_count = profile.get("tweets")
            if (
                old_count is not None
                and new_count is not None
                and new_count > old_count
            ):
                new_post = True
                result["new_post"] = True
                result["new_posts_count"] = new_count - old_count
        elif smart_items and prev and prev.get("last_tweet_id"):
            # ID tabanli kontrol: en yeni ID, bir oncekinden farkli mi?
            ids = [
                str(i.get("id")) for i in smart_items if i.get("id")
            ]
            old_id = str(prev.get("last_tweet_id"))
            if ids and ids[0] != old_id:
                new_post = True
                result["new_post"] = True
                result["new_posts_count"] = (
                    ids.index(old_id) + 1 if old_id in ids else 1
                )

        # 3) Paylasim metnini cek
        #    ONCELIK: Manuel inbox (her zaman calisir - profil kaynagi
        #    kapali olsa bile kullanicinin yapistirdigi metin/URL analiz edilir)
        post_text = self._read_inbox()
        method = "manuel_inbox" if post_text else None

        if not post_text and new_post:
            post_text = self._fetch_posts_text(smart_items=smart_items)
            if post_text:
                method = (
                    f"zekali_zaman_cizelgesi:{smart_src}"
                    if smart_items else "syndication"
                )

        result["method"] = method

        # 4) Hatalari incele
        if post_text:
            errors = self.analyze_text(post_text)
            result["errors"] = errors
            result["post_text"] = post_text   # bildirimde ne yazacagini goster
            if errors:
                self._save_lessons(errors, post_text)
                result["lessons_updated"] = True

        # 5) Yeni paylasim veya hata varsa BILDIRIM GONDER
        if new_post or result["errors"]:
            self._notify(result)
            result["notified"] = True
        elif result.get("post_count") is None and not method:
            # Profil kaynagi ulasilamadi + inbox bos -> kisa bilgi notu
            print(
                "  ⚠️ Profil kaynağına şu an ulaşılamadı. "
                "Yeni paylaşımını bildirmek için: metni veya tweet "
                "linkini data/x_inbox.txt'ye yapıştır."
            )

        # 6) Durumu kaydet
        if profile or (smart_items and result.get("latest_tweet_id")):
            state: Dict[str, Any] = {
                "post_count": profile.get("tweets") if profile else None,
                "followers": profile.get("followers") if profile else None,
                "checked_at": result["checked_at"],
                "last_new_post": (
                    result["checked_at"] if new_post
                    else (prev or {}).get("last_new_post")
                ),
            }
            if profile:
                state["last_tweet_id"] = (prev or {}).get("last_tweet_id")
            if result.get("latest_tweet_id"):
                state["last_tweet_id"] = result["latest_tweet_id"]
            elif smart_items and new_post and prev:
                # yeni paylaşım incelendi -> en yeni ID olarak kaydet
                ids = [
                    str(i.get("id")) for i in smart_items if i.get("id")
                ]
                if ids:
                    state["last_tweet_id"] = ids[0]
            self._save_state(state)

        # Ozet
        if result["new_post"]:
            print(
                f"  🔔 YENİ PAYLAŞIM tespit edildi! "
                f"(toplam {result.get('post_count')} tweet)"
            )
        if result["errors"]:
            hata_sayisi = sum(
                1 for e in result["errors"] if e["severity"] == "HATA"
            )
            print(
                f"  🐛 {len(result['errors'])} sorun bulundu "
                f"({hata_sayisi} hata) - bildirim gönderildi"
            )
            if result.get("lessons_updated"):
                print(
                    "  📚 Dersler kaydedildi → yazı ajanı eğitildi"
                )
        elif result.get("method") == "manuel_inbox":
            print("  ✅ Inbox metni analiz edildi - hata bulunamadı")
        elif not result["new_post"]:
            print("  ✅ Yeni paylasim yok, hesap temiz")

        return result

    # ==================================================================
    # PROFIL + METIN CEKME (API anahtari yok)
    # ==================================================================
    def _fetch_profile(self) -> Optional[Dict[str, Any]]:
        """FxTwitter public API'den profil bilgisi ceker (retry'li).

        Not: FxTwitter profil endpoint'i zaman zaman 404 verebilir
        (kendi backend'lerinde sorun). 2 deneme yapar, olmazsa None.
        """
        if not HAS_REQUESTS:
            return None
        import time

        for attempt in range(2):
            try:
                resp = requests.get(
                    self.PROFILE_URL,
                    headers={"User-Agent": "Mozilla/5.0"},
                    timeout=12,
                )
                if resp.status_code == 200:
                    data = resp.json()
                    user = data.get("user", {})
                    if user:
                        return {
                            "name": user.get("name"),
                            "tweets": user.get("tweets"),
                            "followers": user.get("followers"),
                            "description": user.get("description"),
                        }
                # 404 -> kisa bekle, tekrar dene
                if attempt == 0:
                    time.sleep(3)
            except Exception as exc:  # noqa: BLE001
                logger.debug("Profil alinamadi: %s", exc)
                if attempt == 0:
                    time.sleep(3)
        return None

    def _fetch_tweet_by_url(self, url: str) -> Optional[str]:
        """Tweet URL'sinden metni ceker (FxTwitter status - guvenilir).

        Ornek: https://x.com/koraygetiri/status/123456...
        Kullanici paylasim linkini inbox'a yapistirirsa calisir.
        """
        if not HAS_REQUESTS:
            return None
        try:
            # URL'den /user/status/id ayikla
            m = re.search(
                r"(?:x|twitter)\.com/(\w+)/status/(\d+)", url
            )
            if not m:
                return None
            user, tw_id = m.group(1), m.group(2)

            resp = requests.get(
                f"https://api.fxtwitter.com/{user}/status/{tw_id}",
                headers={"User-Agent": "Mozilla/5.0"},
                timeout=12,
            )
            if resp.status_code != 200:
                return None
            data = resp.json()
            tweet = data.get("tweet", {})
            text = tweet.get("text")
            if text:
                return f"{text}\n\n(kaynak: tweet URL'si ile cekildi)"
            return None
        except Exception as exc:  # noqa: BLE001
            logger.debug("Tweet URL'si cekilemedi: %s", exc)
            return None

    def _smart_recent(
        self, limit: int = 5
    ) -> Tuple[Optional[List[Dict[str, Any]]], Optional[str]]:
        """Akıllı zaman çizelgesi zincirini dener (nitter/RSSHub/Bing/syndication).

        Saglik takibi advanced/x_kaynak.py tarafindan yapilir; burada
        sadece sonuc + kaynak adi doner. Hata durumunda (None, None).
        """
        try:
            from advanced.x_kaynak import get_fetcher

            return get_fetcher().recent_posts(limit=limit)
        except Exception as exc:  # noqa: BLE001
            logger.debug("Akıllı zaman çizelgesi kullanılamadı: %s", exc)
            return None, None

    def _fetch_posts_text(
        self,
        smart_items: Optional[List[Dict[str, Any]]] = None,
    ) -> Optional[str]:
        """Paylasim metinlerini ceker.

        Once akilal zincirden gelen metinler kullanilir; o yoksa
        eski syndication yolu denenir.
        """
        # 1) Akıllı zincir zaten metin getirdiyse onu kullan
        if smart_items:
            texts = [
                i.get("text", "")
                for i in smart_items
                if len(i.get("text", "")) > 30
            ]
            if texts:
                return "\n---\n".join(texts)

        # 2) Kendi zincirimizle dene (yeni paylasim oldugunda)
        items, src = self._smart_recent(limit=5)
        if items:
            texts = [
                i.get("text", "")
                for i in items
                if len(i.get("text", "")) > 30
            ]
            if texts:
                logger.info("Metin kaynağı: %s", src)
                return "\n---\n".join(texts)

        # 3) Son çare: syndication
        if not HAS_REQUESTS:
            return None
        try:
            resp = requests.get(
                self.SYNDICATION_URL + "?showReplies=false",
                headers={
                    "User-Agent": (
                        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                        "Chrome/121.0.0.0 Safari/537.36"
                    ),
                },
                timeout=12,
            )
            if resp.status_code != 200:
                logger.debug(
                    "Syndication HTTP %d (rate-limit olabilir)",
                    resp.status_code,
                )
                return None

            # Tweet metinlerini JSON benzeri yapidan cek
            texts = re.findall(r'"text":"(.*?)"(?:,|})', resp.text)
            if not texts:
                return None

            decoded = []
            for t in texts[:5]:  # Son 5 paylasim
                try:
                    d = t.encode("utf-8").decode("unicode_escape")
                except Exception:  # noqa: BLE001
                    d = t
                # RT/bilgi satirlarini ele
                if len(d) > 30:
                    decoded.append(d)

            return "\n---\n".join(decoded) if decoded else None

        except Exception as exc:  # noqa: BLE001
            logger.debug("Paylasim metni alinamadi: %s", exc)
            return None

    def _read_inbox(self) -> Optional[str]:
        """Kullanicinin inbox'a biraktigi metni veya tweet URL'sini okur.

        Desteklenen 2 format:
        1. Ham metin -> dogrudan analiz edilir
        2. Tweet URL'si (x.com/.../status/...) -> FxTwitter ile
           metin cekilir, sonra analiz edilir
        """
        if not self.inbox_file.exists():
            return None
        try:
            raw = self.inbox_file.read_text(encoding="utf-8").strip()
            if not raw:
                return None

            text = None
            # Tweet URL'si mi?
            if re.search(r"(?:x|twitter)\.com/\w+/status/\d+", raw):
                text = self._fetch_tweet_by_url(raw)
                if text is None:
                    # URL cekilemedi -> URL'yi koru, uyari ver
                    text = (
                        "TWEET URL'Sİ ÇEKİLEMEDİ:\n"
                        f"{raw}\n\n"
                        "(Metni doğrudan yapıştırarak tekrar deneyin)"
                    )
            else:
                text = raw

            if text:
                # Okundu olarak isaretle (tekrar analiz edilmesin)
                done_file = (
                    self.output_dir /
                    f"inbox_islendi_"
                    f"{datetime.now().strftime('%Y%m%d_%H%M')}.txt"
                )
                done_file.write_text(text, encoding="utf-8")
                self.inbox_file.unlink(missing_ok=True)
                return text
        except Exception as exc:  # noqa: BLE001
            logger.debug("Inbox okunamadi: %s", exc)
        return None

    # ==================================================================
    # METIN INCELEMESI (HATA ANALIZI)
    # ==================================================================
    def analyze_text(self, text: str) -> List[Dict[str, Any]]:
        """Paylasim metnini hatalar acisindan inceler."""
        errors: List[Dict[str, Any]] = []
        lines = text.split("\n")
        tweets = self._split_tweets(text)

        for idx, tweet in enumerate(tweets, 1):
            prefix = f"Paylaşım {idx}: " if len(tweets) > 1 else ""

            # 1) KARAKTER SINIRI (X: 280)
            char_count = len(tweet)
            if char_count > 280:
                errors.append({
                    "type": "KARAKTER SINIRI",
                    "severity": "HATA",
                    "detail": (
                        f"{prefix}{char_count} karakter — "
                        f"280 sınırını {char_count - 280} aşıyor!"
                    ),
                    "fix": "Metni kısalt veya thread (zincir) yap.",
                })
            elif char_count > 260:
                errors.append({
                    "type": "SINIRA YAKIN",
                    "severity": "UYARI",
                    "detail": (
                        f"{prefix}{char_count} karakter — "
                        "sınırda, eklemelerde taşabilir."
                    ),
                    "fix": "Birkaç kelime kısalt.",
                })

            # 2) TÜRKÇE KARAKTER / YAZIM HATALARI
            typo_hits = []
            low = tweet.lower()
            for wrong, right in TURKISH_WORDS.items():
                # ASCII hali kullanilmis mi? (ornek: "yatirim" -> "yatırım")
                if wrong != right and re.search(
                    r"\b" + re.escape(wrong) + r"\b", low
                ):
                    typo_hits.append(f"'{wrong}' → '{right}'")
            if typo_hits:
                errors.append({
                    "type": "TÜRKÇE KARAKTER",
                    "severity": "UYARI",
                    "detail": (
                        f"{prefix}Türkçe karakter eksik: "
                        + ", ".join(typo_hits[:4])
                    ),
                    "fix": "Doğru Türkçe karakterleri kullan.",
                })

            # Bilinen yazim hatalari (kelime tabanli)
            yazim_hits = []
            for word in re.findall(r"[a-zA-ZçğıöşüÇĞİÖŞÜ]+", tweet):
                wl = word.lower()
                if wl in TYPOS and TYPOS[wl] != wl:
                    if wl not in [h.split("'")[1] for h in typo_hits]:
                        yazim_hits.append(f"'{word}' → '{TYPOS[wl]}'")
            if yazim_hits:
                errors.append({
                    "type": "YAZIM",
                    "severity": "HATA",
                    "detail": (
                        f"{prefix}Yazım hatası: "
                        + ", ".join(yazim_hits[:3])
                    ),
                    "fix": "Yazımı düzelt.",
                })

            # 3) ETİKET (HASHTAG) KONTROLU
            #    Sayı limiti artık merkezi x_kesif_kurallari modülünde
            #    (en fazla 2 etiket). Burada sadece TEKRAR kontrolü.
            hashtags = re.findall(r"#(\w+)", tweet)
            # Ayni etiket tekrari
            dup_tags = [
                t for t in set(hashtags)
                if hashtags.count(t) > 1
            ]
            if dup_tags:
                errors.append({
                    "type": "TEKRAR EDEN ETİKET",
                    "severity": "HATA",
                    "detail": (
                        f"{prefix}Aynı etiket tekrarlanmış: "
                        + ", ".join(f"#{t}" for t in dup_tags)
                    ),
                    "fix": "Tekrar eden etiketi kaldır.",
                })

            # 4) ETKİLEŞİM KONTROLÜ
            if "?" not in tweet:
                errors.append({
                    "type": "ETKİLEŞİM EKSİK",
                    "severity": "ÖNERİ",
                    "detail": (
                        f"{prefix}Soru yok — yanıt/etkileşim "
                        "tetikleyicisi eksik."
                    ),
                    "fix": "Sonuna kısa bir soru ekle.",
                })

            # Emoji kontrolu
            emoji_pattern = re.compile(
                "[\U0001F300-\U0001FAFF☀-➿]"
            )
            if not emoji_pattern.search(tweet):
                errors.append({
                    "type": "GÖRSEL İLGİ",
                    "severity": "ÖNERİ",
                    "detail": f"{prefix}Emoji yok — akışta kaybolma riski.",
                    "fix": "1-3 emoji ekle (📊🔥💡).",
                })

            # 5) BÜYÜK HARF İSTİSMARI
            letters = [c for c in tweet if c.isalpha()]
            if len(letters) > 20:
                upper_ratio = (
                    sum(1 for c in letters if c.isupper()) / len(letters)
                )
                if upper_ratio > 0.7:
                    errors.append({
                        "type": "BÜYÜK HARF",
                        "severity": "UYARI",
                        "detail": (
                            f"{prefix}Harflerin %{round(upper_ratio * 100)} "
                            "büyük harf — bağırıyor gibi görünür."
                        ),
                        "fix": "Normal cümle düzenine geç.",
                    })

            # 6) ARDIŞIK AYNI KELIME
            words = re.findall(r"\b(\w+)\b", tweet.lower())
            for i in range(len(words) - 2):
                if (
                    words[i] == words[i + 1] == words[i + 2]
                    and len(words[i]) > 2
                ):
                    errors.append({
                        "type": "TEKRAR",
                        "severity": "HATA",
                        "detail": (
                            f"{prefix}'{words[i]}' kelimesi "
                            "3 kez art arda tekrarlanmış."
                        ),
                        "fix": "Tekrarı kaldır.",
                    })
                    break

            # 7) X KEŞİF KURALLARI (merkezi modül: kural 2/3/4/5)
            #    - en fazla 2 etiket
            #    - "takip edin" ricası yok
            #    - niş odak (savaş/jeopolitik vs finans çerçevesi)
            #    - çok kısa + soru/rakamsız metin (kendi analizini ekle)
            try:
                import x_kesif_kurallari as _kesif

                errors.extend(_kesif.kesif_kontrolu(tweet, prefix))
            except Exception:  # noqa: BLE001
                pass

        return errors

    @staticmethod
    def _split_tweets(text: str) -> List[str]:
        """Birden fazla paylasimi ayirir (--- ayirici veya tek metin)."""
        parts = [p.strip() for p in text.split("\n---\n") if p.strip()]
        return parts if parts else [text]

    # ==================================================================
    # DERS KAYDI (YAZMA AJANI EGITIMI)
    # ==================================================================
    def _save_lessons(
        self, errors: List[Dict[str, Any]], text: str
    ) -> None:
        """Bulunan hatalari egitim dosyasina yazar.

        Buyume ajani bu dosyayi okuyup yazma ajanini egitir:
        ayni hatalar sonraki tweet'lerde tekrarlanmaz.
        """
        lessons: Dict[str, Any] = {"rules": [], "history": []}
        if self.lessons_file.exists():
            try:
                lessons = json.loads(
                    self.lessons_file.read_text(encoding="utf-8")
                )
            except Exception:  # noqa: BLE001
                pass

        # Yeni kayit
        record = {
            "at": datetime.now().isoformat(),
            "errors": errors,
            "text_preview": text[:300],
            "error_count": len(errors),
        }
        history = lessons.get("history", [])
        history.append(record)
        lessons["history"] = history[-50:]  # Son 50 kayit

        # Kurallari guncelle (tekrar eden hata tiplerini kurala cevir)
        rules = set(lessons.get("rules", []))
        for e in errors:
            if e["severity"] in ("HATA", "UYARI"):
                rule = f"{e['type']}: {e['fix']}"
                rules.add(rule)
        # En fazla 15 kural tut
        lessons["rules"] = sorted(rules)[:15]
        lessons["updated_at"] = datetime.now().isoformat()

        try:
            self.lessons_file.write_text(
                json.dumps(lessons, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
            logger.info(
                "Yazma egitimi guncellendi: %d kural", len(lessons["rules"])
            )
        except Exception as exc:  # noqa: BLE001
            logger.debug("Dersler kaydedilemedi: %s", exc)

    # ==================================================================
    # BILDIRIM (Windows toast)
    # ==================================================================
    @staticmethod
    def _turkcelestir(metin: str) -> str:
        """ASCII Turkce kelimeleri dogru karakterlere cevirir.

        Ornek: 'yatirim tavsiyesi degildir' -> 'yatirim tavsiyesi degildir'
        """
        def degistir(m: "re.Match[str]") -> str:
            kelime = m.group(0)
            return TYPOS.get(kelime.lower(), kelime)

        return re.sub(r"[A-Za-zçğıöşüÇĞİÖŞÜ]+", degistir, metin)

    def _notify(self, result: Dict[str, Any]) -> None:
        """KISA bildirim: sadece ne yazman gerektigi (Turkce, oz).

        Uzun hata raporu dosyaya yazilir; telefona SADECE duzeltilmis
        tweet metni + en fazla 2 kisa duzeltme notu gider.
        """
        errors = result.get("errors", [])
        hatalar = [e for e in errors if e["severity"] == "HATA"]
        post_text = (result.get("post_text") or "").strip()

        if hatalar:
            baslik = f"✏️ Düzeltmen gereken {len(hatalar)} hata"
        elif result.get("new_post"):
            baslik = "✅ Tweet temiz — paylaşmaya hazır"
        else:
            baslik = "📝 Tweet kontrolü"

        # Metni otomatik Turkcelestir + kisa tut
        metin = self._turkcelestir(post_text) if post_text else ""
        if len(metin) > 800:
            metin = metin[:800].rsplit(" ", 1)[0] + "…"

        satirlar: List[str] = []
        if metin:
            satirlar.append("YAZMAN GEREKEN:")
            satirlar.append(metin)
        if hatalar:
            satirlar.append("")
            for e in hatalar[:2]:
                satirlar.append(f"⚠️ {e['fix'][:80]}")
        if not satirlar:
            satirlar.append(
                "Yeni paylaşım yok. Metni data/x_inbox.txt'ye "
                "yapıştırırsan hemen incelerim."
            )
        metin = "\n".join(satirlar)

        # Sonucu inceleme klasorune de yaz
        try:
            report_path = (
                self.output_dir /
                f"inceleme_{datetime.now().strftime('%Y-%m-%d_%H%M')}.txt"
            )
            report_path.write_text(
                f"{baslik}\n{'='*50}\n{metin}\n\n"
                f"Detayli hatalar:\n"
                + json.dumps(
                    errors, ensure_ascii=False, indent=2
                ),
                encoding="utf-8",
            )
        except Exception:  # noqa: BLE001
            pass

        # TELEFON bildirimi (bulut / ntfy.sh - API anahtari yok)
        try:
            from advanced.telefon_bildirim import send_push

            hata_sayisi = len(
                [e for e in errors if e["severity"] == "HATA"]
            )
            if hata_sayisi:
                tags, oncelik = "bug", 4
            elif result.get("new_post"):
                tags, oncelik = "iphone", 3
            else:
                tags, oncelik = "eyes", 2

            send_push(
                baslik,
                metin,
                tags=tags,
                priority=oncelik,
            )
        except Exception as exc:  # noqa: BLE001
            logger.debug("Telefon bildirimi atlandi: %s", exc)

        # Windows toast bildirimi (varsa ps1)
        ps1 = cfg.BASE_DIR / "x_bildirim.ps1"
        if ps1.exists():
            try:
                subprocess.Popen(
                    [
                        "powershell",
                        "-ExecutionPolicy",
                        "Bypass",
                        "-File",
                        str(ps1),
                        "-Baslik", baslik,
                        "-Metin", metin,
                    ],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
            except Exception as exc:  # noqa: BLE001
                logger.debug("Bildirim gonderilemedi: %s", exc)
        else:
            # Fallback: mevcut bildirim scripti
            ps1_main = cfg.BASE_DIR / "bildirim_goster.ps1"
            if ps1_main.exists():
                try:
                    subprocess.Popen(
                        [
                            "powershell",
                            "-ExecutionPolicy",
                            "Bypass",
                            "-File",
                            str(ps1_main),
                            "-SonucMetni", metin,
                        ],
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                    )
                except Exception as exc:  # noqa: BLE001
                    logger.debug("Bildirim gonderilemedi: %s", exc)

    # ==================================================================
    # DURUM
    # ==================================================================
    def _load_state(self) -> Dict[str, Any]:
        if self.state_file.exists():
            try:
                return json.loads(
                    self.state_file.read_text(encoding="utf-8")
                )
            except Exception:  # noqa: BLE001
                return {}
        return {}

    def _save_state(self, state: Dict[str, Any]) -> None:
        try:
            self.state_file.write_text(
                json.dumps(state, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
        except Exception as exc:  # noqa: BLE001
            logger.debug("Durum kaydedilemedi: %s", exc)


# Global instance
_reviewer: Optional[XPostReviewer] = None


def get_reviewer() -> XPostReviewer:
    """Global inceleme botunu dondurur."""
    global _reviewer
    if _reviewer is None:
        _reviewer = XPostReviewer()
    return _reviewer

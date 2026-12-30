"""
X Zaman Cizelgesi Kaynagi (Smart Timeline Sources)

NEDEN OLUSTURULDU?
---------------------------------
@koraygetiri paylasimlarini cekmek icin tek bir kaynaga bagliydik
(FxTwitter profil). O kaynak bazen 404 verdiginde bot kör kaliyordu.

Bu modul ZEKALI bir zincir kurar:
1. Kaynak listesi (nitter, RSSHub, Bing RSS, syndication, FxTwitter)
2. Her kaynagin basari/basarisizlik skoru tutulur (saglik takibi)
3. Calistirildiginda once EN SAGLIKLI kaynak denenir
4. Basarisiz olursa siradakine gecer, sonucu kaydeder
5. Boylece bir kaynak cokken digeri devreye girer

Ek olarak: Artik tweet ID'leri de takip edilir - sadece sayi degil,
YENİ tweet ID'si gorulurse "yeni paylasim" denir (daha guvenilir).

API ANAHTARI GEREKMEZ.
"""

from __future__ import annotations

import json
import re
import time
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import logging

# Dogrudan calistirildiginda kok dizini yola ekle
if __package__ in (None, ""):
    import sys as _sys

    _sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import config as cfg

logger = logging.getLogger(__name__)

try:
    import requests
    HAS_REQUESTS = True
except ImportError:
    HAS_REQUESTS = False

STATE_FILE = cfg.DATA_DIR / "x_kaynak_durumu.json"
SCREEN_NAME = "koraygetiri"

UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/124.0.0.0 Safari/537.36"
)

# Nitter aynalari (surekli degisir - hepsi denenir)
NITTER_HOSTS = [
    "nitter.net",
    "nitter.poast.org",
    "nitter.privacyredirect.com",
    "nitter.space",
    "nitter.woodland.cafe",
    "nitter.tiekoetter.com",
    "nitter.privacydev.net",
    "nitter.fdn.de",
    "lightbrd.com",
    "nitter.unixfox.eu",
    "nitter.kavin.rocks",
    "nitter.1d4.us",
]

# RSSHub aynalari (Twitter kullanici akisi)
RSSHUB_HOSTS = [
    "rsshub.app",
    "rsshub.rssforever.com",
    "rsshub.feeded.org",
    "rsshub.angry.im",
    "rsshub.top",
]


# ==================================================================
# SAGLIK KAYDI
# ==================================================================
class SourceRegistry:
    """Kaynak sagligini tutar: basari sayisi, son basari, siralama."""

    def __init__(self, path: Path = STATE_FILE):
        self.path = path
        self.data = self._load()

    def _load(self) -> Dict[str, Any]:
        if self.path.exists():
            try:
                return json.loads(self.path.read_text(encoding="utf-8"))
            except Exception:  # noqa: BLE001
                pass
        return {"sources": {}}

    def save(self) -> None:
        try:
            cfg.DATA_DIR.mkdir(parents=True, exist_ok=True)
            self.path.write_text(
                json.dumps(self.data, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
        except Exception as exc:  # noqa: BLE001
            logger.debug("Kaynak durumu yazilamadi: %s", exc)

    def _entry(self, name: str) -> Dict[str, Any]:
        src = self.data.setdefault("sources", {})
        if name not in src:
            src[name] = {
                "ok": 0,
                "fail": 0,
                "last_ok": None,
                "last_fail": None,
                "last_error": "",
            }
        return src[name]

    def record(self, name: str, ok: bool, note: str = "") -> None:
        e = self._entry(name)
        now = datetime.now().isoformat(timespec="seconds")
        if ok:
            e["ok"] += 1
            e["last_ok"] = now
        else:
            e["fail"] += 1
            e["last_fail"] = now
            e["last_error"] = note[:200]
        self.save()

    def score(self, name: str) -> float:
        """Basari orani + tazelik bonusu (0..~1.2)."""
        e = self.data.get("sources", {}).get(name)
        if not e:
            return 0.5  # denememis kaynak = orta sans
        ok, fail = e.get("ok", 0), e.get("fail", 0)
        total = ok + fail
        if total == 0:
            return 0.5
        base = ok / total
        # Son 24 saatte basari varsa bonus
        try:
            last_ok = datetime.fromisoformat(e.get("last_ok") or "")
            if datetime.now() - last_ok < timedelta(hours=24):
                base += 0.2
        except Exception:  # noqa: BLE001
            pass
        # Son 24 saatte basarisizlik varsa ceza
        try:
            last_fail = datetime.fromisoformat(e.get("last_fail") or "")
            if datetime.now() - last_fail < timedelta(hours=6):
                base -= 0.3
        except Exception:  # noqa: BLE001
            pass
        return max(0.0, min(1.5, base))

    def order(self, names: List[str]) -> List[str]:
        """Kaynaklari sagliga gore siralar (en iyi once)."""
        return sorted(names, key=lambda n: self.score(n), reverse=True)

    def report(self) -> str:
        src = self.data.get("sources", {})
        if not src:
            return "Kaynak saglik kaydi yok."
        lines = ["Kaynak sagligi:"]
        for name, e in sorted(
            src.items(), key=lambda x: -self.score(x[0])
        ):
            lines.append(
                f"  {name:22s} basari {e.get('ok', 0):3d} | "
                f"basarisiz {e.get('fail', 0):3d} | skor "
                f"{self.score(name):.2f}"
                + (f" | son hata: {e.get('last_error', '')[:50]}"
                   if e.get("last_error") else "")
            )
        return "\n".join(lines)


# ==================================================================
# KAYNAKLAR
# ==================================================================
def _get(url: str, timeout: int = 10, fmt: str = "text") -> Optional[Any]:
    """Kisa timeout'lu istek. None = basarisiz."""
    if not HAS_REQUESTS:
        return None
    try:
        resp = requests.get(
            url,
            headers={"User-Agent": UA, "Accept-Language": "tr,en;q=0.8"},
            timeout=timeout,
        )
        if resp.status_code != 200:
            return None
        if fmt == "json":
            return resp.json()
        return resp.text
    except Exception:  # noqa: BLE001
        return None


def fetch_profile_fxtwitter() -> Optional[Dict[str, Any]]:
    """FxTwitter profil - tweet sayisi verir (tek guvenilir sayac)."""
    data = _get(
        f"https://api.fxtwitter.com/{SCREEN_NAME}",
        timeout=12, fmt="json",
    )
    if not data:
        return None
    user = data.get("user") or {}
    if not user:
        return None
    return {
        "name": user.get("name"),
        "tweets": user.get("tweets"),
        "followers": user.get("followers"),
        "description": user.get("description"),
    }


def _nitter_texts(host: str) -> Optional[List[Dict[str, Any]]]:
    """Nitter aynasindan son tweet metinlerini + ID'lerini ceker."""
    html = _get(
        f"https://{host}/{SCREEN_NAME}",
        timeout=8,
    )
    if not html or "timeline-item" not in html:
        return None

    items: List[Dict[str, Any]] = []
    # Her tweet blogu
    for m in re.finditer(
        r'<div class="timeline-item".*?</div>\s*</div>\s*</div>',
        html, re.S,
    ):
        block = m.group(0)
        # Metin
        tm = re.search(
            r'<div class="tweet-content[^"]*">(.*?)</div>',
            block, re.S,
        )
        text = ""
        if tm:
            text = re.sub(r"<[^>]+>", "", tm.group(1))
            text = (
                text.replace("&amp;", "&").replace("&lt;", "<")
                .replace("&gt;", ">").replace("&#39;", "'")
                .replace("&quot;", '"').strip()
            )
        # ID / link
        lm = re.search(r'href="/%s/status/(\d+)"' % SCREEN_NAME, block)
        tid = lm.group(1) if lm else None
        if text and len(text) > 15:
            items.append({"id": tid, "text": text})

    return items or None


def _rsshub_texts(host: str) -> Optional[List[Dict[str, Any]]]:
    """RSSHub Twitter akisindan son tweetleri ceker."""
    xml = _get(
        f"https://{host}/twitter/user/{SCREEN_NAME}",
        timeout=8,
    )
    if not xml or "<item" not in xml:
        return None

    items: List[Dict[str, Any]] = []
    for m in re.finditer(r"<item>(.*?)</item>", xml, re.S):
        block = m.group(1)
        tm = re.search(r"<title><!\[CDATA\[(.*?)\]\]></title>", block, re.S) \
            or re.search(r"<title>(.*?)</title>", block, re.S)
        lm = re.search(
            r"<link>.*?/status/(\d+)", block, re.S
        ) or re.search(r"<guid>.*?/status/(\d+)", block, re.S)
        text = (tm.group(1) if tm else "").strip()
        # RSSHub genelde "@kullanici: icerik" formatinda verir
        text = re.sub(r"^@?\w+:\s*", "", text)
        if text and len(text) > 15:
            items.append({"id": lm.group(1) if lm else None, "text": text})

    return items or None


def _bing_texts() -> Optional[List[Dict[str, Any]]]:
    """
    Bing RSS site aramasi -> tweet URL'leri -> FxTwitter ile metin.

    Arama motorlari herkese acik tweet'leri indeksler; bu yoldan
    yeni tweet URL'leri bulunur, metni de guvenilir FxTwitter ceker.
    """
    xml = _get(
        "https://www.bing.com/search"
        f"?q=site%3Ax.com%2F{SCREEN_NAME}%2Fstatus&format=rss&count=20",
        timeout=10,
    )
    if not xml or "<item" not in xml:
        return None

    urls: List[str] = []
    for m in re.finditer(
        r"<link>(https?://(?:x|twitter)\.com/%s/status/\d+)</link>"
        % SCREEN_NAME,
        xml,
    ):
        if m.group(1) not in urls:
            urls.append(m.group(1))

    if not urls:
        return None

    items: List[Dict[str, Any]] = []
    for url in urls[:5]:  # en fazla 5 tweet
        data = _get(
            url.replace("x.com", "api.fxtwitter.com")
               .replace("/status/", "/status/"),
            timeout=10, fmt="json",
        )
        # FxTwitter yolu: api.fxtwitter.com/{user}/status/{id}
        m = re.search(r"/status/(\d+)", url)
        if m:
            data = _get(
                f"https://api.fxtwitter.com/{SCREEN_NAME}/status/{m.group(1)}",
                timeout=10, fmt="json",
            )
        if not data:
            continue
        tweet = data.get("tweet") or {}
        text = tweet.get("text")
        if text and len(text) > 15:
            items.append({"id": str(tweet.get("id") or m.group(1)),
                          "text": text})

    return items or None


def _syndication_texts() -> Optional[List[Dict[str, Any]]]:
    """X syndication endpoint (rate-limit'e takilabilir)."""
    html = _get(
        "https://syndication.twitter.com/srv/timeline-profile"
        f"/screen-name/{SCREEN_NAME}?showReplies=false",
        timeout=10,
    )
    if not html:
        return None
    texts = re.findall(r'"text":"(.*?)"(?:,|})', html)
    ids = re.findall(r'"id_str":"(\d+)"', html)

    items: List[Dict[str, Any]] = []
    for i, t in enumerate(texts[:6]):
        try:
            d = t.encode("utf-8").decode("unicode_escape")
        except Exception:  # noqa: BLE001
            d = t
        if len(d) > 30:
            items.append({
                "id": ids[i] if i < len(ids) else None,
                "text": d,
            })
    return items or None


# ==================================================================
# ZEKALI CEKICI
# ==================================================================
class SmartTimelineFetcher:
    """Saglik bazli sirayla kaynaklari deneyen cekici."""

    # (kaynak_adi, fonksiyon)
    TEXT_SOURCES = [
        ("nitter", lambda: _any_nitter()),
        ("rsshub", lambda: _any_rsshub()),
        ("bing_rss", _bing_texts),
        ("syndication", _syndication_texts),
    ]

    def __init__(self, registry: Optional[SourceRegistry] = None):
        self.registry = registry or SourceRegistry()

    # --- profil (tweet sayaci) ---
    def profile(self) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
        name = "fxtwitter_profile"
        try:
            p = fetch_profile_fxtwitter()
            if p:
                self.registry.record(name, True)
                return p, name
            self.registry.record(name, False, "bos yanit / 404")
        except Exception as exc:  # noqa: BLE001
            self.registry.record(name, False, str(exc))
        return None, None

    # --- paylasim metinleri ---
    def recent_posts(
        self, limit: int = 5
    ) -> Tuple[Optional[List[Dict[str, Any]]], Optional[str]]:
        names = [n for n, _ in self.TEXT_SOURCES]
        funcs = dict(self.TEXT_SOURCES)
        ordered = self.registry.order(names)

        for name in ordered:
            fn = funcs.get(name)
            if not fn:
                continue
            try:
                items = fn()
            except Exception as exc:  # noqa: BLE001
                self.registry.record(name, False, str(exc))
                logger.debug("%s kaynagi hatasi: %s", name, exc)
                continue

            if items:
                self.registry.record(name, True)
                logger.info("Zaman çizelgesi kaynağı: %s (%d tweet)",
                            name, len(items))
                return items[:limit], name

            self.registry.record(name, False, "veri yok / engel")
            # Arka arkaya 3 basarisizlikta biraz bekle
            time.sleep(1)

        return None, None

    # --- tek metin (inbox URL icin) ---
    @staticmethod
    def tweet_by_id(tweet_id: str) -> Optional[str]:
        data = _get(
            f"https://api.fxtwitter.com/{SCREEN_NAME}/status/{tweet_id}",
            timeout=10, fmt="json",
        )
        if not data:
            return None
        tweet = data.get("tweet") or {}
        return tweet.get("text")


def _any_nitter() -> Optional[List[Dict[str, Any]]]:
    """Nitter aynalarini saglik sirasina gore dener."""
    reg = SourceRegistry()
    ordered = reg.order(NITTER_HOSTS)
    for host in ordered[:5]:  # en fazla 5 ayna dene
        try:
            items = _nitter_texts(host)
        except Exception:  # noqa: BLE001
            items = None
        if items:
            reg.record(f"nitter:{host}", True)
            return items
        reg.record(f"nitter:{host}", False, "yanit yok")
    return None


def _any_rsshub() -> Optional[List[Dict[str, Any]]]:
    """RSSHub aynalarini saglik sirasina gore dener."""
    reg = SourceRegistry()
    ordered = reg.order(RSSHUB_HOSTS)
    for host in ordered[:4]:
        try:
            items = _rsshub_texts(host)
        except Exception:  # noqa: BLE001
            items = None
        if items:
            reg.record(f"rsshub:{host}", True)
            return items
        reg.record(f"rsshub:{host}", False, "yanit yok")
    return None


def get_fetcher() -> SmartTimelineFetcher:
    return SmartTimelineFetcher()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    f = get_fetcher()

    print("=" * 62)
    print("1) PROFIL (tweet sayaci)")
    print("=" * 62)
    p, src = f.profile()
    print(f"  {p}  [kaynak: {src}]")

    print()
    print("=" * 62)
    print("2) ZAMAN ÇİZELGESİ (zekalı zincir)")
    print("=" * 62)
    items, src = f.recent_posts(limit=3)
    if items:
        print(f"  Kaynak: {src} | {len(items)} tweet")
        for i, it in enumerate(items, 1):
            print(f"  {i}. [id={it.get('id')}] {it['text'][:110]}")
    else:
        print("  HICBIR KAYNAKTAN veri gelmedi.")

    print()
    print("=" * 62)
    print("3) KAYNAK SAĞLIĞI")
    print("=" * 62)
    print(f.registry.report())

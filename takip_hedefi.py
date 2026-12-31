"""
30 Günlük Hedef Takipçisi (Growth Tracker)

NEDEN OLUSTURULDU?
---------------------------------
Kullanicinin 30 gunluk hedefi:
  - 100 GERCEK ve ilgili takipci
  - Gunde 2 kaliteli gonderi
  - Haftada 2 temettu arastirmasi
  - Haftada 1 anket
  - Haftada 1 eski analiz degerlendirmesi
  - 100 goruntulenme kac profil ziyareti / takipci getiriyor

Bu modul her gun calisir:
  - Takipci sayisini ceker (FxTwitter - gercek sayi, tahmin YOK)
  - Gunluk gonderi sayisini dosyalardan sayar
  - Ilerlemeyi data/takip_hedefi.json'a kaydeder
  - 21:00 ozetine "13/100 takipçi" satirini yazar

Baslangic tarihi: ilk calistirma (otomatik).
"""

from __future__ import annotations

import json
import sys
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent))

import config as cfg

STATE_FILE = cfg.DATA_DIR / "takip_hedefi.json"
TARGET_FOLLOWERS = 100
PERIOD_DAYS = 30
GOAL_POSTS_PER_DAY = 2
GOAL_DIVIDEND_PER_WEEK = 2
GOAL_POLL_PER_WEEK = 1


# ------------------------------------------------------------------
# DURUM
# ------------------------------------------------------------------
def _load() -> Dict[str, Any]:
    if STATE_FILE.exists():
        try:
            return json.loads(STATE_FILE.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            pass
    return {
        "start_date": datetime.now().strftime("%Y-%m-%d"),
        "target": TARGET_FOLLOWERS,
        "snapshots": [],       # [{date, followers, posts_today}]
        "weekly_counts": {},   # {"2026-W01": {"dividend": 0, "poll": 0}}
    }


def _save(state: Dict[str, Any]) -> None:
    try:
        cfg.DATA_DIR.mkdir(parents=True, exist_ok=True)
        STATE_FILE.write_text(
            json.dumps(state, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
    except Exception as exc:  # noqa: BLE001
        print(f"  Takipci durumu yazilamadi: {exc}")


# ------------------------------------------------------------------
# VERİ TOPLAMA
# ------------------------------------------------------------------
def fetch_followers() -> Optional[int]:
    """Gerçek takipçi sayısını çeker (uydurma yok, None = çekilemedi)."""
    # 1) Inceleme botunun son kaydı
    try:
        st = json.loads(
            (cfg.DATA_DIR / "x_inceleme_durumu.json")
            .read_text(encoding="utf-8")
        )
        f = st.get("followers")
        if f is not None:
            return int(f)
    except Exception:  # noqa: BLE001
        pass

    # 2) Dogrudan profil cekimi
    try:
        from advanced.x_kaynak import fetch_profile_fxtwitter

        p = fetch_profile_fxtwitter()
        if p and p.get("followers") is not None:
            return int(p["followers"])
    except Exception:  # noqa: BLE001
        pass
    return None


def count_today_posts() -> int:
    """Bugun uretilen gonderi sayisi (tweet dosyalarindan)."""
    today = datetime.now().strftime("%Y-%m-%d")
    n = 0
    for sub, pat in [
        ("tweet_1_borsa", f"tweet_1_{today}.txt"),
        ("tweet_2_temettu", f"tweet_2_{today}.txt"),
        ("icerik", f"icerik_{today}_*.txt"),
    ]:
        d = cfg.BASE_DIR / "x_paylasim" / sub
        n += len(list(d.glob(pat)))
    return n


def _week_key() -> str:
    y, w, _ = datetime.now().isocalendar()
    return f"{y}-W{w:02d}"


def count_week_content() -> Dict[str, int]:
    """Bu hafta uretilen icerik turlerini sayar."""
    week_start = (datetime.now() - timedelta(
        days=datetime.now().weekday())).strftime("%Y-%m-%d")
    counts = {"dividend": 0, "poll": 0, "education": 0, "analysis": 0}

    icerik_dir = cfg.BASE_DIR / "x_paylasim" / "icerik"
    if icerik_dir.exists():
        for f in icerik_dir.glob("icerik_*.txt"):
            try:
                date_str = f.name.split("_")[1]
                if date_str >= week_start:
                    if "_temettu" in f.name:
                        counts["dividend"] += 1
                    elif "_anket" in f.name:
                        counts["poll"] += 1
                    elif "_egitim" in f.name:
                        counts["education"] += 1
            except Exception:  # noqa: BLE001
                continue

    # Hisse analizleri gunluk pipeline'dan (haftada ~5 gun x 1)
    d = cfg.BASE_DIR / "x_paylasim" / "tweet_1_borsa"
    counts["analysis"] = len([
        f for f in d.glob("tweet_1_*.txt")
        if f.stem.split("_")[-1] >= week_start
    ])
    return counts


# ------------------------------------------------------------------
# ANA KAYIT
# ------------------------------------------------------------------
def record() -> Dict[str, Any]:
    """Bugunu kaydeder ve ozet dondurur."""
    state = _load()
    today = datetime.now().strftime("%Y-%m-%d")

    followers = fetch_followers()
    posts = count_today_posts()

    # Gunluk snapshot (ayni gun tekrar cakilmasin)
    state["snapshots"] = [
        s for s in state.get("snapshots", []) if s.get("date") != today
    ]
    state["snapshots"].append({
        "date": today,
        "followers": followers,
        "posts_today": posts,
        "checked_at": datetime.now().isoformat(timespec="seconds"),
    })
    state["weekly_counts"][_week_key()] = count_week_content()
    _save(state)

    return summarize(state)


def summarize(state: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """İlerleme ozeti."""
    state = state or _load()
    snaps: List[Dict[str, Any]] = state.get("snapshots", [])

    start = state.get("start_date", datetime.now().strftime("%Y-%m-%d"))
    try:
        days_gone = (datetime.now().date()
                     - datetime.fromisoformat(start).date()).days
    except Exception:  # noqa: BLE001
        days_gone = 0
    days_left = max(0, PERIOD_DAYS - days_gone)

    followers_now: Optional[int] = None
    followers_start: Optional[int] = None
    for s in snaps:
        if s.get("followers") is not None:
            if followers_start is None:
                followers_start = s["followers"]
            followers_now = s["followers"]

    # Ilk gercek sayi (snapshot'lar disinda da olabilir)
    if followers_start is None:
        followers_start = state.get("initial_followers")

    target = state.get("target", TARGET_FOLLOWERS)
    week = state.get("weekly_counts", {}).get(_week_key(), {})

    out = {
        "start_date": start,
        "days_gone": days_gone,
        "days_left": days_left,
        "followers": followers_now,
        "followers_start": followers_start,
        "target": target,
        "progress_pct": (
            round(followers_now / target * 100, 1)
            if followers_now is not None and target else None
        ),
        "posts_today": snaps[-1].get("posts_today") if snaps else 0,
        "week": week,
        "goal_posts_per_day": GOAL_POSTS_PER_DAY,
        "goal_dividend_per_week": GOAL_DIVIDEND_PER_WEEK,
        "goal_poll_per_week": GOAL_POLL_PER_WEEK,
    }
    return out


def line() -> str:
    """21:00 ozeti icin tek satirlik ilerleme."""
    s = summarize()
    parts = []
    if s["followers"] is not None:
        parts.append(
            f"👥 Takipçi: {s['followers']}/{s['target']}"
        )
        if s["followers_start"] is not None:
            delta = s["followers"] - s["followers_start"]
            if delta:
                parts.append(f"(başlangıca göre {delta:+d})")
    parts.append(f"📅 {s['days_left']} gün kaldı")
    w = s.get("week", {})
    parts.append(
        f"Bu hafta: analiz {w.get('analysis', 0)} | "
        f"temettü {w.get('dividend', 0)}/"
        f"{GOAL_DIVIDEND_PER_WEEK} | "
        f"anket {w.get('poll', 0)}/{GOAL_POLL_PER_WEEK}"
    )
    return " · ".join(parts)


if __name__ == "__main__":
    r = record()
    print("=" * 56)
    print("30 GUNLUK HEDEF ILERLEMESI")
    print("=" * 56)
    print(f"Baslangic:     {r['start_date']} ({r['days_gone']} gun gecti)")
    print(f"Kalan gun:     {r['days_left']}")
    print(f"Takipçi:       {r['followers']} / {r['target']}"
          + (f"  (%{r['progress_pct']})" if r["progress_pct"] else ""))
    print(f"Bugun gonderi: {r['posts_today']} / {r['goal_posts_per_day']}")
    print(f"Haftalik:      {r['week']}")
    print()
    print("SATIR:", line())

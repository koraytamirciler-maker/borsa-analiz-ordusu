"""
Bulut Gunluk Ozet Bildirimi (21:00 Europe/Istanbul)

KULLANICI AKISI (telefon):
  1) ntfy bildirimi duser -> baslik: hangi icerik + hangi hisse
  2) Mesajin icinde HAZIR TWEET'IN TAM METNI vardir
  3) Metni kopyala -> X'te yapistir -> GRAFIKLE paylas
  4) Grafik: x_paylasim/ klasorunde (grafik_1_*.png / grafik_2_*.png)

GitHub Actions icinde calisir. API ANAHTARI GEREKMEZ.
Ayrıca haftalik duzen (icerik_plani) bugun neyse onu da bildirir.
"""

from __future__ import annotations

import re
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

X_PAYLASIM = ROOT / "x_paylasim"


def _read(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except Exception:  # noqa: BLE001
        return ""


def _ticker(text: str) -> str:
    m = re.search(r"\$\s?([A-Z]{1,6})\b", text)
    if m:
        return m.group(1)
    m = re.search(r"Hisse:\s*\$?([A-Z]{1,6})", text)
    return m.group(1) if m else "?"


def _temiz_tweet(text: str) -> str:
    """Tweet dosyasindan SADECE paylasilabilir metni cikarir.

    Dosyaya sonradan yapisan bloklari atar:
      - 'PAYLASIM BILGISI (X Buyume Ajani)' ve altindaki her sey
      - 'GÜÇLENDİRİLMİŞ TWEET METNI' ipuclari
    """
    if not text:
        return ""
    kesimler = [
        "⚡ PAYLASIM BILGISI",
        "GÜÇLENDİRİLMİŞ TWEET METNİ",
        "💡 İPUÇLARI:",
        "======================================================\n⚡",
    ]
    en_erken = len(text)
    for k in kesimler:
        i = text.find(k)
        if i > 0:
            en_erken = min(en_erken, i)
    text = text[:en_erken]
    # Ayirici ━ satirlarindan sonraki 'hazir giris cumlesi' blogu da
    # ayri bir alternatiftir - ana tweet'ten sonra tek satirlik not olarak kalsin
    return text.strip()


def _plan_satiri() -> str:
    """Haftalik duzenden bugunun icerik turu (icerik_plani)."""
    try:
        from icerik_plani import plan_for

        p = plan_for()
        satir = f"📋 Bugünün planı: {p['type_label']}"
        if p.get("topic"):
            satir += f"\n   Konu: {p['topic']}"
        return satir
    except Exception:  # noqa: BLE001
        return ""


def _icerik_dosyasi() -> Path | None:
    """Haftalik duzen icerik dosyasi (takvim/karne/portfoy/temettu)."""
    today = datetime.now().strftime("%Y-%m-%d")
    d = X_PAYLASIM / "icerik"
    if not d.exists():
        return None
    eslesen = sorted(d.glob(f"icerik_{today}_*.txt"))
    return eslesen[-1] if eslesen else None


def build_message() -> tuple[str, str]:
    """(baslik, mesaj) uretir. Dosya yoksa bos mesaj dondurur.

    Mesaj 3 blokludur:
      OZET  -> secimler + trend + saat
      PLAN  -> haftalik duzen (bugun ne paylasilacak)
      HAZIR -> kopyala-yapistir tweet metinleri
    """
    today = datetime.now().strftime("%Y-%m-%d")
    tr_today = datetime.now().strftime("%d.%m.%Y")

    t1 = _read(X_PAYLASIM / "tweet_1_borsa" / f"tweet_1_{today}.txt")
    t2 = _read(X_PAYLASIM / "tweet_2_temettu" / f"tweet_2_{today}.txt")
    trend = _read(X_PAYLASIM / "trendler" / f"trend_{today}.txt")
    icerik_dosya = _icerik_dosyasi()
    icerik = _read(icerik_dosya) if icerik_dosya else ""

    if not t1 and not t2 and not icerik:
        return "", ""

    parts = []

    # ---------- 1) OZET ----------
    parts.append("—— ÖZET ——")
    if t1:
        tk = _ticker(t1)
        m = re.search(r"Hedef Cikis:\s*\$([\d.,]+)\s*\(%([\d.,]+)", t1)
        hedef = f" → ${m.group(1)} (%{m.group(2)})" if m else ""
        parts.append(f"1️⃣ Borsa: ${tk}{hedef}")
    if t2:
        tk = _ticker(t2)
        yld = ""
        m = re.search(r"Temettu Getirisi:\s*%([\d.,]+)", t2)
        if m:
            yld = f" · verim %{m.group(1)}"
        parts.append(f"2️⃣ Temettü: ${tk}{yld}")
    if trend:
        tl = trend.splitlines()[0].strip() if trend.splitlines() else ""
        tl = re.sub(r"[#=]+\s*", "", tl)[:80]
        if tl:
            parts.append(f"🔥 Trend: {tl}")

    # En uygun paylasim saati
    for src in (t1, t2, icerik):
        m = re.search(
            r"(?:En uygun paylasim|Paylasim saati)[^\d]{0,30}([\d]{1,2}[:.][\d]{2})",
            src, re.I,
        )
        if m:
            parts.append(f"⏰ Paylaşım saati: {m.group(1)}")
            break

    # ---------- 2) PLAN (haftalik duzen) ----------
    plan_satir = _plan_satiri()
    if plan_satir:
        parts.append("")
        parts.append(plan_satir)

    # ---------- 2b) X ZAMAN PLANI (hangi saatte ne yapilacak) ----------
    try:
        from x_zaman_plani import build_kisa_hatirlatma

        _, x_plan = build_kisa_hatirlatma()
        if x_plan:
            parts.append("")
            parts.append("—— X PLANI (bugün ne, hangi saatte) ——")
            parts.append(x_plan)
    except Exception:  # noqa: BLE001
        pass

    # ---------- 2c) ARAŞTIRMA (gunun konulari + hazir fikir) ----------
    try:
        from icerik_aramaci import haberleri_topla, gunun_konulari, \
            KATEGORI_TR

        konular = gunun_konulari(haberleri_topla(), limit=3)
        if konular:
            parts.append("")
            parts.append("—— 🔍 ARAŞTIRMA (günün konuları) ——")
            for k in konular:
                kat = KATEGORI_TR.get(k.get("kategori", "genel"), "PİYASA")
                bas = k["title"]
                if len(bas) > 80:
                    bas = bas[:80].rsplit(" ", 1)[0] + "…"
                parts.append(f"• [{kat}] {bas}")
            parts.append(
                "💡 Hazır fikirler ve tam rapor: yarın 09:00 "
                "bildiriminde gelecek."
            )
    except Exception:  # noqa: BLE001
        pass

    # ---------- 3) HAZIR (kopyala-yapistir) ----------
    parts.append("")
    parts.append("—— HAZIR TWEET (kopyala-yapıştır) ——")

    if icerik and not t1:
        # Haftalik duzen gunu: tek icerik metni yeterli
        metin = _temiz_tweet(icerik)
        # Baslik satirlarini cikar (dosya basligi = ==== satiri)
        metin = re.sub(r"^.*\n={10,}\n", "", metin).strip()
        parts.append(metin)
        if icerik_dosya:
            grafik = icerik_dosya.parent / (
                icerik_dosya.name.replace("icerik_", "grafik_").replace(".txt", ".png")
            )
            if grafik.exists():
                parts.append(f"\n📎 Grafik: {grafik.name}")
    else:
        if t1:
            parts.append("📋 1. TWEET (borsa):")
            parts.append(_temiz_tweet(t1))
            parts.append("")
        if t2:
            parts.append("📋 2. TWEET (temettü):")
            parts.append(_temiz_tweet(t2))

    # Grafik hatirlatmasi
    g1 = X_PAYLASIM / "tweet_1_borsa" / f"grafik_1_{today}.png"
    g2 = X_PAYLASIM / "tweet_2_temettu" / f"grafik_2_{today}.png"
    var_grafikler = [g.name for g in (g1, g2) if g.exists()]
    if var_grafikler and (t1 or t2):
        parts.append("")
        parts.append("📎 Grafikler: " + ", ".join(var_grafikler))

    parts.append("")
    parts.append("Yatırım tavsiyesi değildir.")

    return f"Gün Özeti — {tr_today}", "\n".join(parts)


def main() -> int:
    title, msg = build_message()
    if not msg:
        print("Bugun icin icerik bulunamadi - bildirim gonderilmedi.")
        return 0

    from advanced.telefon_bildirim import send_push, get_subscribe_url

    # Bugunun grafigi (bildirime ek olarak gonderilir)
    today = datetime.now().strftime("%Y-%m-%d")
    gorseller = [
        str(g)
        for g in (
            X_PAYLASIM / "tweet_1_borsa" / f"grafik_1_{today}.png",
            X_PAYLASIM / "tweet_2_temettu" / f"grafik_2_{today}.png",
        )
        if g.exists()
    ]

    # ntfy mesaj limiti ~4KB: uzun tweet metinleri tasinabilir
    if len(msg.encode("utf-8")) > 3900:
        # 1. bildirim: ozet + plan + arastirma
        # 2. bildirim: hazir tweet 1
        # 3. bildirim: hazir tweet 2 (varsa)
        kesim = msg.find("—— HAZIR TWEET")
        ozet = msg[:kesim] if kesim > 0 else msg[:2000]
        hazir = msg[kesim:] if kesim > 0 else ""

        ok = send_push(title, ozet, tags="bar_chart", priority=4,
                       image=gorseller[0] if gorseller else None)

        if hazir:
            # Hazir tweetleri 2. TWEET basindan bol
            i2 = hazir.find("📋 2. TWEET")
            t1_part = hazir[:i2] if i2 > 0 else hazir
            t2_part = hazir[i2:] if i2 > 0 else ""

            ok2 = send_push(
                f"{title} · Hazır Tweet 1",
                t1_part[:3900],
                tags="clipboard",
                priority=4,
                image=gorseller[0] if gorseller else None,
            )
            ok = ok and ok2
            if t2_part:
                ok3 = send_push(
                    f"{title} · Hazır Tweet 2",
                    t2_part[:3900],
                    tags="clipboard",
                    priority=4,
                    image=gorseller[1] if len(gorseller) > 1 else (
                        gorseller[0] if gorseller else None
                    ),
                )
                ok = ok and ok3
    else:
        ok = send_push(title, msg, tags="bar_chart", priority=4,
                       image=gorseller[0] if gorseller else None)

    print(f"Bildirim gonderildi: {ok}")
    print(f"Abonelik: {get_subscribe_url()}")
    print("---")
    print(msg)
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())

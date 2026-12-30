"""
Bulut Gunluk Ozet Bildirimi (21:00 Europe/Istanbul)

GitHub Actions icinde calisir:
- GUNLUK uretilen tweet dosyalarini okur (borsa + temettu hissesi)
- Trend basligini ekler
- En uygun paylasim saatini ekler
- Tumunu ntfy ile telefona gonderir

API ANAHTARI GEREKMEZ.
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


def _first_lines(text: str, n: int = 4) -> str:
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    return " | ".join(lines[:n])


def _ticker(text: str) -> str:
    m = re.search(r"\$\s?([A-Z]{1,6})\b", text)
    if m:
        return m.group(1)
    m = re.search(r"Hisse:\s*\$?([A-Z]{1,6})", text)
    return m.group(1) if m else "?"


def build_message() -> tuple[str, str]:
    """(baslik, mesaj) uretir. Dosya yoksa bos mesaj dondurur."""
    today = datetime.now().strftime("%Y-%m-%d")
    tr_today = datetime.now().strftime("%d.%m.%Y")

    t1 = _read(X_PAYLASIM / "tweet_1_borsa" / f"tweet_1_{today}.txt")
    t2 = _read(X_PAYLASIM / "tweet_2_temettu" / f"tweet_2_{today}.txt")
    trend = _read(X_PAYLASIM / "trendler" / f"trend_{today}.txt")

    if not t1 and not t2:
        return "", ""

    parts = []

    if t1:
        tk = _ticker(t1)
        # Neden secildi / trend giris cumlesi
        why = ""
        m = re.search(
            r"(?:NEDEN SECILDI|📌 Neden:|Neden:)\s*\n?\s*(.{10,220})",
            t1, re.S,
        )
        if m:
            why = " ".join(m.group(1).split())[:200]
        parts.append(f"1️⃣ Borsa hissesi: ${tk}")
        if why:
            parts.append(f"   {why}")

    if t2:
        tk = _ticker(t2)
        yld = ""
        m = re.search(r"Temettu Getirisi:\s*%([\d.,]+)", t2)
        if m:
            yld = f" (getiri %{m.group(1)})"
        parts.append(f"2️⃣ Temettü hissesi: ${tk}{yld}")

    if trend:
        tl = trend.splitlines()[0].strip() if trend.splitlines() else ""
        tl = re.sub(r"[#=]+\s*", "", tl)[:100]
        if tl:
            parts.append(f"🔥 Trend: {tl}")

    # En uygun paylasim saati (tweet dosyasinin sonunda ekli olabilir)
    for src in (t1, t2):
        m = re.search(
            r"(?:En uygun paylasim|Paylasim saati)[^\d]{0,30}([\d]{1,2}[:.][\d]{2})",
            src, re.I,
        )
        if m:
            parts.append(f"⏰ Paylaşım saati: {m.group(1)}")
            break

    parts.append("")
    parts.append("Yatırım tavsiyesi değildir.")

    return f"Gün Özeti — {tr_today}", "\n".join(parts)


def main() -> int:
    title, msg = build_message()
    if not msg:
        print("Bugun icin tweet dosyasi bulunamadi - bildirim gonderilmedi.")
        return 0

    from advanced.telefon_bildirim import send_push, get_subscribe_url

    ok = send_push(title, msg, tags="bar_chart", priority=4)
    print(f"Bildirim gonderildi: {ok}")
    print(f"Abonelik: {get_subscribe_url()}")
    print("---")
    print(msg)
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())

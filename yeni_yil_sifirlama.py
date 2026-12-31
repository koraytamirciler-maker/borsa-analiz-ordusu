"""
Yeni Yil Sifirlama (2027 Baslangic Tabani)

Kullanici istegi: "Bugünden itibaren, yani yeni yıldan itibaren
paylaştıklarımızı baz alacağız; artık eskileri unutalım — hisseleri
ve tutma oranı gibi durumları."

NE YAPAR?
---------------------------------
1. Eski tahminleri 2026 arşivine tasir (hedef_kontrol_arsiv_2026.json)
2. Takip dosyasini sadece 31.12.2026+ kayitlarla sifirlar
   (yeni yil baz tarihi: 2027-01-01 oncesi her sey arsivlenir)
3. Kazanma orani istatistigini sifirlar (arsivlenir)
4. Tekrar calistirilabilir (isaret dosyasi ile)

DOKUNMAZLAR (bilincli):
   - kullanilan_hisseler.json -> 30 gun tekrar yasağı KORUNUR
     (icerik tekrarini onler, yeni yil da olsa)
   - takip_hedefi.json -> 30 gun / 100 takipci hedefi zaten yeni

KULLANIM:
    python yeni_yil_sifirlama.py           # kontrol (dry-run)
    python yeni_yil_sifirlama.py --uygula  # uygula
"""

from __future__ import annotations

import json
import shutil
import sys
from datetime import datetime
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent))

import config as cfg

BASLANGIC = "2027-01-01"          # yeni yil tabani
BUGUN_BAZ = "2026-12-31"          # 31.12 itibariyla paylasilanlar da yeni sayilir
ISARET = cfg.DATA_DIR / "yeni_yil_sifirlama.json"

ARŞİV_DOSYALARI = [
    "hedef_kontrol.json",
    "kazanma_orani.json",
]


def _oku(name: str):
    path = cfg.DATA_DIR / name
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return None


def _yaz(name: str, veri) -> None:
    (cfg.DATA_DIR / name).write_text(
        json.dumps(veri, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def kontrol() -> Dict:  # noqa: F821 - tip icin
    rapor: dict = {"yapildi": ISARET.exists(), "detay": []}

    hedefler = _oku("hedef_kontrol.json") or []
    eski = [
        h for h in hedefler
        if str(h.get("registered_at", ""))[:10] < BUGUN_BAZ
    ]
    yeni = [
        h for h in hedefler
        if str(h.get("registered_at", ""))[:10] >= BUGUN_BAZ
    ]
    rapor["detay"].append(
        f"hedef_kontrol: {len(hedefler)} kayıt → "
        f"{len(eski)} eski (arsiv) + {len(yeni)} yeni (korunacak)"
    )

    kazanma = _oku("kazanma_orani.json") or []
    rapor["detay"].append(f"kazanma_orani: {len(kazanma)} kayıt (sıfırlanacak)")

    return rapor


def uygula() -> None:
    if ISARET.exists():
        print("Zaten uygulanmış (işaret dosyası var) — atlanıyor.")
        return

    # 1) Arsivle (birlestik)
    for name in ARŞİV_DOSYALARI:
        src = cfg.DATA_DIR / name
        if not src.exists():
            continue
        arsiv = cfg.DATA_DIR / f"{name.replace('.json', '')}_arsiv_2026.json"
        try:
            mevcut = json.loads(arsiv.read_text(encoding="utf-8")) \
                if arsiv.exists() else []
        except Exception:  # noqa: BLE001
            mevcut = []
        yeni_veri = _oku(name) or []
        if isinstance(mevcut, list) and isinstance(yeni_veri, list):
            gorulen = {
                (k.get("id"), k.get("ticker"), k.get("date"))
                for k in mevcut if isinstance(k, dict)
            }
            for k in yeni_veri:
                if isinstance(k, dict) and \
                        (k.get("id"), k.get("ticker"), k.get("date")) \
                        not in gorulen:
                    mevcut.append(k)
            arsiv.write_text(
                json.dumps(mevcut, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
        print(f"  ✓ arşiv: {arsiv.name}")

    # 2) hedef_kontrol: sadece 31.12.2026+ kayitlar kalsin
    hedefler = _oku("hedef_kontrol.json") or []
    yeni = [
        h for h in hedefler
        if str(h.get("registered_at", ""))[:10] >= BUGUN_BAZ
    ]
    _yaz("hedef_kontrol.json", yeni)
    print(f"  ✓ hedef_kontrol: {len(hedefler)} → {len(yeni)} kayıt "
          f"(yeni yıl tabanı {BASLANGIC})")

    # 3) Kazanma orani: sifirla
    _yaz("kazanma_orani.json", [])
    print("  ✓ kazanma_orani: sıfırlandı (yeni yıl istatistiği)")

    # 4) Isaret
    ISARET.write_text(
        json.dumps(
            {
                "at": datetime.now().isoformat(timespec="seconds"),
                "baseline": BASLANGIC,
                "note": "Yeni yıl sıfırlaması — eski tahminler arşivde",
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    print(f"Tamamlandı. Taban tarihi: {BASLANGIC}")


if __name__ == "__main__":
    r = kontrol()
    print("KONTROL:")
    for d in r["detay"]:
        print(f"  • {d}")
    if "--uygula" in sys.argv:
        print("\nUYGULANIYOR:")
        uygula()
    else:
        print("\n(Dry-run — uygulamak için: python yeni_yil_sifirlama.py --uygula)")

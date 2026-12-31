"""
Telefon Bildirim Modulu (Cloud Push)

NEDEN OLUSTURULDU?
---------------------------------
Bildirimler sadece PC'de Windows toast olarak gorunuyordu.
Bilgisayar kapaliyken veya disaridakyken kullanici haber alamiyordu.

Bu modul bulut uzerinden telefon bildirimi gonderir.

KULLANILAN SERVIS: ntfy.sh
- Ucretsiz
- API ANAHTARI GEREKTIRMEZ  (sistem gereksinimi: sifir anahtar)
- Hesap acilmaz, kayit olunmaz
- Dogrudan HTTP POST ile calisir
- Telefonda "ntfy" uygulamasi ile konuya abone olunur

KULLANIM:
    from advanced.telefon_bildirim import send_push
    send_push("Hedef Yakalandi", "AAPL hedefine ulasti!")

KUR (bir kez):
    1. Telefona "ntfy" uygulamasini yukle (Play Store / App Store)
    2. Asagidaki adresi ac ve "Subscribe" de
    3. Bitti - artik bildirimler duser
"""

from __future__ import annotations

import json
import random
import string
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Optional

import logging

# Dogrudan calistirildiginda kok dizini yola ekle
if __package__ in (None, ""):
    import sys as _sys

    _sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import config as cfg

logger = logging.getLogger(__name__)

NTFY_SERVER = "https://ntfy.sh"
TOPIC_FILE = cfg.DATA_DIR / "ntfy_konu.txt"
STATE_FILE = cfg.DATA_DIR / "ntfy_durum.json"


def _get_topic() -> str:
    """
    Bildirim konusunu dondurur. Ilk kullanimda rastgele uretir.

    Rastgele uzun konu = kimse tahmin edemez (gizlilik).
    """
    if TOPIC_FILE.exists():
        try:
            topic = TOPIC_FILE.read_text(encoding="utf-8").strip()
            if topic:
                return topic
        except Exception:  # noqa: BLE001
            pass

    # Rastgele, tahmin edilemez konu uret
    word = random.choice([
        "borsa", "getiri", "temettu", "analiz", "sinyal",
        "piyasa", "yatirim", "takip", "goruntu", "izleyici",
    ])
    suffix = "".join(random.choices(string.ascii_lowercase + string.digits, k=8))
    topic = f"koraygetiri-{word}-{suffix}"

    try:
        cfg.DATA_DIR.mkdir(parents=True, exist_ok=True)
        TOPIC_FILE.write_text(topic, encoding="utf-8")
    except Exception as exc:  # noqa: BLE001
        logger.debug("Konu dosyasi yazilamadi: %s", exc)

    return topic


def get_subscribe_url() -> str:
    """Telefon kurulumu icin abone olma adresi."""
    return f"{NTFY_SERVER}/{_get_topic()}"


def send_push(
    title: str,
    message: str,
    tags: Any = "chart_with_upwards_trend",
    priority: int = 3,
    timeout: int = 10,
    image: Optional[str] = None,
) -> bool:
    """
    Telefona bulut uzerinden bildirim gonderir.

    Parametreler:
    - title:    Baslik (max ~70 karakter onerilir)
    - message:  Icerik (TAM TURKCE)
    - tags:     Emoji etiketi (ntfy emoji kodu) - string VEYA liste
    - priority: 1=dusuk, 3=normal, 5=yuksek (acil)
    - timeout:  HTTP zaman asimi (saniye)
    - image:    Grafik dosyasi yolu (png/jpg) - bildirime ek olarak gonderilir

    Donen: True = gonderildi, False = basarisiz
    """
    topic = _get_topic()
    url = f"{NTFY_SERVER}/{topic}"

    # Baslik/icerik temizligi
    title = (title or "Borsa Ajan Sistemi").strip()[:100]
    message = (message or "").strip()[:4000]
    if not message:
        return False

    # Etiket: liste/tuple gelirse virgulle birlestir (ntfy formati)
    if isinstance(tags, (list, tuple)):
        tags = ",".join(str(t) for t in tags if t)

    # --- GRAFIK EKLI bildirim: govde = resim, metin query parametresi ---
    img_path = Path(image) if image else None
    if img_path is not None and img_path.exists():
        import mimetypes
        from urllib.parse import quote

        q = (
            f"?title={quote(title)}"
            f"&message={quote(message)}"
            f"&tags={quote(str(tags))}"
            f"&priority={priority}"
        )
        headers = {
            "Filename": img_path.name.encode("utf-8"),
            "Content-Type": (
                mimetypes.guess_type(img_path.name)[0] or "image/png"
            ).encode("ascii"),
        }
        req = urllib.request.Request(
            url + q,
            data=img_path.read_bytes(),
            headers=headers,
            method="POST",
        )
    else:
        # --- Duz metin bildirimi ---
        headers = {
            "Title": title.encode("utf-8"),
            "Tags": tags.encode("ascii", "ignore") or b"chart_with_upwards_trend",
            "Priority": str(priority).encode("ascii"),
            "Content-Type": "text/plain; charset=utf-8",
        }
        req = urllib.request.Request(
            url,
            data=message.encode("utf-8"),
            headers=headers,
            method="POST",
        )

    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            ok = 200 <= resp.status < 300
            if ok:
                logger.info("Telefon bildirimi gonderildi: %s", title)
                _save_state(True, title)
            else:
                logger.warning("ntfy HTTP %s", resp.status)
            return ok
    except urllib.error.HTTPError as exc:
        logger.warning("ntfy HTTP hatasi: %s", exc.code)
        _save_state(False, title)
        return False
    except Exception as exc:  # noqa: BLE001
        # Internet yok / yasak - sessizce gec, PC bildirimi calisir
        logger.debug("Telefon bildirimi gonderilemedi: %s", exc)
        _save_state(False, title)
        return False


def _save_state(ok: bool, title: str) -> None:
    """Son gonderim durumu (tekrar deneme / test icin)."""
    try:
        from datetime import datetime

        data = {}
        if STATE_FILE.exists():
            try:
                data = json.loads(STATE_FILE.read_text(encoding="utf-8"))
            except Exception:  # noqa: BLE001
                data = {}
        data["last_ok"] = ok
        data["last_title"] = title
        data["last_at"] = datetime.now().isoformat(timespec="seconds")
        data["topic"] = _get_topic()
        data["subscribe_url"] = get_subscribe_url()
        STATE_FILE.write_text(
            json.dumps(data, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
    except Exception:  # noqa: BLE001
        pass


def send_both(
    title: str,
    message: str,
    ps1: Optional[str] = None,
    ps1_args: Optional[list] = None,
    tags: str = "chart_with_upwards_trend",
    priority: int = 3,
) -> bool:
    """
    PC + telefon bildirimini birlikte gonderir.

    ps1: Windows toast scripti (istege bagli)
    """
    # 1) Telefon (bulut)
    phone_ok = send_push(title, message, tags=tags, priority=priority)

    # 2) PC toast
    if ps1:
        try:
            import subprocess

            cmd = [
                "powershell", "-ExecutionPolicy", "Bypass",
                "-File", str(ps1),
                "-Baslik", title,
                "-Metin", message,
            ]
            if ps1_args:
                cmd.extend(ps1_args)
            subprocess.Popen(
                cmd,
                creationflags=getattr(subprocess, "DETACHED_PROCESS", 0),
            )
        except Exception as exc:  # noqa: BLE001
            logger.debug("PC bildirimi gonderilemedi: %s", exc)

    return phone_ok


# ---------------------------------------------------------------
# CLI: elle test / abone adresini gosterme
# ---------------------------------------------------------------
if __name__ == "__main__":
    import sys

    logging.basicConfig(level=logging.INFO)

    if len(sys.argv) > 1 and sys.argv[1] == "adres":
        print("Telefon kurulumu icin bu adresi ac:")
        print(get_subscribe_url())
        print()
        print("1) ntfy uygulamasini yukle")
        print("2) Adresi ac ve Subscribe'a bas")
        print("3) Bitti!")
    else:
        baslik = sys.argv[1] if len(sys.argv) > 1 else "Test Bildirimi"
        metin = (
            sys.argv[2] if len(sys.argv) > 2
            else "Telefon bildirimi calisiyor. Borsa Ajan Sistemi baglandi."
        )
        sonuc = send_push(baslik, metin, priority=5)
        print(f"Gonderildi: {sonuc}")
        print(f"Abone adresi: {get_subscribe_url()}")

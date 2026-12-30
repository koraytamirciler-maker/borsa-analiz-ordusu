"""
Fiyat Alarm Ajani (Price Alert Agent)

NEDEN OLUSTURULDU?
---------------------------------
Sistem gunde 1-2 kez calisiyordu. Hisse gun icinde sert hareket
yaparsa kullanici haber alamiyordu.

Bu ajan SAATLIK calisir ve:
- Izlenen hisselerin (aktif hedefler + gunun secimleri) fiyatini
  gercek kaynaklardan tazeler
- Onceki kontrole gore %N+ hareket varsa BILDIRIR (PC + telefon)
- Hedef fiyata yaklasma / asma durumunu da haber verir

VERI: advanced/price_engine.py (4-5 bagimsiz kaynak, teyitli)
UYDURMA FIYAT: asla kullanilmaz
"""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

import logging

# Dogrudan calistirildiginda kok dizini yola ekle
if __package__ in (None, ""):
    import sys as _sys

    _sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import config as cfg

logger = logging.getLogger(__name__)

STATE_FILE = cfg.DATA_DIR / "fiyat_alarm.json"

# Varsayilan esikler (%)
DEFAULT_UP_PCT = 5.0    # %5 yukari hareket -> alarm
DEFAULT_DOWN_PCT = 5.0  # %5 asagi hareket -> alarm
NEAR_TARGET_PCT = 1.0   # hedefe %1 kaldi -> alarm


class PriceAlertAgent:
    """Izlenen hisselerde ani hareketleri yakalar ve bildirir."""

    def __init__(
        self,
        up_pct: float = DEFAULT_UP_PCT,
        down_pct: float = DEFAULT_DOWN_PCT,
    ):
        self.up_pct = up_pct
        self.down_pct = down_pct
        self.state_file = STATE_FILE

    # ------------------------------------------------------------------
    # IZLENECEK HISSLER
    # ------------------------------------------------------------------
    def _watched_tickers(self) -> List[str]:
        """Aktif hedefler + gunun secilen hisseleri."""
        tickers: List[str] = []

        # 1) Aktif hedefler (target_checker)
        try:
            from advanced.target_checker import TargetChecker

            for t in TargetChecker().get_active_targets():
                tk = t.get("ticker", "")
                if tk:
                    tickers.append(tk)
        except Exception as exc:  # noqa: BLE001
            logger.debug("Hedefler alinamadi: %s", exc)

        # 2) Bugunun tweet'lerindeki hisseler
        try:
            import re

            today = datetime.now().strftime("%Y-%m-%d")
            for sub in ("tweet_1_borsa", "tweet_2_temettu"):
                d = cfg.BASE_DIR / "x_paylasim" / sub
                for f in d.glob(f"*{today}*.txt"):
                    try:
                        text = f.read_text(encoding="utf-8", errors="ignore")
                    except Exception:  # noqa: BLE001
                        continue
                    for m in re.finditer(r"\$([A-Z]{1,5})\b", text):
                        tickers.append(m.group(1))
        except Exception as exc:  # noqa: BLE001
            logger.debug("Tweet hisseleri okunamadi: %s", exc)

        # Tekrarlari temizle, sirayi koru
        seen = set()
        ordered = []
        for t in tickers:
            if t not in seen:
                seen.add(t)
                ordered.append(t)
        return ordered[:30]  # makul ust sinir

    # ------------------------------------------------------------------
    # DURUM
    # ------------------------------------------------------------------
    def _load_state(self) -> Dict[str, Any]:
        if self.state_file.exists():
            try:
                return json.loads(self.state_file.read_text(encoding="utf-8"))
            except Exception:  # noqa: BLE001
                pass
        return {"prices": {}, "alerted": {}}

    def _save_state(self, state: Dict[str, Any]) -> None:
        try:
            cfg.DATA_DIR.mkdir(parents=True, exist_ok=True)
            self.state_file.write_text(
                json.dumps(state, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
        except Exception as exc:  # noqa: BLE001
            logger.debug("Alarm durumu kaydedilemedi: %s", exc)

    # ------------------------------------------------------------------
    # ANA KONTROL
    # ------------------------------------------------------------------
    def check(self) -> Dict[str, Any]:
        """
        Tum izlenen hisseleri kontrol eder.

        Donen dict:
        - checked: kac hisse kontrol edildi
        - alerts:  olusan alarmlar (list of dict)
        """
        from advanced.price_engine import get_price_engine

        engine = get_price_engine()
        state = self._load_state()
        prices: Dict[str, Any] = state.setdefault("prices", {})
        alerted: Dict[str, Any] = state.setdefault("alerted", {})

        tickers = self._watched_tickers()
        alerts: List[Dict[str, Any]] = []
        checked = 0

        for tk in tickers:
            try:
                data = engine.get_verified_price(tk)
            except Exception as exc:  # noqa: BLE001
                logger.debug("%s fiyat alinamadi: %s", tk, exc)
                continue

            price = float(data.get("price", 0) or 0)
            if price <= 0:
                continue
            checked += 1

            prev = prices.get(tk, {})
            prev_price = float(prev.get("price", 0) or 0)
            entry = float(prev.get("entry", 0) or 0)

            # Onceki fiyat yoksa sadece kaydet
            if prev_price <= 0:
                prices[tk] = {
                    "price": price,
                    "ts": datetime.now().isoformat(timespec="seconds"),
                    "entry": entry,
                }
                continue

            change = ((price - prev_price) / prev_price) * 100
            since_entry = (
                ((price - entry) / entry) * 100 if entry > 0 else None
            )

            # --- ALARM KOSELLERI ---
            reason = None
            if change >= self.up_pct:
                reason = (
                    f"📈 ${tk} %{change:+.1f} yükseldi "
                    f"(${prev_price:.2f} → ${price:.2f})"
                )
            elif change <= -self.down_pct:
                reason = (
                    f"📉 ${tk} %{change:+.1f} düştü "
                    f"(${prev_price:.2f} → ${price:.2f})"
                )
            elif entry > 0:
                # Hedefe yaklasma
                target = float(prev.get("target", 0) or 0)
                if target > 0:
                    gap = ((target - price) / target) * 100
                    if 0 <= gap <= NEAR_TARGET_PCT:
                        reason = (
                            f"🎯 ${tk} hedefe çok yakın! "
                            f"${price:.2f} / hedef ${target:.2f} "
                            f"(kalan %{gap:.1f})"
                        )

            if reason:
                # Ayni alarm 6 saatte bir tekrar gonderilmesin
                last = alerted.get(tk, "")
                try:
                    last_dt = datetime.fromisoformat(last)
                    if (datetime.now() - last_dt).total_seconds() < 6 * 3600:
                        reason = None
                except Exception:  # noqa: BLE001
                    pass

            if reason:
                alerts.append({
                    "ticker": tk,
                    "price": price,
                    "prev_price": prev_price,
                    "change_pct": round(change, 2),
                    "since_entry_pct": (
                        round(since_entry, 2) if since_entry is not None else None
                    ),
                    "message": reason,
                })
                alerted[tk] = datetime.now().isoformat(timespec="seconds")

            # Guncel fiyat + hedefi sakla
            prices[tk] = {
                "price": price,
                "ts": datetime.now().isoformat(timespec="seconds"),
                "entry": entry or price,
                "target": float(prev.get("target", 0) or 0),
            }

        self._save_state(state)

        logger.info(
            "Fiyat alarm: %d hisse kontrol edildi, %d alarm",
            checked, len(alerts),
        )
        return {"checked": checked, "alerts": alerts}

    # ------------------------------------------------------------------
    # BILDIRIM
    # ------------------------------------------------------------------
    def notify(self, result: Dict[str, Any]) -> int:
        """Alarmlari PC + telefona gonderir. Gonderilen sayiyi dondurur."""
        alerts = result.get("alerts", [])
        if not alerts:
            return 0

        sent = 0
        for a in alerts:
            baslik = "Fiyat Alarmı"
            metin = a.get("message", "")

            # Telefon (bulut)
            try:
                from advanced.telefon_bildirim import send_push

                yukari = a.get("change_pct", 0) > 0
                if "🎯" in metin:
                    tags, oncelik = "dart", 5
                elif yukari:
                    tags, oncelik = "chart_with_upwards_trend", 4
                else:
                    tags, oncelik = "chart_with_downwards_trend", 4

                if send_push(baslik, metin, tags=tags, priority=oncelik):
                    sent += 1
            except Exception as exc:  # noqa: BLE001
                logger.debug("Telefon alarmi yok: %s", exc)

            # PC toast
            try:
                import subprocess

                ps1 = cfg.BASE_DIR / "x_bildirim.ps1"
                if ps1.exists():
                    subprocess.Popen(
                        [
                            "powershell", "-ExecutionPolicy", "Bypass",
                            "-File", str(ps1),
                            "-Baslik", baslik,
                            "-Metin", metin,
                        ],
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                    )
            except Exception as exc:  # noqa: BLE001
                logger.debug("PC alarmi yok: %s", exc)

        return sent

    # ------------------------------------------------------------------
    # EL LE KULLANIM
    # ------------------------------------------------------------------
    def add_watch(self, ticker: str, entry: float, target: float = 0.0) -> None:
        """Bir hisseyi izleme listesine el ile ekler."""
        state = self._load_state()
        prices = state.setdefault("prices", {})
        prices[ticker.upper()] = {
            "price": 0.0,
            "ts": "",
            "entry": float(entry or 0),
            "target": float(target or 0),
        }
        self._save_state(state)

    def status(self) -> str:
        """Izleme listesi ozeti."""
        state = self._load_state()
        prices = state.get("prices", {})
        if not prices:
            return "Izlenen hisse yok."
        lines = ["Izlenen hisseler:"]
        for tk, v in sorted(prices.items()):
            p = v.get("price", 0) or 0
            e = v.get("entry", 0) or 0
            t = v.get("target", 0) or 0
            delta = f" (%{((p-e)/e)*100:+.1f} girişe göre)" if e > 0 and p > 0 else ""
            tgt = f" | hedef ${t:.2f}" if t > 0 else ""
            lines.append(f"  ${tk}: ${p:.2f}{delta}{tgt}")
        return "\n".join(lines)


def get_price_alert_agent() -> PriceAlertAgent:
    """Tekil instance."""
    return PriceAlertAgent()


if __name__ == "__main__":
    import sys

    logging.basicConfig(level=logging.INFO)
    agent = get_price_alert_agent()

    if len(sys.argv) > 1 and sys.argv[1] == "ekle":
        # python advanced/fiyat_alarm.py ekle AAPL 338 410
        agent.add_watch(sys.argv[2], float(sys.argv[3]),
                        float(sys.argv[4]) if len(sys.argv) > 4 else 0)
        print("Eklendi.")
    else:
        print(agent.status())
        res = agent.check()
        n = agent.notify(res)
        print(f"Kontrol: {res['checked']} hisse, "
              f"{len(res['alerts'])} alarm, {n} bildirim gonderildi")
        for a in res["alerts"]:
            print("  " + a["message"])

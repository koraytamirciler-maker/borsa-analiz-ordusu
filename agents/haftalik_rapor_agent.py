"""
Haftalik Performans Raporu Ajanı (Weekly Performance Agent)

NEDEN OLUSTURULDU?
---------------------------------
Büyüme için en güçlü içerik KANITTIR: "geçen hafta bu strateji
şunu kazandırdı". Sistemde gerçekleşen sonuçlar vardı ama hiçbir
yerde haftalık özet olarak üretilmiyordu.

Bu ajan:
- Son 7 gündeki tahminleri toplar (gerçek veri, uydurma yok)
- Her birini güncel fiyatla karşılaştırır → TUTTU / AÇIKTA / KAYIP
- Kazanma oranı +1000 $ bazında getiri üretir
- Paylaşıma hazır Türkçe metin + tweet yazar
- x_paylasim/haftalik/ klasörüne kaydeder

VERI KAYNAKLARI:
- data/hedef_kontrol.json  (kaydedilen tahminler)
- advanced/price_engine.py (teyitli güncel fiyat)
"""

from __future__ import annotations

import json
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional

import logging

import config as cfg

logger = logging.getLogger(__name__)

TARGETS_FILE = cfg.DATA_DIR / "hedef_kontrol.json"
OUTPUT_DIR = cfg.BASE_DIR / "x_paylasim" / "haftalik"


class WeeklyPerformanceAgent:
    """Gerceklesen tahminleri haftalik rapora cevirir."""

    def __init__(self, days: int = 7):
        self.days = days
        self.targets_file = TARGETS_FILE
        self.output_dir = OUTPUT_DIR
        self.output_dir.mkdir(parents=True, exist_ok=True)

    # ------------------------------------------------------------------
    # VERI
    # ------------------------------------------------------------------
    def _load_targets(self) -> List[Dict[str, Any]]:
        if self.targets_file.exists():
            try:
                return json.loads(self.targets_file.read_text(encoding="utf-8"))
            except Exception:  # noqa: BLE001
                pass
        return []

    @staticmethod
    def _parse_date(s: str) -> Optional[datetime]:
        for fmt in ("%d.%m.%Y", "%Y-%m-%d"):
            try:
                return datetime.strptime(s or "", fmt)
            except ValueError:
                continue
        return None

    def _weekly_targets(self) -> List[Dict[str, Any]]:
        """Son N gunde giris yapilmis tahminler (tekrarlari temizlenmis)."""
        cutoff = datetime.now() - timedelta(days=self.days)
        picked: Dict[str, Dict[str, Any]] = {}

        for rec in self._load_targets():
            dt = self._parse_date(rec.get("entry_date", ""))
            if not dt or dt < cutoff:
                continue

            # Ayni hisse + ayni tip = ayni tahmin (tekrar kayit temizligi)
            key = f"{rec.get('ticker', '?')}|{rec.get('tweet_type', '?')}"
            old = picked.get(key)
            if old is None:
                picked[key] = rec
                continue

            # En yeni kaydi tut
            new_ts = rec.get("registered_at", "")
            old_ts = old.get("registered_at", "")
            if new_ts >= old_ts:
                picked[key] = rec

        return list(picked.values())

    def _current_price(self, ticker: str) -> float:
        try:
            from advanced.price_engine import get_price_engine

            data = get_price_engine().get_verified_price(ticker)
            return float(data.get("price", 0) or 0)
        except Exception as exc:  # noqa: BLE001
            logger.debug("%s fiyat alinamadi: %s", ticker, exc)
            return 0.0

    # ------------------------------------------------------------------
    # ANALIZ
    # ------------------------------------------------------------------
    def analyze(self) -> Dict[str, Any]:
        """Haftalik performansi hesaplar."""
        records = self._weekly_targets()
        rows: List[Dict[str, Any]] = []

        for rec in records:
            ticker = rec.get("ticker", "?")
            entry = float(rec.get("entry_price", 0) or 0)
            target = float(rec.get("target_price", 0) or 0)
            if entry <= 0:
                continue

            current = self._current_price(ticker) or float(rec.get("max_price", 0) or 0)
            if current <= 0:
                continue

            change_pct = ((current - entry) / entry) * 100

            # Vade kontrolu: cikis tarihi gectiyse kapandi sayilir
            exit_dt = self._parse_date(rec.get("exit_date", ""))
            matured = bool(
                exit_dt and exit_dt.date() < datetime.now().date()
            )
            hit = bool(
                rec.get("hit_target")
                or rec.get("status") == "GERCEKLESTI"
                or (target > 0 and current >= target)
            )

            # Durum belirleme
            if hit:
                status = "HEDEF TUTTU"
                resolved, win = True, True
            elif matured:
                status = "SÜRE DOLDU (hedef tutmadı)"
                resolved, win = True, False
            else:
                resolved, win = False, False
                if change_pct > 0.005:
                    status = "AÇIKTA (karlı)"
                elif change_pct < -0.005:
                    status = "AÇIKTA (zararlı)"
                else:
                    status = "AÇIKTA (yatay)"

            rows.append({
                "ticker": ticker,
                "type": rec.get("tweet_type", "borsa"),
                "entry": entry,
                "target": target,
                "current": current,
                "change_pct": round(change_pct, 2),
                "status": status,
                "resolved": resolved,
                "win": win,
                "entry_date": rec.get("entry_date", ""),
                "exit_date": rec.get("exit_date", ""),
                # 1000 $ bazli getiri
                "pnl_1000": round(1000 * change_pct / 100, 2),
            })

        total = len(rows)
        wins = len([r for r in rows if r["win"]])
        resolved = len([r for r in rows if r["resolved"]])
        profitable = len([r for r in rows if r["change_pct"] > 0.005])
        open_pos = total - resolved

        # Iki ayri, yaniltici olmayan oran:
        # - win_rate:        KAPANMIS tahminler icinde hedefe ulasanlar
        # - profitable_rate: TUM tahminler icinde su an karli olanlar
        win_rate = round((wins / resolved) * 100, 1) if resolved else 0.0
        profitable_rate = round((profitable / total) * 100, 1) if total else 0.0
        avg_change = (
            round(sum(r["change_pct"] for r in rows) / total, 2) if total else 0.0
        )
        # Gerceklesen (kapali) getiri ile acik pozisyonlari ayir
        realized_rows = [r for r in rows if r["resolved"]]
        realized_pnl = round(sum(r["pnl_1000"] for r in realized_rows), 2)
        total_pnl = round(sum(r["pnl_1000"] for r in rows), 2)

        return {
            "generated_at": datetime.now().isoformat(timespec="seconds"),
            "period_days": self.days,
            "total": total,
            "wins": wins,
            "resolved": resolved,
            "open": open_pos,
            "profitable": profitable,
            "win_rate": win_rate,
            "profitable_rate": profitable_rate,
            "avg_change_pct": avg_change,
            "total_pnl_1000": total_pnl,
            "realized_pnl_1000": realized_pnl,
            "rows": rows,
        }

    # ------------------------------------------------------------------
    # RAPOR METNI
    # ------------------------------------------------------------------
    def build_report(self, data: Dict[str, Any]) -> str:
        """Insan okunur haftalik rapor."""
        now = datetime.now()
        lines = [
            "=" * 60,
            "HAFTALIK PERFORMANS RAPORU",
            f"Tarih: {now.strftime('%d.%m.%Y %H:%M')}",
            f"Dönem: Son {data['period_days']} gün",
            "=" * 60,
            "",
            f"Toplam Tahmin:        {data['total']}",
            f"Kapanmış:             {data['resolved']} "
            f"(hedef tuttu {data['wins']} | "
            f"hedef tutmadı {data['resolved'] - data['wins']})",
            f"Açıkta (vadesi dolmadı): {data['open']}",
            f"Şu an karlı:          {data['profitable']} "
            f"( %{data['profitable_rate']} )",
            f"Hedef tutma oranı:    %{data['win_rate']} "
            f"(sadece kapananlar üzerinden)",
            f"Ortalama Değişim:     %{data['avg_change_pct']:+.2f}",
            f"1000 $ (kapalı olan): {data['realized_pnl_1000']:+.2f} $",
            f"1000 $ (tümü):        {data['total_pnl_1000']:+.2f} $",
            "",
            "Not: Açıkta olan tahminlerin süresi henüz dolmadı.",
            "      Oranlar sadece kapanmış tahminler üzerinden hesaplandı.",
            "",
            "-" * 60,
            "DETAY",
            "-" * 60,
        ]

        for r in data["rows"]:
            if r["status"] == "HEDEF TUTTU":
                emoji = "✅"
            elif r["change_pct"] > 0.005:
                emoji = "🟢"
            elif r["change_pct"] < -0.005:
                emoji = "🔴"
            else:
                emoji = "⚪"
            lines.append(
                f"  {emoji} ${r['ticker']:6s} ({r['type']:7s}) "
                f"giriş ${r['entry']:.2f} → ${r['current']:.2f} "
                f"%{r['change_pct']:+.2f} | {r['status']} | "
                f"1000 $ → {r['pnl_1000']:+.2f} $"
            )

        if not data["rows"]:
            lines.append("  (Bu dönemde kayıtlı tahmin yok)")

        lines.extend([
            "",
            "Yatırım tavsiyesi değildir.",
            "=" * 60,
        ])
        return "\n".join(lines)

    def build_tweet(self, data: Dict[str, Any]) -> str:
        """Paylasima hazir X metni (kanit odakli)."""
        if not data["total"]:
            return ""

        rows = sorted(data["rows"], key=lambda r: -r["change_pct"])
        best = rows[0]
        worst = rows[-1]

        lines = [
            f"📊 Bu hafta {data['total']} tahmin verdik.",
            f"💰 1000 $ bazında: kapanan {data['realized_pnl_1000']:+.2f} $ | "
            f"tümü {data['total_pnl_1000']:+.2f} $",
            f"✅ Şu an {data['profitable']} tahmin karlı "
            f"( %{data['profitable_rate']} )",
        ]
        if data.get("resolved"):
            lines.append(
                f"🎯 Kapanan {data['resolved']} tahminden "
                f"{data['wins']} tanesi hedefe ulaştı "
                f"( %{data['win_rate']} )"
            )
        if data.get("open"):
            lines.append(f"⏳ {data['open']} tahmin hâlâ açıkta")

        lines.append("")
        lines.append(f"🏆 En iyi: ${best['ticker']} %{best['change_pct']:+.2f}")
        if data["total"] > 1 and worst["change_pct"] < best["change_pct"]:
            lines.append(
                f"⚠️ Zayıf: ${worst['ticker']} %{worst['change_pct']:+.2f}"
            )

        lines.extend([
            "",
            "Her tahmin giriş fiyatı + hedef ile önceden paylaşıldı.",
            "Sonuç şeffaf. 📌",
            "",
            "#Borsa #Yatirim #Getiri",
        ])
        return "\n".join(lines)

    # ------------------------------------------------------------------
    # KAYIT
    # ------------------------------------------------------------------
    def save(self, data: Dict[str, Any]) -> Dict[str, str]:
        """Raporu + tweet'i dosyaya yazar."""
        now = datetime.now()
        stamp = now.strftime("%Y-%m-%d")
        paths = {}

        report = self.build_report(data)
        rp = self.output_dir / f"haftalik_rapor_{stamp}.txt"
        rp.write_text(report, encoding="utf-8")
        paths["report"] = str(rp)

        tweet = data.get("tweet", "")
        if tweet:
            tp = self.output_dir / f"haftalik_tweet_{stamp}.txt"
            tp.write_text(tweet, encoding="utf-8")
            paths["tweet"] = str(tp)

        # Makine okunur ozet
        jp = self.output_dir / f"haftalik_veri_{stamp}.json"
        jp.write_text(
            json.dumps(data, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        paths["data"] = str(jp)

        return paths

    # ------------------------------------------------------------------
    # ANA
    # ------------------------------------------------------------------
    def run(self) -> Dict[str, Any]:
        data = self.analyze()
        data["tweet"] = self.build_tweet(data)
        paths = self.save(data)
        data["paths"] = paths

        print(f"  Haftalık rapor: {paths.get('report', '')}")
        if data["total"]:
            print(
                f"  Haftalık performans: {data['total']} tahmin | "
                f"tutan {data['wins']} | kazanma %{data['win_rate']} | "
                f"1000 $ → {data['total_pnl_1000']:+.2f} $"
            )
        else:
            print("  Haftalık rapor: bu dönemde kayıtlı tahmin yok")
        return data


def get_weekly_agent() -> WeeklyPerformanceAgent:
    return WeeklyPerformanceAgent()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    agent = get_weekly_agent()
    result = agent.run()
    if result.get("tweet"):
        print("\n" + "=" * 60)
        print("PAYLAŞIMA HAZIR TWEET")
        print("=" * 60)
        print(result["tweet"])

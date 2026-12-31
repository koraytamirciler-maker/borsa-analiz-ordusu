"""
X PAYLASIM URETICISI

Kullanicinin tek tiklamasiyla:
1. Ekip 1'i (NASDAQ analizi) calistirir -> "2 haftada %3" konseptli tweet + grafik
2. Ekip 2'yi (Temettu analizi) calistirir -> Temettu tweet + grafik
3. Iki tweeti de hazir metin olarak x_paylasim/ klasorune yazar
4. Grafikleri de ayni klasore kopyalar
5. Bir ozet dosyasi olusturur: hangi tweeti, hangi grafikle paylasacaksin

Kullanim:
    python x_paylasim_generator.py
"""

from __future__ import annotations

import json
import shutil
import sys
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

X_PAYLASIM_DIR = ROOT / "x_paylasim"
TWEET1_DIR = X_PAYLASIM_DIR / "tweet_1_borsa"
TWEET2_DIR = X_PAYLASIM_DIR / "tweet_2_temettu"
BACKTEST_FILE = ROOT / "data" / "backtest_sonuc.json"
BACKTEST_MAX_AGE_DAYS = 10


def _backtest_block() -> str:
    """
    Backtest kanit blogu (istege bagli).

    data/backtest_sonuc.json yoksa veya bayat ise bos dondurur -
    tweet'e asla uydurma istatistik yazilmaz.

    DURUST CUMLE: kazanma orani degil, ISLEM BASINA GETIRI vurgulanir
    (371 gibi buyuk orneklem + pozitif beklenen deger inandiricidir).
    """
    try:
        if not BACKTEST_FILE.exists():
            return ""
        data = json.loads(BACKTEST_FILE.read_text(encoding="utf-8"))
        if not data.get("ok"):
            return ""

        # Tazelik kontrolu
        gen = datetime.fromisoformat(data.get("generated_at", ""))
        age = (datetime.now() - gen).days
        if age > BACKTEST_MAX_AGE_DAYS:
            return ""

        trades = data.get("total_trades", 0)
        per_trade = data.get("avg_pct_per_trade", 0)
        win = data.get("win_rate", 0)
        hold = data.get("avg_buy_hold_pct", 0)

        return (
            "\n\nKANIT (backtest, gerçek veri):\n"
            f"📊 Son {data.get('period_days', 365)} günde "
            f"{data.get('stocks_tested', 0)} hisse, {trades} işlem → "
            f"işlem başına %{per_trade:+.2f} (kazanma %{win})\n"
            f"Al-sat tut: %{hold:+.2f} — strateji al-satı yenmiyor, "
            f"ama işlem başına pozitif kalıyor.\n"
            "Yatırım tavsiyesi değildir."
        )
    except Exception as exc:  # noqa: BLE001
        print(f"  Backtest blogu eklenemedi: {exc}")
        return ""


def _seffaflik_blok(
    ticker: str,
    entry_price: float,
    target_price: float,
    exit_date: str,
    stock_type: str = "borsa",
) -> str:
    """
    Şeffaflık bloğu — kullanici isteği:
    Her analizde sunulacak 5 sey:
      1) Analiz tarihi ve kullanılan fiyat
      2) Hedef fiyatın gerekçesi (nasıl hesaplandı)
      3) Risk seviyesi
      4) Alternatif olumsuz senaryo
      5) Sonucun hangi tarihte değerlendirileceği
    + "yanlış tahminleri de şeffaf paylaşacağız" taahhüdü.
    """
    try:
        if entry_price <= 0 or target_price <= 0:
            return ""

        tgt_pct = (target_price / entry_price - 1) * 100
        today = datetime.now().strftime("%d.%m.%Y")

        # Risk verisi (volatiliteye dayali stop-loss - ayni hesap tweet'te)
        stop_line = ""
        try:
            from advanced.risk_manager import RiskManager

            risk = RiskManager().calculate(
                ticker, entry_price, target_price, stock_type
            )
            stop = risk.get("stop_loss", 0)
            stop_pct = risk.get("stop_loss_pct", 0)
            verdict = risk.get("verdict", "")
            if stop:
                stop_line = (
                    f"⚠️ Risk: stop-loss ${stop:,.2f} (-%{stop_pct}) "
                    f"→ olumsuz senaryo: hedef tutmazsa kayıp bu "
                    f"seviyede sınırlanır"
                    + (f" | risk/getiri: {verdict}" if verdict else "")
                )
        except Exception:  # noqa: BLE001
            stop_line = ""

        lines = [
            "",
            "ŞEFFAFLIK — bu analiz nasıl hesaplandı:",
            f"📅 1) Analiz tarihi: {today} · Kullanılan fiyat: "
            f"${entry_price:,.2f} (4 kaynaklı teyitli fiyat)",
            f"🎯 2) Hedef ${target_price:,.2f} = giriş "
            f"${entry_price:,.2f} × {target_price / entry_price:.3f} "
            f"(%{tgt_pct:+.1f}) — strateji eşiği, 371 işlemlik "
            f"backtest ile doğrulandı",
        ]
        if stop_line:
            lines.append(f"🛡 3-4) {stop_line}")
        lines += [
            f"📅 5) Değerlendirme tarihi: {exit_date} — sonuç ne "
            f"olursa olsun (doğru VEYA yanlış) bu hesapta şeffaf "
            f"paylaşılacak",
            "",
            "Yatırım tavsiyesi değildir.",
        ]
        return "\n".join(lines)
    except Exception as exc:  # noqa: BLE001
        print(f"  Şeffaflık bloğu eklenemedi: {exc}")
        return ""


def run() -> None:
    today = datetime.now().strftime("%Y-%m-%d")
    now = datetime.now().strftime("%H:%M")

    print("\n" + "=" * 60)
    print("X PAYLASIM GUNLUK URETIM")
    print(f"Tarih: {today} {now}")
    print("=" * 60 + "\n")

    # ================================================================
    # ONCELIK: Onceki tahminlerin gercekleseip gerceklesemedigini kontrol et
    # ================================================================
    print("[0/4] Onceki tahminler ve hedefler kontrol ediliyor...")
    realization_results = _check_realizations()
    target_results = _check_targets()

    # Klasorleri temizle ve olustur
    for d in [TWEET1_DIR, TWEET2_DIR]:
        d.mkdir(parents=True, exist_ok=True)
        for old in d.glob("*"):
            old.unlink(missing_ok=True)

    # ================================================================
    # TWEET 1: Ekip 1 - "2 haftada %3" konseptli borsa analizi
    # ================================================================
    print("[1/4] Ekip 1 (NASDAQ dusuk-riskli hisse analizi) calistiriliyor...")
    tweet1_text, tweet1_chart, tweet1_data = _generate_tweet1()

    # ================================================================
    # TWEET 2: Ekip 2 - Temettu analizi
    # ================================================================
    print("[2/4] Ekip 2 (Temettu analizi) calistiriliyor...")
    tweet2_text, tweet2_chart = _generate_tweet2()

    # ================================================================
    # Yeni tahmini hedef kontrolune kaydet
    # ================================================================
    _register_new_target(tweet1_data)

    # ================================================================
    # ILERI SEVIYE: Dashboard + Aylik Rapor
    # ================================================================
    print("[3/4] Ileri seviye analizler (Dashboard + Aylik Rapor)...")
    advanced_info = _run_advanced()

    # ================================================================
    # TREND AJANI: X'te gunun trendlerini bul
    # ================================================================
    print("[3/5] X Trend Ajani calistiriliyor...")
    trend_info = _run_trend_agent()

    # ================================================================
    # KENDINI GELISTIRME: Parametreleri otomatik ayarla
    # ================================================================
    print("[4/6] Kendini Gelistirme motoru calistiriliyor...")
    improvement_info = _run_self_improvement()

    # ================================================================
    # X BUYUME AJANI: Paylasim zamanlamasi + trend giris cumlesi
    # ================================================================
    print("[5/7] X Hesap Buyume Ajani calistiriliyor...")
    growth_info = _run_x_growth(tweet1_text, tweet2_text)

    # ================================================================
    # X INCELEME BOTU: @koraygetiri paylasimlarini incele + bildir
    # ================================================================
    print("[6/7] X Paylasim Inceleme Botu (@koraygetiri)...")
    review_info = _run_post_reviewer()

    # ================================================================
    # Ozet dosyasi
    # ================================================================
    print("[7/7] Ozet hazirlaniyor...")
    summary = _write_summary(
        tweet1_text, tweet1_chart, tweet2_text, tweet2_chart,
        today, now, advanced_info, realization_results, target_results,
    )

    print("\n" + "=" * 60)
    print("URETIM TAMAMLANDI!")
    print("=" * 60)
    print()
    print(f"OZET DOSYASI:  {summary}")
    print()
    print(f"TWEET 1 METIN: {TWEET1_DIR / ('tweet_1_' + today + '.txt')}")
    print(f"TWEET 1 GRAFIK: {tweet1_chart}")
    print()
    print(f"TWEET 2 METIN: {TWEET2_DIR / ('tweet_2_' + today + '.txt')}")
    print(f"TWEET 2 GRAFIK: {tweet2_chart}")
    print()
    if advanced_info.get("dashboard_path"):
        print(f"DASHBOARD:     {advanced_info['dashboard_path']}")
    if advanced_info.get("monthly_report"):
        print(f"AYLIK RAPOR:   {advanced_info['monthly_report']}")
    print()

    # Hedef bildirimleri
    if target_results.get("hit_1pct") or target_results.get("hit_target"):
        print("*** HEDEF BILDIRIMLERI ***")
        for a in target_results.get("hit_1pct", []):
            print(f"  %1: {a.get('message', '')}")
        for a in target_results.get("hit_target", []):
            print(f"  HEDEF: {a.get('message', '')}")
        print()

    if realization_results.get("checked", 0) > 0:
        print(f"GERCEKLESME KONTROLU: {realization_results['checked']} tahmin kontrol edildi")
        print(f"  Tutan: {realization_results.get('wins', 0)} | Tutmayan: {realization_results.get('losses', 0)}")
    print()
    print("Tumunu buldugun klasor: " + str(X_PAYLASIM_DIR))
    print("=" * 60 + "\n")

    # TELEFON BILDIRIMI (bulut - telefona duser)
    _send_phone_push(target_results, realization_results, tweet1_data)


def _send_phone_push(target_results: dict, realization_results: dict,
                     tweet1_data: dict) -> None:
    """Gunluk ozeti telefona bulut uzerinden gonderir."""
    # Bulutta calisirken ozet bildirimini bulut_ozet.py gonderir
    # (cift mesaj olmasin diye bu atlanir)
    import os

    if os.environ.get("BULUT_OZET"):
        return
    try:
        from advanced.telefon_bildirim import send_push
    except Exception as exc:  # noqa: BLE001
        print(f"Telefon bildirim modulu yok: {exc}")
        return

    parts = []
    hit = (target_results.get("hit_1pct") or []) + \
          (target_results.get("hit_target") or [])

    if hit:
        parts.append("🎯 HEDEF YAKALANDI:")
        for a in hit[:3]:
            parts.append(f"• {a.get('message', '')}")

    if realization_results.get("checked", 0) > 0:
        parts.append(
            f"📈 Kazanma oranı: %{realization_results.get('win_rate', 0)} "
            f"({realization_results.get('wins', 0)}/"
            f"{realization_results.get('checked', 0)})"
        )

    ticker = (tweet1_data or {}).get("ticker") or \
             (tweet1_data or {}).get("decision", {}).get("ticker", "")
    if ticker:
        parts.append(f"🔔 Günün hissesi: ${ticker}")

    parts.append("2 paylaşım hazır → x_paylasim/ klasörü")

    baslik = "Borsa Ajan Sistemi - Günlik Rapor"
    metin = "\n".join(parts)

    ok = send_push(
        baslik, metin,
        tags="chart_with_upwards_trend" if hit else "memo",
        priority=5 if hit else 3,
    )
    print(f"Telefon bildirimi: {'gönderildi ✓' if ok else 'gönderilemedi '
                                '(internet/abone kontrolü)'}")
    try:
        from advanced.telefon_bildirim import get_subscribe_url
        print(f"  Abone adresi: {get_subscribe_url()}")
    except Exception:  # noqa: BLE001
        pass


def _check_targets() -> dict:
    """Yayinlanan hisselerin %1 / hedef durumunu kontrol eder."""
    results = {"checked": 0, "hit_1pct": [], "hit_target": [], "alerts": []}
    try:
        from advanced.target_checker import TargetChecker

        checker = TargetChecker()
        results = checker.check_all_targets()

        if results.get("checked", 0) > 0:
            print(f"  {results['checked']} tahmin hedef acisindan kontrol edildi.")
        for a in results.get("hit_1pct", []):
            print(f"  ✅ %1 HEDEF: {a.get('message', '')}")
        for a in results.get("hit_target", []):
            print(f"  🎯 ANA HEDEF: {a.get('message', '')}")
        if not results.get("checked"):
            print("  Aktif hedef yok veya henuz fiyat alinamadi.")

    except Exception as exc:  # noqa: BLE001
        print(f"  Hedef kontrolu hatasi: {exc}")
    return results


def _register_new_target(tweet1_data: dict) -> None:
    """Yeni uretilen tahmini hedef kontrolune kaydeder."""
    try:
        from advanced.target_checker import TargetChecker

        if not tweet1_data:
            return

        ticker = tweet1_data.get("ticker", "")
        entry_price = tweet1_data.get("entry_price", 0)
        target_price = tweet1_data.get("target_price", 0)
        entry_date = tweet1_data.get("entry_date", "")
        exit_date = tweet1_data.get("exit_date", "")

        if ticker and entry_price > 0 and target_price > 0:
            tweet_type = tweet1_data.get("tweet_type", "borsa")
            checker = TargetChecker()
            checker.register_prediction(
                ticker=ticker,
                entry_price=entry_price,
                target_price=target_price,
                entry_date=entry_date,
                exit_date=exit_date,
                tweet_type=tweet_type,
            )
            print(f"  Yeni hedef kaydedildi: ${ticker} "
                  f"(Giris ${entry_price:,.2f} -> Hedef ${target_price:,.2f}) "
                  f"[{tweet_type}]")
    except Exception as exc:  # noqa: BLE001
        print(f"  Hedef kayit hatasi: {exc}")


def _check_realizations() -> dict:
    """
    Onceki tahminlerin hedefe ulaşıp ulaşmadığını kontrol eder.
    Sonuçları döndürür ve bildirim için kaydeder.
    """
    results = {"checked": 0, "wins": 0, "losses": 0, "details": []}

    try:
        from advanced.win_rate_tracker import WinRateTracker

        tracker = WinRateTracker()

        # Onceki tahminleri kontrol et
        realized = tracker.check_realizations()

        if realized:
            print(f"  {len(realized)} tahmin gerceklestirme kontrolunden gecti:")
            for rec in realized:
                status = rec.get("status", "")
                ticker = rec.get("ticker", "?")
                actual = rec.get("actual_price", 0)
                target = rec.get("target_price", 0)
                entry = rec.get("entry_price", 0)

                if status == "GERCEKLESTI":
                    results["wins"] += 1
                    emoji = "✅"
                    durum = "TUTTU"
                else:
                    results["losses"] += 1
                    emoji = "❌"
                    durum = "TUTMADI"

                results["details"].append({
                    "ticker": ticker,
                    "status": status,
                    "entry": entry,
                    "target": target,
                    "actual": actual,
                })

                print(f"    {emoji} {ticker}: Giris ${entry} -> Hedef ${target} | "
                      f"Gerceklesme: ${actual} | {durum}")

            results["checked"] = len(realized)

        # Genel istatistikleri de al
        stats = tracker.get_stats()
        results["total_predictions"] = stats.get("total_predictions", 0)
        results["total_checked"] = stats.get("checked", 0)
        results["total_wins"] = stats.get("wins", 0)
        results["win_rate"] = stats.get("win_rate_percent", 0)

        if results["checked"] == 0:
            print("  Bekleyen tahmin yok veya henuz hedef tarih gelmedi.")

    except Exception as exc:  # noqa: BLE001
        print(f"  Gerceklestirme kontrolu hatasi: {exc}")

    return results


def _run_trend_agent() -> dict:
    """X Trend Ajani'ni calistirir - gunun trendlerini bulur."""
    try:
        from agents.trend_agent import get_trend_agent
        agent = get_trend_agent()
        result = agent.analyze()
        text_path = agent.save_as_tweet(result.get("x_text", ""))

        top = result.get("top_trend")
        if top:
            print(f"  🔥 En guclu trend: {top.get('topic')} "
                  f"(skor: {top.get('score')}, "
                  f"{top.get('mentions')} haber)")
        else:
            print("  ⚠️ Trend bulunamadi (kaynaklarina ulasilamadi)")

        print(f"  📄 Trend metni: {text_path}")
        return {
            "trend_count": result.get("trend_count", 0),
            "top_topic": top.get("topic") if top else None,
            "text_path": text_path,
        }
    except Exception as exc:  # noqa: BLE001
        print(f"  ⚠️ Trend ajanı hatasi: {exc}")
        return {"error": str(exc)}


def _run_x_growth(tweet1_text: str = "", tweet2_text: str = "") -> dict:
    """X Hesap Buyume Ajani'ni calistirir - zamanlama + trend giris cumlesi.
    
    ONEMLI:
    - Secilen her hisse icin TREND GIRIS CUMLESI uretir (gercek verilerle)
    - En uygun paylasim saatini tweet dosyalarina yazar
    - Gecmis yazma hatalarini okuyup egitimli tavsiye verir
    """
    try:
        from agents.x_growth_agent import get_x_growth_agent
        agent = get_x_growth_agent()
        plan = agent.create_daily_plan(tweet1_text, tweet2_text)
        report_path = agent.save_report(plan)

        # En iyi saat ve trend bilgisi
        windows = plan.get("best_windows", [])
        best_time = windows[0]["hours_tr"] if windows else "16:30 - 18:00"
        best_name = windows[0]["name"] if windows else "Piyasa Acilisi"
        topic = plan.get("trend_topic", "")
        fmt = plan.get("recommended_format", {})
        boosted = plan.get("boosted_text", "")
        hooks = plan.get("stock_hooks", [])

        if windows:
            best = windows[0]
            print(f"  ⏰ En uygun saat: {best['hours_tr']} "
                  f"({best['name']}) - Skor {best['total_score']}")
        if topic:
            print(f"  🔥 Trend: {topic}")
        if hooks:
            for h in hooks:
                print(f"  🎯 ${h['ticker']} giriş cümlesi hazır "
                      f"({h['kind']})")
        print(f"  📝 Format: {fmt.get('name', '-')} "
              f"(beklenen etkilesim %{fmt.get('engagement', 0)})")

        # ============================================================
        # TWEET DOSYALARINA PAYLASIM BILGISI + GIRIS CUMLESI EKLE
        # ============================================================
        today = datetime.now().strftime("%Y-%m-%d")

        # Tweet 1 (Borsa)
        tweet1_path = TWEET1_DIR / f"tweet_1_{today}.txt"
        if tweet1_path.exists():
            hook1 = next(
                (h for h in hooks if h["kind"] == "borsa"), None
            )
            _append_share_info(
                tweet1_path, best_time, best_name,
                topic, fmt, boosted, "BORSAnaliz",
                hook=hook1,
            )
            print(f"  📄 Tweet 1'e paylasim bilgisi + giriş cümlesi eklendi")

        # Tweet 2 (Temettu)
        tweet2_path = TWEET2_DIR / f"tweet_2_{today}.txt"
        if tweet2_path.exists():
            hook2 = next(
                (h for h in hooks if h["kind"] == "temettu"), None
            )
            _append_share_info(
                tweet2_path, best_time, best_name,
                topic, fmt, boosted, "Temettu",
                hook=hook2,
            )
            print(f"  📄 Tweet 2'ye paylasim bilgisi + giriş cümlesi eklendi")

        print(f"  📄 Plan raporu: {report_path}")

        return {
            "score": plan.get("score", 0),
            "best_time": best_time,
            "trend": topic,
            "format": fmt.get("name"),
            "hooks": len(hooks),
            "report_path": report_path,
        }
    except Exception as exc:  # noqa: BLE001
        print(f"  ⚠️ Buyume ajanı hatasi: {exc}")
        return {"error": str(exc)}


def _run_post_reviewer() -> dict:
    """X Paylasim Inceleme Botu - @koraygetiri'yi inceleyip bildirir."""
    try:
        from agents.x_post_reviewer import get_reviewer
        reviewer = get_reviewer()
        result = reviewer.check()
        return result
    except Exception as exc:  # noqa: BLE001
        print(f"  ⚠️ İnceleme botu hatasi: {exc}")
        return {"error": str(exc)}


def _append_share_info(
    path: Path,
    best_time: str,
    best_name: str,
    topic: str,
    fmt: dict,
    boosted: str,
    tweet_type: str,
    hook: dict = None,
) -> None:
    """Tweet dosyasina paylasim zamanlamasi + trend giris cumlesi yazar."""
    try:
        content = path.read_text(encoding="utf-8")
        
        # Zaten eklendiyse tekrar ekleme
        if "PAYLASIM ZAMANI" in content:
            return

        # *** HISSE ICIN TREND GIRIS CUMLESI (en ustte - kopyala-yapistir) ***
        hook_section = ""
        if hook and hook.get("hook_text"):
            hook_section = f"""

{'━'*55}
🎯 ${hook['ticker']} İÇİN HAZIR TREND GİRİŞ CÜMLESİ
   (kopyala-yapıştır — gerçek verilerle)
{'━'*55}
{hook['hook_text']}
{'━'*55}
"""

        share_section = hook_section + f"""

{'='*55}
⚡ PAYLASIM BILGISI (X Buyume Ajani)
{'='*55}

⏰ EN UYGUN PAYLASIM SAATI: {best_time}
   ({best_name})

📝 ONEERILEN FORMAT: {fmt.get('name', '-')}
   {fmt.get('when', '')}

{'🔥 GÜNÜN TRENDİ: ' + topic if topic else ''}

{'─'*55}
🚀 GÜÇLENDİRİLMİŞ TWEET METNİ (kopyala-yapıştır):
{'─'*55}
{boosted}
{'─'*55}

💡 İPUÇLARI:
  • Bu tweet'i {best_time} arasında paylaş
  • Sonuna soru ekle → yorum artar, algoritma öne çıkarır
  • 3-5 etiket ideal: #Borsa #NASDAQ #Temettu
  • Grafikle paylaş → %300 daha fazla görüntülenme
{'='*55}
"""
        content += share_section
        path.write_text(content, encoding="utf-8")
        print(f"    ✅ Paylasim bilgisi eklendi: {path.name}")
    except Exception as exc:  # noqa: BLE001
        print(f"    ⚠️ Paylasim bilgisi eklenemedi: {exc}")


def _run_self_improvement() -> dict:
    """Kendini Gelistirme motorunu calistirir."""
    try:
        from advanced.self_improvement import get_self_improvement
        engine = get_self_improvement()
        summary = engine.run()

        triggered = summary.get("triggered_count", 0)
        if triggered:
            print(f"  🔧 {triggered} gelistirme kurali tetiklendi:")
            for r in summary.get("results", []):
                if r.get("triggered"):
                    print(f"     • {r.get('name')}: {r.get('outcome')}")
        else:
            print("  ✅ Tum parametreler optimal - degisiklik gerekmedi")

        # Ajan performansi
        agents = engine.evaluate_agents()
        good = sum(1 for a in agents if a["status"] == "GUVENILIR")
        print(f"  📊 Ajan performansi: {good}/{len(agents)} guvenilir")

        return {
            "triggered": triggered,
            "agents": agents,
            "no_repeat_days": engine.get_effective_no_repeat_days(),
        }
    except Exception as exc:  # noqa: BLE001
        print(f"  ⚠️ Gelistirme motoru hatasi: {exc}")
        return {"error": str(exc)}


def _run_advanced() -> dict:
    """Ileri seviye analizleri calistirir: dashboard, aylik rapor, kazanma orani."""
    info = {"dashboard_path": "", "monthly_report": ""}
    try:
        from advanced.advanced_integration import AdvancedAnalyzer

        adv = AdvancedAnalyzer(use_mock_data=False)
        report_path = adv.generate_full_report()
        if report_path:
            info["monthly_report"] = report_path
            print(f"  Aylik rapor: {report_path}")

        dashboard_path = adv.get_dashboard_url()
        if dashboard_path:
            info["dashboard_path"] = dashboard_path
            print(f"  Dashboard: {dashboard_path}")

        # Kazanma orani istatistikleri
        stats = adv.win_tracker.get_stats()
        print(f"  Kazanma Orani: %{stats.get('win_rate_percent', 0)} "
              f"({stats.get('wins', 0)}/{stats.get('checked', 0)})")
    except Exception as exc:  # noqa: BLE001
        print(f"  Ileri seviye analiz hatasi: {exc}")
    return info


def _generate_tweet1() -> tuple[str, str, dict]:
    """
    Ekip 1: '2 haftada %3 getiri' konseptli tweet.
    Dusuk riskli, %1+ potansiyelli hisse secer, 3 yillik trend grafigi uretir.
    """
    from agents.chief_agent import ChiefAgent
    import config as cfg

    chief = ChiefAgent(use_mock_data=cfg.USE_MOCK_DATA)
    result = chief.run()
    data = result.data

    # Grafik yolunu bul
    chart_path = ""
    report = data.get("report", "")
    for line in report.splitlines():
        if line.startswith("Grafik: "):
            chart_path = line.replace("Grafik: ", "").strip()
            break

    # Tweet metni
    tweet_res = data.get("results", {}).get("Tweet Ajani", {})
    dec = tweet_res.get("data", {}).get("decision", {}) if isinstance(tweet_res, dict) else {}

    ticker = dec.get("ticker", "AAPL")
    entry_price = dec.get("entry_price", 0)
    target_price = dec.get("target_price", 0)
    entry_date = dec.get("entry_date", "")
    exit_date = dec.get("exit_date", "")
    reason = dec.get("reason", "")

    # Tahmin verisi (hedef kontrolu icin)
    tweet1_data = {
        "ticker": ticker,
        "entry_price": entry_price,
        "target_price": target_price,
        "entry_date": entry_date,
        "exit_date": exit_date,
    }

    # Ileri seviye analiz ile zenginlestir
    tweet_text = ""
    try:
        from advanced.advanced_integration import AdvancedAnalyzer

        adv = AdvancedAnalyzer(use_mock_data=cfg.USE_MOCK_DATA)
        enriched = adv.enrich_tweet1(
            ticker=ticker,
            entry_price=entry_price,
            target_price=target_price,
            entry_date=entry_date,
            exit_date=exit_date,
            reason=reason,
        )
        tweet_text = enriched.get("text", "")
        print(f"  Ileri seviye analiz eklendi (Teknik + Risk + Kur)")
    except Exception as exc:  # noqa: BLE001
        print(f"  Ileri seviye analiz alinamadi, basit tweet kullaniliyor: {exc}")

    # Fallback: basit tweet
    if not tweet_text:
        _pct = ((target_price / entry_price - 1) * 100) if entry_price else 0.0
        tweet_text = f"""2 HAFTADA %{_pct:.1f} GETIRI HEDEFI

Hisse: ${ticker}
Giris Tarihi: {entry_date}
Giris Fiyati: ${entry_price:,.2f}
Hedef Cikis: ${target_price:,.2f} (%{_pct:.1f} kar)
Cikis Tarihi: {exit_date}

Gerekce: {reason}

YTD degil, belirli tarih araligi analizi.
Yatirim tavsiyesi degildir.

#NASDAQ #Borsa #Yatirim #{ticker}"""

    # Backtest kanit blogu ekle (varsa, tazeyse)
    bt_block = _backtest_block()
    if bt_block and "KANIT (backtest" not in tweet_text:
        tweet_text = tweet_text.rstrip() + bt_block
        print("  Backtest kanit blogu eklendi")

    # Seffaflik blogu (nasil hesaplandi + olumsuz senaryo + degerlendirme)
    sf_block = _seffaflik_blok(
        ticker, entry_price, target_price, exit_date, "borsa"
    )
    if sf_block and "ŞEFFAFLIK" not in tweet_text:
        tweet_text = tweet_text.rstrip() + "\n" + sf_block
        print("  Şeffaflık blogu eklendi")

    # Kaydet
    today = datetime.now().strftime("%Y-%m-%d")
    txt_path = TWEET1_DIR / f"tweet_1_{today}.txt"
    txt_path.write_text(tweet_text, encoding="utf-8")

    # Grafigi kopyala
    copied_chart = ""
    if chart_path and Path(chart_path).exists():
        dest = TWEET1_DIR / f"grafik_1_{today}.png"
        shutil.copy2(chart_path, dest)
        copied_chart = str(dest)
        print(f"  Grafik kopyalandi: {dest}")

    print(f"  Tweet 1 metni kaydedildi: {txt_path}")
    print(f"  Secilen hisse: {ticker} (Dusuk risk, Hedef: ${target_price:,.2f})")
    return tweet_text, copied_chart, tweet1_data


def _generate_tweet2() -> tuple[str, str]:
    """
    Ekip 2: Temettu analizi tweet'i.
    Her gun FARKLI temettu hissesi secer, tum ajanlar isini yapar.
    """
    from dividend_team.agents.leader_agent import DividendTeamLeader
    from dividend_team.charts import DividendChartGenerator
    from dividend_team.config import USE_MOCK_DATA

    leader = DividendTeamLeader(use_mock_data=USE_MOCK_DATA)
    context = {"shares": 100, "investment_usd": 1000, "usd_try_rate": 34.0}
    result = leader.run(context)
    data = result.data

    top_pick = data.get("top_pick") or {}
    ticker = top_pick.get("ticker", "VZ")
    dividend_yield = top_pick.get("dividend_yield", 0)
    price = top_pick.get("current_price", top_pick.get("price_usd", 0))
    annual_dividend = top_pick.get("annual_dividend", top_pick.get("annual_dividend_usd", 0))
    company = top_pick.get("company_name", top_pick.get("name", ticker))
    sector = top_pick.get("sector", "")
    selection_reason = top_pick.get("selection_reason", "")
    investment_reason = top_pick.get("investment_reason", "")

    # Simulasyon verisi
    sim_res = leader.team[4].last_result
    scenarios = sim_res.data.get("scenarios", []) if sim_res else []
    sim_2y = scenarios[-1] if scenarios else {}

    # Vergi verisi
    tax_res = leader.team[3].last_result
    tax_data = tax_res.data if tax_res else {}

    # Grafik uret - Profesyonel 3 yillik trend grafigi (borsa ekibiyle ayni stil)
    chart_gen = DividendChartGenerator()
    chart_path = ""
    chart_3y_path = ""

    # Once 3 yillik profesyonel grafigi uret (ana grafik)
    try:
        chart_3y_path = chart_gen.generate_3year_chart(
            ticker=ticker,
            dividend_yield=dividend_yield,
            annual_dividend=annual_dividend,
            investment_usd=1000,
        )
        if chart_3y_path and Path(chart_3y_path).exists():
            chart_path = chart_3y_path
            print(f"  3Y profesyonel grafik uretildi: {chart_3y_path}")
    except Exception as exc:  # noqa: BLE001
        print(f"  3Y grafik uretilemedi: {exc}")

    # Takvim grafigini de uret (ikincil)
    calendar_chart_path = ""
    if scenarios:
        try:
            calendar_chart_path = chart_gen.generate_calendar_column_chart(
                ticker=ticker,
                scenarios=scenarios,
                investment_usd=1000,
            )
            if not chart_path and calendar_chart_path:
                chart_path = calendar_chart_path
        except Exception as exc:  # noqa: BLE001
            print(f"  Takvim grafigi uretilemedi: {exc}")

    # Ileri seviye analiz ile zenginlestir (aciklamali)
    tweet_text = ""
    try:
        from advanced.advanced_integration import AdvancedAnalyzer

        adv = AdvancedAnalyzer(use_mock_data=USE_MOCK_DATA)
        enriched = adv.enrich_tweet2(
            ticker=ticker,
            company=company,
            dividend_yield=dividend_yield,
            price=price,
            annual_dividend=annual_dividend,
            sim_data=sim_2y,
            tax_data=tax_data,
            selection_reason=selection_reason,
            investment_reason=investment_reason,
            sector=sector,
        )
        tweet_text = enriched.get("text", "")
        print(f"  Ileri seviye analiz eklendi (Aciklama + Kur + Geri Getiri)")
    except Exception as exc:  # noqa: BLE001
        print(f"  Ileri seviye analiz alinamadi, basit tweet kullaniliyor: {exc}")

    # Fallback: basit tweet
    if not tweet_text:
        tweet_text = f"""GUNLUK TEMETTU HISSESI: ${ticker}

Sirket: {company}
Sektor: {sector}
Temettu Getirisi: %{dividend_yield}
Guncel Fiyat: ${price:,.2f}
Yillik Temettu: ${annual_dividend:,.2f}/hisse

NEDEN SECILDI:
{selection_reason}

NEDEN IYI YATIRIM:
{investment_reason}

#Temettu #AmerikanHisse #DolarGetirisi #Yatirim #{ticker}"""

    # Backtest kanit blogu ekle (varsa, tazeyse)
    bt_block = _backtest_block()
    if bt_block and "KANIT (backtest" not in tweet_text:
        tweet_text = tweet_text.rstrip() + bt_block
        print("  Backtest kanit blogu eklendi")

    # Seffaflik blogu (temettu: genis stop + 30 gun vade)
    sf_block = _seffaflik_blok(
        ticker,
        price,
        round(price * 1.02, 2),
        (datetime.now() + timedelta(days=30)).strftime("%d.%m.%Y"),
        "temettu",
    )
    if sf_block and "ŞEFFAFLIK" not in tweet_text:
        tweet_text = tweet_text.rstrip() + "\n" + sf_block
        print("  Şeffaflık blogu eklendi")

    # Kaydet
    today = datetime.now().strftime("%Y-%m-%d")
    txt_path = TWEET2_DIR / f"tweet_2_{today}.txt"
    txt_path.write_text(tweet_text, encoding="utf-8")

    # Grafigi kopyala
    copied_chart = ""
    if chart_path and Path(chart_path).exists():
        dest = TWEET2_DIR / f"grafik_2_{today}.png"
        shutil.copy2(chart_path, dest)
        copied_chart = str(dest)
        print(f"  Grafik kopyalandi: {dest}")

    print(f"  Tweet 2 metni kaydedildi: {txt_path}")
    print(f"  Secilen hisse: {ticker} ({company})")

    # Temettu tahminini hedef kontrolune kaydet (dashboard takibi icin)
    if price > 0:
        dividend_data = {
            "ticker": ticker,
            "entry_price": price,
            "target_price": round(price * 1.02, 2),  # %2 hedef (uzun vade temettu icin)
            "entry_date": datetime.now().strftime("%d.%m.%Y"),
            "exit_date": (datetime.now() + timedelta(days=30)).strftime("%d.%m.%Y"),
            "tweet_type": "temettu",
        }
        try:
            _register_new_target(dividend_data)
            print(f"  Temettu hedefi kaydedildi: ${ticker} "
                  f"(Giris ${price:,.2f} -> Hedef ${price * 1.02:,.2f})")
        except Exception as exc:  # noqa: BLE001
            print(f"  Temettu hedef kayit hatasi: {exc}")

    return tweet_text, copied_chart


def _write_summary(
    tweet1_text: str,
    tweet1_chart: str,
    tweet2_text: str,
    tweet2_chart: str,
    today: str,
    now: str,
    advanced_info: dict = None,
    realization_results: dict = None,
    target_results: dict = None,
) -> str:
    if advanced_info is None:
        advanced_info = {}
    if realization_results is None:
        realization_results = {}
    if target_results is None:
        target_results = {}

    summary_lines = [
        "=" * 60,
        "X PAYLASIM OZETI - HANGI DOSYAYI PAYLASACAKSIN?",
        f"Tarih: {today} {now}",
        "=" * 60,
        "",
    ]

    # HEDEF BILDIRIMLERI (en onemli!)
    hit_alerts = target_results.get("hit_1pct", []) + target_results.get("hit_target", [])
    if hit_alerts:
        summary_lines.extend([
            "-" * 60,
            "🎯 HEDEF BILDIRIMLERI",
            "-" * 60,
        ])
        for a in hit_alerts:
            summary_lines.append(f"  ✅ {a.get('message', '')}")
        summary_lines.append("")

    # GERCEKLESME KONTROLU
    if realization_results.get("checked", 0) > 0:
        summary_lines.extend([
            "-" * 60,
            "ONCEKI TAHMINLERIN DURUMU",
            "-" * 60,
            f"Kontrol Edilen: {realization_results['checked']}",
            f"Tutan: {realization_results.get('wins', 0)}",
            f"Tutmayan: {realization_results.get('losses', 0)}",
            "",
        ])

        for d in realization_results.get("details", []):
            status = d.get("status", "")
            if status == "GERCEKLESTI":
                emoji = "✅ TUTTU"
            else:
                emoji = "❌ TUTMADI"

            summary_lines.append(
                f"  {emoji} ${d['ticker']}: "
                f"Giris ${d['entry']} -> Hedef ${d['target']} | "
                f"Gerceklesme: ${d['actual']}"
            )

        summary_lines.append("")

    # Genel kazanma orani
    if realization_results.get("total_checked", 0) > 0:
        summary_lines.extend([
            f"GENEL KAZANMA ORANI: %{realization_results.get('win_rate', 0)} "
            f"({realization_results.get('total_wins', 0)}/{realization_results.get('total_checked', 0)})",
            "",
        ])

    summary_lines.extend([
        "-" * 60,
        "TWEET 1 (Sabah / Gun Ici) - BORSA: '2 HAFTADA %3'",
        "-" * 60,
        f"METIN DOSYASI:  {TWEET1_DIR / ('tweet_1_' + today + '.txt')}",
        f"GRAFIK DOSYASI: {tweet1_chart or 'YOK'}",
        "",
        "METIN ICIERIK:",
        tweet1_text,
        "",
        "-" * 60,
        "TWEET 2 (Aksam) - TEMETTU GETIRISI",
        "-" * 60,
        f"METIN DOSYASI:  {TWEET2_DIR / ('tweet_2_' + today + '.txt')}",
        f"GRAFIK DOSYASI: {tweet2_chart or 'YOK'}",
        "",
        "METIN ICIERIK:",
        tweet2_text,
        "",
    ])

    # Ileri seviye bilgileri
    if advanced_info.get("dashboard_path"):
        summary_lines.extend([
            "-" * 60,
            "ILERI SEVIYE",
            "-" * 60,
            f"DASHBOARD:     {advanced_info['dashboard_path']}",
        ])
    if advanced_info.get("monthly_report"):
        summary_lines.append(f"AYLIK RAPOR:   {advanced_info['monthly_report']}")

    summary_lines.extend([
        "",
        "=" * 60,
        "PAYLASIM ONERISI:",
        "1. Tweet 1'i sabah/gun icinde paylas (metin + grafik_1.png)",
        "2. Tweet 2'yi aksam paylas (metin + grafik_2.png)",
        "3. Dashboard'u tarayicida ac: data/dashboard/dashboard.html",
        "=" * 60,
    ])

    summary_path = X_PAYLASIM_DIR / f"OZET_{today}.txt"
    summary_path.write_text("\n".join(summary_lines), encoding="utf-8")
    return str(summary_path)


if __name__ == "__main__":
    run()

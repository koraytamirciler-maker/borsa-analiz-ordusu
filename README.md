# Borsa Analizci Ajan Ordusu

Tamamen otomatik, çok ajanlı bir **Amerika borsa (NASDAQ) analizi ve tweet üretim sistemi**.  
Tüm yazarak, grafikleyen, tablo çizen ve denetleyen ajanlardan oluşan bir "ordo"dur.

## Ajan Ordusu (8 Ajan)

| Ajan | Görev |
|------|-------|
| **Ajan Başkanı** | Tüm ajanları denetler, çalıştırır ve nihai raporu hazırlar |
| **NASDAQ Ajanı** | NASDAQ endeksini ve teknik göstergeleri sürekli inceler |
| **Haber Ajanı** | Borsa etkileyici finansal haberleri takip eder |
| **İşlemci Ajanı** | Trader / içeri bildirilen giriş-çıkış işlemlerini analiz eder |
| **Siyasetçi Ajanı** | Siyasetçilerin hisse alım-satımını takip eder |
| **Emtia Ajanı** | Un, mısır, soya, altın, petrol gibi gıda/emtiaları analiz eder |
| **Tarihsel Ajanı** | Geçmiş yılları ay / gün / dönem bazında analiz eder |
| **Tweet Ajanı** | Hangi tweeti atılacağına karar verir; grafikli/tablo içerik üretir |

## Çıktı Örneği (Tweet)

```
📈 Borsa Sinyali: $AAPL

📅 Giriş Tarihi: 21.12.2026
💰 Giriş Fiyatı: $185,00
🎯 Hedef Çıkış Fiyatı: $200,00

📋 Gerekçe: Genel piyasa düzenli artış trendi. İçeriden alım yoğun.

⚠️ Bu YTD bazlı degil, belirli tarih araligi analizidir.

#Borsa #NASDAQ #$AAPL #Yatirim
```

## Kurulum

```bash
cd borsa_analiz_ordusu
pip install -r requirements.txt
python main.py
```

### Zamanlanmış çalıştırma (her gün 09:30)

```bash
python main.py --schedule
```

## Yapılandırma

Tüm ayarlar `config.py` içinde:

- `NASDAQ_SYMBOLS` — izlenecek NASDAQ sembolleri
- `COMMODITY_SYMBOLS` — gıda/emtia sembolleri
- `USE_MOCK_DATA` — `True` ise örnek verilerle çalışır (API anahtarı gerektirmez)
- `TWEET_THRESHOLDS` — tweet atma güven/eşik değerleri

## Gerçek Veri Entegrasyonu

`USE_MOCK_DATA = False` yaparak şunları entegre edebilirsiniz:

- `yfinance` — NASDAQ, endeks, emtia fiyatları
- SEC EDGAR / Form 4 — trader ve insider işlemleri
- Senat/Temsilciler Meclisi beyanları — siyasetçi işlemleri
- Twitter/X API v2 — tweet atma
- RSS / Bloomberg / Reuters — haber akışı

## Lisans

Özel kullanım içindir. Yatırım tavsiyesi değildir.

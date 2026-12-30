# Temettu Getirisi Ajan Takimi (Dividend Team)

Bu takim, **Amerikan hisselerinde temettu getirisi** icin ayrı bir ajan ekibidir.

## Ajanlar (6 Kisi)

| Ajan | Gorev |
|------|-------|
| **Dogrulama Ajani** | Gecmis islemlerin dogrulugunu teyit eder, tahmin basarisi (hit rate) hesaplar, gunluk text raporu hazirlar |
| **Temettu Arama Ajani (Scout)** | Midas uzerinden temettu getirisi saglikli Amerikan hisselerini arastirir |
| **Gecmis Getiri Ajani** | Gecmis yillara donuk getiri ve dolar bazli getiri hesaplar |
| **Vergi Ajani (Turkiye)** | Turkiye i vergi dilimi, brut/net gelir, ABD reteni hesaplar |
| **Simulasyon Ajani** | 2 yila kadar geri donuk yatirim senaryolari, hisse adedi, dolar getirisi |
| **Temettu Grubu Baskani** | Tum ajani denetler, onay verir veya reddeder |

## Ciktilar

1. **Takvimli sütun grafikleri** (`dividend_team/charts/`) - hangi tarihte yatirim yapilmissa o zamana kadar dollar getirisi
2. **Markdown tablolari** - zaman dilimine gore hisse adedi, dolar getirisi, cekilirse kac dolar
3. **X platformu postlari** - 280 karakterlik, hashtagli temettu yatirim yazilari
4. **Gunluk text raporlari** (`dividend_team/reports/`) - kullanicilara hatirlatma icin

## Calistirma

### Tam baslatma (onay, grafik, tablo, X yazisi, rapor):
```
TEMETTU_BASLAT.bat
```
veya
```
python main.py --temettu
```

### Sadece gunluk text raporu:
```
TEMETTU_RAPOR.bat
```
veya
```
python main.py --temettu-rapor
```

## Not

- `USE_MOCK_DATA = True` oldugu icin ornek verilerle calisir.
- Gercek Midas API ve Türk vergi guncellemeleri icin `dividend_team/config.py` ve agent dosyalari duzenlenebilir.

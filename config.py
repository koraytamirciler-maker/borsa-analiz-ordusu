"""
Borsa Analizci Ajan Ordusu - Yapılandırma Dosyası
Tüm ajanların ortak ayarları burada tanımlanır.
"""

from pathlib import Path

# Kök dizin
BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
REPORTS_DIR = BASE_DIR / "reports"

# NASDAQ endeks sembolleri
NASDAQ_SYMBOLS = {
    "NDX": "^NDX",          # NASDAQ 100
    "IXIC": "^IXIC",        # NASDAQ Composite
    "QQQ": "QQQ",           # Invesco QQQ Trust
    "AAPL": "AAPL",
    "MSFT": "MSFT",
    "GOOGL": "GOOGL",
    "AMZN": "AMZN",
    "TSLA": "TSLA",
    "NVDA": "NVDA",
    "META": "META",
}

# Gıda / Emtia sembolleri (un, mısır, soya vb.)
COMMODITY_SYMBOLS = {
    "WHEAT": "Z=F",         # Buğday (Wheat)
    "CORN": "C=F",          # Mısır (Corn)
    "SOYBEANS": "S=F",      # Soya (Soybeans)
    "GOLD": "GC=F",         # Altın
    "OIL": "CL=F",          # Petrol
}

# --- GÜNLÜK TEK HİSSE ANALİZ AYARLARI (Senin istediğin) ---
DAILY_ANALYSIS_ENABLED = True      # Her gün analiz yap
STOCKS_PER_DAY = 1                 # Günlük analiz edilecek hisse sayısı
PROFIT_TARGET_PCT = 3.0            # Minimum %3 kar hedefi
HORIZON_DAYS = 14                  # 2 hafta (14 gün) içinde çıkış
MIN_CONFIDENCE_FOR_TWEET = 0.60    # Tweet atılacak minimum güven skoru
NOT_YTD = True                     # YTD bazlı değil, belirli tarih aralığı
DEFAULT_INVESTMENT_USD = 1000      # Her zaman $1000 üzerinden örnek

# Rapor çıkış formatları
CHART_FORMAT = "png"
TABLE_FORMAT = "markdown"

# Zaman dilimleri
TIMEFRAMES = {
    "1d": "1 Gün",
    "5d": "5 Gün",
    "1mo": "1 Ay",
    "3mo": "3 Ay",
    "6mo": "6 Ay",
    "1y": "1 Yıl",
    "5y": "5 Yıl",
    "max": "Tüm Zamanlar",
}

# Tweet karar eşikleri
TWEET_THRESHOLDS = {
    "min_confidence": MIN_CONFIDENCE_FOR_TWEET,
    "min_price_change": PROFIT_TARGET_PCT,
    "max_daily_tweets": 1,         # Günlük sadece 1 tweet/paylaşım
}

# Log ayarı
LOG_LEVEL = "INFO"

# Gerçek veri kullan (yfinance + Google News RSS)
# False = API gerektirmeden gerçek borsa/haber verileri çekilir
USE_MOCK_DATA = False

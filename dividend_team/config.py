"""
Temettu Takimi - Yapilandirma
"""

from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
REPORTS_DIR = BASE_DIR / "reports"
CHARTS_DIR = BASE_DIR / "charts"
DATA_DIR = BASE_DIR / "data"

# Midas / Temettu tarafi ayarlar
MIDAS_ENABLED = True          # Midas entegrasyonu (mock data ile calisir)
USE_MOCK_DATA = False         # Gerçek veri kullan (yfinance + Google News RSS)

# Temettu kriterleri
DIVIDEND_YIELD_MIN = 2.5      # Minimum temettu getirisi %
PAYOUT_RATIO_MAX = 75.0       # Maksimum dagitim orani %
DIVIDEND_GROWTH_YEARS = 5     # En az 5 yil artan temettu

# Turkiye vergi dilimleri (yaklasik, guncellenmesi gerekebilir)
TAX_BRACKETS_TRY = [
    (0, 110000, 0.15),
    (110000, 230000, 0.20),
    (230000, 580000, 0.27),
    (580000, 3000000, 0.35),
    (3000000, float("inf"), 0.40),
]
US_WITHHOLDING_TAX = 0.15     # ABD temettu reteni %15

# Yatirim simulasyon ayarlari
SIMULATION_YEARS_BACK = 2     # 2 yila kadar geri donuk analiz
DEFAULT_INVESTMENT_USD = 1000  # Her zamani $1000 ustunden ornek

# X platformu ayarlari
X_MAX_TWEET_LENGTH = 280
X_HASHTAGS = ["#Temettu", "#AmerikanHisse", "#DolarGetirisi", "#Yatirim", "#Borsa"]

# Gunluk rapor
DAILY_REPORT_ENABLED = True

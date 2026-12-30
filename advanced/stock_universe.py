"""
Genisletilmis Hisse Evreni (Expanded Stock Universe)

S&P 500, NASDAQ ve NYSE'den yuksek likiditeli hisseler.
Sektor bazli siniflandirma ile gelismis skorlama icin.
"""

from __future__ import annotations

from typing import Dict, List, Set

# ================================================================
# SECTOR TANIMLARI
# ================================================================

SECTORS = {
    "TECH": "Teknoloji",
    "HEALTH": "Saglik",
    "FINANCE": "Finans",
    "ENERGY": "Enerji",
    "CONSUMER": "Tuketici",
    "INDUSTRIAL": "Sanayi",
    "UTILITY": "Kamu Hizmeti",
    "REAL_ESTATE": "Gayrimenkul",
    "TELECOM": "Iletisim",
    "MATERIALS": "Malzeme",
    "STAPLES": "Temel Tuketim",
    "DISCRETIONARY": "Keyfi Tuketim",
}

# ================================================================
# S&P 500 EN BUYUK 150 HISSE (Piyasa Degerine Gore)
# ================================================================

SP500_TOP = {
    # --- TEKNOLOJI ---
    "AAPL": "TECH", "MSFT": "TECH", "NVDA": "TECH", "GOOGL": "TECH",
    "AMZN": "TECH", "META": "TECH", "TSLA": "TECH", "AVGO": "TECH",
    "AMD": "TECH", "NFLX": "TECH", "ADBE": "TECH", "CRM": "TECH",
    "INTC": "TECH", "CSCO": "TECH", "QCOM": "TECH", "TXN": "TECH",
    "AMAT": "TECH", "LRCX": "TECH", "KLAC": "TECH", "MU": "TECH",
    "PANW": "TECH", "CRWD": "TECH", "SNOW": "TECH", "PLTR": "TECH",
    "SHOP": "TECH", "UBER": "TECH", "ABNB": "TECH", "BKNG": "TECH",
    "MRVL": "TECH", "ADI": "TECH", "NXPI": "TECH", "MCHP": "TECH",
    "ORCL": "TECH", "IBM": "TECH", "NOW": "TECH", "INTU": "TECH",
    "AMTX": "TECH", "WDAY": "TECH", "TEAM": "TECH", "SNPS": "TECH",
    "CDNS": "TECH", "KLAC": "TECH", "ANSS": "TECH", "CTSH": "TECH",

    # --- SAGLIK ---
    "UNH": "HEALTH", "JNJ": "HEALTH", "LLY": "HEALTH", "PFE": "HEALTH",
    "MRK": "HEALTH", "ABBV": "HEALTH", "BMY": "HEALTH", "AMGN": "HEALTH",
    "GILD": "HEALTH", "CVS": "HEALTH", "CI": "HEALTH", "HUM": "HEALTH",
    "ANTM": "HEALTH", "MDT": "HEALTH", "SYK": "HEALTH", "BSX": "HEALTH",
    "ZTS": "HEALTH", "ISRG": "HEALTH", "EW": "HEALTH", "HOLX": "HEALTH",
    "DXCM": "HEALTH", "ALGN": "HEALTH", "BIIB": "HEALTH", "ILMN": "HEALTH",
    "MRNA": "HEALTH", "REGN": "HEALTH", "VRTX": "HEALTH", "TMO": "HEALTH",
    "DHR": "HEALTH", "ABT": "HEALTH", "BAX": "HEALTH", "BDX": "HEALTH",
    "CAH": "HEALTH", "MCK": "HEALTH", "SYK": "HEALTH", "HCA": "HEALTH",

    # --- FINANS ---
    "JPM": "FINANCE", "BAC": "FINANCE", "GS": "FINANCE", "MS": "FINANCE",
    "WFC": "FINANCE", "C": "FINANCE", "USB": "FINANCE", "PNC": "FINANCE",
    "TFC": "FINANCE", "BLK": "FINANCE", "SCHW": "FINANCE", "AXP": "FINANCE",
    "V": "FINANCE", "MA": "FINANCE", "SPGI": "FINANCE", "MCO": "FINANCE",
    "CB": "FINANCE", "PGR": "FINANCE", "TRV": "FINANCE", "AIG": "FINANCE",
    "ALL": "FINANCE", "MET": "FINANCE", "PRU": "FINANCE", "AFL": "FINANCE",

    # --- ENERJI ---
    "XOM": "ENERGY", "CVX": "ENERGY", "COP": "ENERGY", "SLB": "ENERGY",
    "EOG": "ENERGY", "PXD": "ENERGY", "PSX": "ENERGY", "VLO": "ENERGY",
    "MPC": "ENERGY", "OKE": "ENERGY", "WMB": "ENERGY", "EPD": "ENERGY",
    "ET": "ENERGY", "KMI": "ENERGY", "OXY": "ENERGY", "DVN": "ENERGY",

    # --- TUKETICI ---
    "PG": "STAPLES", "KO": "STAPLES", "PEP": "STAPLES", "MO": "STAPLES",
    "PM": "STAPLES", "CL": "STAPLES", "KMB": "STAPLES", "GIS": "STAPLES",
    "KHC": "STAPLES", "SYY": "STAPLES", "HSY": "STAPLES", "K": "STAPLES",
    "SJM": "STAPLES", "CAG": "STAPLES", "TSN": "STAPLES", "HRL": "STAPLES",
    "ADM": "STAPLES", "BG": "STAPLES", "USFD": "STAPLES",

    "MCD": "DISCRETIONARY", "SBUX": "DISCRETIONARY", "NKE": "DISCRETIONARY",
    "TGT": "DISCRETIONARY", "WMT": "DISCRETIONARY", "COST": "DISCRETIONARY",
    "KR": "DISCRETIONARY", "ROST": "DISCRETIONARY", "TJX": "DISCRETIONARY",
    "DLTR": "DISCRETIONARY", "BIG": "DISCRETIONARY", "CMG": "DISCRETIONARY",
    "YUM": "DISCRETIONARY", "CMG": "DISCRETIONARY", "ORLY": "DISCRETIONARY",
    "AZO": "DISCRETIONARY", "HD": "DISCRETIONARY", "LOW": "DISCRETIONARY",

    # --- SANAYI ---
    "CAT": "INDUSTRIAL", "DE": "INDUSTRIAL", "HON": "INDUSTRIAL",
    "GE": "INDUSTRIAL", "BA": "INDUSTRIAL", "LMT": "INDUSTRIAL",
    "RTX": "INDUSTRIAL", "UNP": "INDUSTRIAL", "CSX": "INDUSTRIAL",
    "NSC": "INDUSTRIAL", "FDX": "INDUSTRIAL", "UPS": "INDUSTRIAL",
    "MMM": "INDUSTRIAL", "EMR": "INDUSTRIAL", "ITW": "INDUSTRIAL",
    "PH": "INDUSTRIAL", "ROK": "INDUSTRIAL", "ETN": "INDUSTRIAL",
    "PAYX": "INDUSTRIAL", "ADP": "INDUSTRIAL", "GD": "INDUSTRIAL",
    "NOC": "INDUSTRIAL", "LHX": "INDUSTRIAL", "TDG": "INDUSTRIAL",

    # --- KAMU HIZMETI ---
    "NEE": "UTILITY", "DUK": "UTILITY", "SO": "UTILITY", "D": "UTILITY",
    "AEP": "UTILITY", "EXC": "UTILITY", "XEL": "UTILITY", "WEC": "UTILITY",
    "ES": "UTILITY", "AWK": "UTILITY", "ATO": "UTILITY", "CMS": "UTILITY",
    "DTE": "UTILITY", "PPL": "UTILITY", "FE": "UTILITY", "SRE": "UTILITY",

    # --- GAYRIMENKUL ---
    "PLD": "REAL_ESTATE", "AMT": "REAL_ESTATE", "EQIX": "REAL_ESTATE",
    "SPG": "REAL_ESTATE", "PSA": "REAL_ESTATE", "WELL": "REAL_ESTATE",
    "DLR": "REAL_ESTATE", "CCI": "REAL_ESTATE", "IRM": "REAL_ESTATE",
    "SBAC": "REAL_ESTATE", "EXR": "REAL_ESTATE", "VICI": "REAL_ESTATE",
    "O": "REAL_ESTATE", "AVB": "REAL_ESTATE", "EQR": "REAL_ESTATE",
    "UDR": "REAL_ESTATE", "VTR": "REAL_ESTATE", "WY": "REAL_ESTATE",

    # --- ILETISIM ---
    "VZ": "TELECOM", "T": "TELECOM", "CMCSA": "TELECOM", "DIS": "TELECOM",
    "NFLX": "TELECOM", "WBD": "TELECOM", "PARA": "TELECOM",
    "TMUS": "TELECOM", "CHTR": "TELECOM", "LUMN": "TELECOM",

    # --- MALZEME ---
    "LIN": "MATERIALS", "APD": "MATERIALS", "SHW": "MATERIALS",
    "ECL": "MATERIALS", "FCX": "MATERIALS", "NEM": "MATERIALS",
    "NUE": "MATERIALS", "STLD": "MATERIALS", "DOW": "MATERIALS",
    "DD": "MATERIALS", "LYB": "MATERIALS", "CE": "MATERIALS",
}

# ================================================================
# SIRKET ADLARI
# ================================================================

COMPANY_NAMES: Dict[str, str] = {
    # Teknoloji
    "AAPL": "Apple Inc.", "MSFT": "Microsoft Corporation",
    "NVDA": "NVIDIA Corporation", "GOOGL": "Alphabet Inc. (Google)",
    "AMZN": "Amazon.com Inc.", "META": "Meta Platforms Inc.",
    "TSLA": "Tesla Inc.", "AVGO": "Broadcom Inc.",
    "AMD": "Advanced Micro Devices", "NFLX": "Netflix Inc.",
    "ADBE": "Adobe Inc.", "CRM": "Salesforce Inc.",
    "INTC": "Intel Corporation", "CSCO": "Cisco Systems",
    "QCOM": "Qualcomm Inc.", "TXN": "Texas Instruments",
    "AMAT": "Applied Materials", "LRCX": "Lam Research",
    "KLAC": "KLA Corporation", "MU": "Micron Technology",
    "PANW": "Palo Alto Networks", "CRWD": "CrowdStrike Holdings",
    "SNOW": "Snowflake Inc.", "PLTR": "Palantir Technologies",
    "SHOP": "Shopify Inc.", "UBER": "Uber Technologies",
    "ABNB": "Airbnb Inc.", "BKNG": "Booking Holdings",
    "MRVL": "Marvell Technology", "ADI": "Analog Devices",
    "NXPI": "NXP Semiconductors", "MCHP": "Microchip Technology",
    "ORCL": "Oracle Corporation", "IBM": "IBM Corporation",
    "NOW": "ServiceNow Inc.", "INTU": "Intuit Inc.",
    "WDAY": "Workday Inc.", "TEAM": "Atlassian Corporation",
    "SNPS": "Synopsys Inc.", "CDNS": "Cadence Design Systems",
    "ANSS": "ANSYS Inc.", "CTSH": "Cognizant Technology",

    # Saglik
    "UNH": "UnitedHealth Group", "JNJ": "Johnson & Johnson",
    "LLY": "Eli Lilly and Company", "PFE": "Pfizer Inc.",
    "MRK": "Merck & Co.", "ABBV": "AbbVie Inc.",
    "BMY": "Bristol-Myers Squibb", "AMGN": "Amgen Inc.",
    "GILD": "Gilead Sciences", "CVS": "CVS Health",
    "CI": "Cigna Group", "HUM": "Humana Inc.",
    "ANTM": "Anthem Inc.", "MDT": "Medtronic plc",
    "SYK": "Stryker Corporation", "BSX": "Boston Scientific",
    "ZTS": "Zoetis Inc.", "ISRG": "Intuitive Surgical",
    "EW": "Edwards Lifesciences", "HOLX": "Hologic Inc.",
    "DXCM": "DexCom Inc.", "ALGN": "Align Technology",
    "BIIB": "Biogen Inc.", "ILMN": "Illumina Inc.",
    "MRNA": "Moderna Inc.", "REGN": "Regeneron Pharmaceuticals",
    "VRTX": "Vertex Pharmaceuticals", "TMO": "Thermo Fisher Scientific",
    "DHR": "Danaher Corporation", "ABT": "Abbott Laboratories",
    "BAX": "Baxter International", "BDX": "Becton Dickinson",
    "CAH": "Cardinal Health", "MCK": "McKesson Corporation",
    "HCA": "HCA Healthcare",

    # Finans
    "JPM": "JPMorgan Chase", "BAC": "Bank of America",
    "GS": "Goldman Sachs", "MS": "Morgan Stanley",
    "WFC": "Wells Fargo", "C": "Citigroup",
    "USB": "U.S. Bancorp", "PNC": "PNC Financial Services",
    "TFC": "Truist Financial", "BLK": "BlackRock Inc.",
    "SCHW": "Charles Schwab", "AXP": "American Express",
    "V": "Visa Inc.", "MA": "Mastercard Inc.",
    "SPGI": "S&P Global Inc.", "MCO": "Moody's Corporation",
    "CB": "Chubb Limited", "PGR": "Progressive Corporation",
    "TRV": "The Travelers Companies", "AIG": "American International Group",
    "ALL": "The Allstate Corporation", "MET": "MetLife Inc.",
    "PRU": "Prudential Financial", "AFL": "Aflac Inc.",

    # Enerji
    "XOM": "ExxonMobil", "CVX": "Chevron",
    "COP": "ConocoPhillips", "SLB": "Schlumberger",
    "EOG": "EOG Resources", "PXD": "Pioneer Natural Resources",
    "PSX": "Phillips 66", "VLO": "Valero Energy",
    "MPC": "Marathon Petroleum", "OKE": "ONEOK Inc.",
    "WMB": "Williams Companies", "EPD": "Enterprise Products Partners",
    "ET": "Energy Transfer", "KMI": "Kinder Morgan",
    "OXY": "Occidental Petroleum", "DVN": "Devon Energy",

    # Tuketim
    "PG": "Procter & Gamble", "KO": "Coca-Cola",
    "PEP": "PepsiCo", "MO": "Altria Group",
    "PM": "Philip Morris International", "CL": "Colgate-Palmolive",
    "KMB": "Kimberly-Clark", "GIS": "General Mills",
    "KHC": "Kraft Heinz", "SYY": "Sysco Corporation",
    "HSY": "The Hershey Company", "K": "Kellanova",
    "SJM": "J.M. Smucker", "CAG": "Conagra Brands",
    "TSN": "Tyson Foods", "HRL": "Hormel Foods",
    "ADM": "Archer-Daniels-Midland", "BG": "Bunge Limited",
    "USFD": "US Foods Holding",

    "MCD": "McDonald's Corporation", "SBUX": "Starbucks Corporation",
    "NKE": "NIKE Inc.", "TGT": "Target Corporation",
    "WMT": "Walmart Inc.", "COST": "Costco Wholesale",
    "KR": "The Kroger Company", "ROST": "Ross Stores",
    "TJX": "TJX Companies", "DLTR": "Dollar Tree",
    "CMG": "Chipotle Mexican Grill", "YUM": "Yum Brands",
    "ORLY": "O'Reilly Automotive", "AZO": "AutoZone",
    "HD": "The Home Depot", "LOW": "Lowe's Companies",

    # Sanayi
    "CAT": "Caterpillar Inc.", "DE": "Deere & Company",
    "HON": "Honeywell International", "GE": "General Electric",
    "BA": "The Boeing Company", "LMT": "Lockheed Martin",
    "RTX": "RTX Corporation", "UNP": "Union Pacific",
    "CSX": "CSX Corporation", "NSC": "Norfolk Southern",
    "FDX": "FedEx Corporation", "UPS": "United Parcel Service",
    "MMM": "3M Company", "EMR": "Emerson Electric",
    "ITW": "Illinois Tool Works", "PH": "Parker-Hannifin",
    "ROK": "Rockwell Automation", "ETN": "Eaton Corporation",
    "PAYX": "Paychex Inc.", "ADP": "Automatic Data Processing",
    "GD": "General Dynamics", "NOC": "Northrop Grumman",
    "LHX": "L3Harris Technologies", "TDG": "TransDigm Group",

    # Kamu Hizmeti
    "NEE": "NextEra Energy", "DUK": "Duke Energy",
    "SO": "Southern Company", "D": "Dominion Energy",
    "AEP": "American Electric Power", "EXC": "Exelon Corporation",
    "XEL": "Xcel Energy", "WEC": "WEC Energy Group",
    "ES": "Eversource Energy", "AWK": "American Water Works",
    "ATO": "Atmos Energy", "CMS": "CMS Energy",
    "DTE": "DTE Energy", "PPL": "PPL Corporation",
    "FE": "FirstEnergy Corp.", "SRE": "Sempra Energy",

    # Gayrimenkul
    "PLD": "Prologis Inc.", "AMT": "American Tower",
    "EQIX": "Equinix Inc.", "SPG": "Simon Property Group",
    "PSA": "Public Storage", "WELL": "Welltower Inc.",
    "DLR": "Digital Realty Trust", "CCI": "Crown Castle",
    "IRM": "Iron Mountain Inc.", "SBAC": "SBA Communications",
    "EXR": "Extra Space Storage", "VICI": "VICI Properties",
    "O": "Realty Income Corporation", "AVB": "AvalonBay Communities",
    "EQR": "Equity Residential", "UDR": "UDR Inc.",
    "VTR": "Ventas Inc.", "WY": "Weyerhaeuser Company",

    # Iletisim
    "VZ": "Verizon Communications", "T": "AT&T Inc.",
    "CMCSA": "Comcast Corporation", "DIS": "The Walt Disney Company",
    "WBD": "Warner Bros. Discovery", "PARA": "Paramount Global",
    "TMUS": "T-Mobile US", "CHTR": "Charter Communications",
    "LUMN": "Lumen Technologies",

    # Malzeme
    "LIN": "Linde plc", "APD": "Air Products and Chemicals",
    "SHW": "Sherwin-Williams Company", "ECL": "Ecolab Inc.",
    "FCX": "Freeport-McMoRan", "NEM": "Newmont Corporation",
    "NUE": "Nucor Corporation", "STLD": "Steel Dynamics",
    "DOW": "Dow Inc.", "DD": "DuPont de Nemours",
    "LYB": "LyondellBasell Industries", "CE": "Celanese Corporation",
}

# ================================================================
# SECTOR ETF'LERI (Sektor performansi icin)
# ================================================================

SECTOR_ETFS = {
    "TECH": "XLK",          # Technology Select Sector SPDR
    "HEALTH": "XLV",        # Health Care Select Sector SPDR
    "FINANCE": "XLF",       # Financial Select Sector SPDR
    "ENERGY": "XLE",        # Energy Select Sector SPDR
    "CONSUMER": "XLY",      # Consumer Discretionary Select Sector SPDR
    "STAPLES": "XLP",       # Consumer Staples Select Sector SPDR
    "INDUSTRIAL": "XLI",    # Industrial Select Sector SPDR
    "UTILITY": "XLU",       # Utilities Select Sector SPDR
    "REAL_ESTATE": "XLRE",  # Real Estate Select Sector SPDR
    "TELECOM": "XTL",       # Communication Services Select Sector SPDR
    "MATERIALS": "XLB",     # Materials Select Sector SPDR
}

# ================================================================
# DUSUK RISKLI HISSLER (Istikrarli, guvenli)
# ================================================================

LOW_RISK_TICKERS: Set[str] = {
    # Tuketim - kriz direcli
    "PG", "KO", "PEP", "CL", "KMB", "GIS", "HSY", "SYY",
    "MCD", "WMT", "COST", "NKE", "TGT",
    # Saglik - istikrari gelir
    "JNJ", "MRK", "PFE", "ABBV", "UNH", "CVS", "MDT", "ABT",
    # Kamu Hizmeti - regulasyon korumali
    "NEE", "DUK", "SO", "D", "XEL", "WEC",
    # Iletisim - yuksek temettu
    "VZ", "T", "CMCSA",
    # Finans - buyuk ve istikrarli
    "JPM", "BAC", "WFC", "BLK", "V", "MA",
    # Sanayi - guclu nakit uretimi
    "HON", "CAT", "UNP", "MMM", "EMR",
    # Enerji - yuksek temettu
    "XOM", "CVX",
}

# ================================================================
# YUKSEK BUYUME HISSLERI (Teknoloji, inovasyon)
# ================================================================

HIGH_GROWTH_TICKERS: Set[str] = {
    "NVDA", "AMD", "PLTR", "CRWD", "PANW", "SNOW", "SHOP",
    "MRVL", "AVGO", "ANET", "NET", "DDOG", "SNOW", "COIN",
    "UBER", "ABNB", "TSLA", "META", "GOOGL",
}


def get_all_tickers() -> List[str]:
    """Tum takip edilen hisseleri dondurur."""
    return sorted(SP500_TOP.keys())


def get_sector(ticker: str) -> str:
    """Bir hissenin sektorunu dondurur."""
    return SP500_TOP.get(ticker, "OTHER")


def get_company_name(ticker: str) -> str:
    """Bir hissenin sirket adini dondurur."""
    return COMPANY_NAMES.get(ticker, ticker)


def get_sector_etf(sector: str) -> str:
    """Bir sektorun ETF'ini dondurur."""
    return SECTOR_ETFS.get(sector, "SPY")


def is_low_risk(ticker: str) -> bool:
    """Dusuk riskli hisse mi kontrol eder."""
    return ticker in LOW_RISK_TICKERS


def is_high_growth(ticker: str) -> bool:
    """Yuksek buyume hissesi mi kontrol eder."""
    return ticker in HIGH_GROWTH_TICKERS


def get_tickers_by_sector(sector: str) -> List[str]:
    """Belirli sektorun hisselerini dondurur."""
    return [t for t, s in SP500_TOP.items() if s == sector]


def get_top_by_sector(count_per_sector: int = 5) -> List[str]:
    """Her sektorden en iyi hisseleri dondurur."""
    result = []
    for sector in SECTORS:
        tickers = get_tickers_by_sector(sector)
        result.extend(tickers[:count_per_sector])
    return result


# ================================================================
# ISTATISTIKLER
# ================================================================

def get_universe_stats() -> Dict[str, Any]:
    """Hisse evreni istatistiklerini dondurur."""
    from typing import Any

    total = len(SP500_TOP)
    sectors_count = {}
    for sector in SECTORS:
        count = len(get_tickers_by_sector(sector))
        if count > 0:
            sectors_count[sector] = count

    return {
        "total_stocks": total,
        "sectors_count": len(sectors_count),
        "low_risk_count": len(LOW_RISK_TICKERS),
        "high_growth_count": len(HIGH_GROWTH_TICKERS),
        "sector_breakdown": sectors_count,
    }

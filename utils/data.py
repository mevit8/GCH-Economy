"""
Data loading and processing utilities for EconomicGCH.

Source workbook: data/GTAP_BAU_vs_NDC.xlsx
    QO   – sectoral output                (Geography, Sector, BAU, NDC, NDC vs BAU)
    QFE  – primary factor demand          (same layout)
    QXW  – export volumes                 (same layout)
    EV   – equivalent variation (welfare) (Geography, EV_BAU, EV_NDC, welfare % of BAU 2050 GDP)

Rows are matched by geography / sector *name*, never by position.  Values are
imported exactly as supplied (no rescaling, no recomputation of differences);
blank cells stay NaN and are shown as "No data" in the app.
"""

from __future__ import annotations

import warnings
from dataclasses import dataclass

import numpy as np
import pandas as pd

DATA_FILE = "data/GTAP_BAU_vs_NDC.xlsx"
N_COUNTRIES = 128

# Regional aggregates present at the bottom of every sheet — not plotted.
REGIONAL_AGGREGATES = {"Africa", "America", "Asia", "Europe"}

# ---------------------------------------------------------------------------
# Country name → ISO-3166 alpha-3 code (names exactly as in the workbook)
# ---------------------------------------------------------------------------
COUNTRY_ISO3 = {
    "Albania": "ALB", "Algeria": "DZA", "Argentina": "ARG", "Armenia": "ARM",
    "Austria": "AUT", "Azerbaijan": "AZE", "Bahrain": "BHR", "Bangladesh": "BGD",
    "Belgium": "BEL", "Benin": "BEN", "Bolivia": "BOL", "Botswana": "BWA",
    "Brazil": "BRA", "Brunei": "BRN", "Bulgaria": "BGR", "Burkina Faso": "BFA",
    "Cambodia": "KHM", "Cameroon": "CMR", "Canada": "CAN", "Chad": "TCD",
    "Chile": "CHL", "China": "CHN", "Colombia": "COL", "Costa Rica": "CRI",
    "Croatia": "HRV", "Cyprus": "CYP", "Czechia": "CZE", "Côte d'Ivoire": "CIV",
    "Democratic Republic of the Congo": "COD", "Denmark": "DNK",
    "Dominican Republic": "DOM", "Ecuador": "ECU", "Egypt": "EGY",
    "El Salvador": "SLV", "Equatorial Guinea": "GNQ", "Estonia": "EST",
    "Eswatini": "SWZ", "Ethiopia": "ETH", "Finland": "FIN", "France": "FRA",
    "Gabon": "GAB", "Georgia": "GEO", "Germany": "DEU", "Ghana": "GHA",
    "Greece": "GRC", "Guatemala": "GTM", "Haiti": "HTI", "Honduras": "HND",
    "Hong Kong": "HKG", "Hungary": "HUN", "India": "IND", "Indonesia": "IDN",
    "Iran": "IRN", "Iraq": "IRQ", "Ireland": "IRL", "Israel": "ISR",
    "Italy": "ITA", "Jamaica": "JAM", "Japan": "JPN", "Jordan": "JOR",
    "Kazakhstan": "KAZ", "Kenya": "KEN", "Kuwait": "KWT", "Kyrgyzstan": "KGZ",
    "Laos": "LAO", "Latvia": "LVA", "Lebanon": "LBN", "Lithuania": "LTU",
    "Luxembourg": "LUX", "Madagascar": "MDG", "Malaysia": "MYS", "Malta": "MLT",
    "Mauritius": "MUS", "Mexico": "MEX", "Mongolia": "MNG", "Morocco": "MAR",
    "Mozambique": "MOZ", "Namibia": "NAM", "Nepal": "NPL", "Netherlands": "NLD",
    "Nicaragua": "NIC", "Niger": "NER", "Nigeria": "NGA", "Norway": "NOR",
    "Oman": "OMN", "Pakistan": "PAK", "Panama": "PAN", "Paraguay": "PRY",
    "Peru": "PER", "Philippines": "PHL", "Poland": "POL", "Portugal": "PRT",
    "Qatar": "QAT", "Republic of the Congo": "COG", "Romania": "ROU",
    "Rwanda": "RWA", "Saudi Arabia": "SAU", "Senegal": "SEN", "Serbia": "SRB",
    "Singapore": "SGP", "Slovakia": "SVK", "Slovenia": "SVN",
    "South Africa": "ZAF", "South Korea": "KOR", "Spain": "ESP",
    "Sri Lanka": "LKA", "Sudan": "SDN", "Sweden": "SWE", "Switzerland": "CHE",
    "Syria": "SYR", "Taiwan": "TWN", "Tajikistan": "TJK", "Tanzania": "TZA",
    "Thailand": "THA", "Togo": "TGO", "Trinidad and Tobago": "TTO",
    "Tunisia": "TUN", "Turkey": "TUR", "Uganda": "UGA",
    "United Arab Emirates": "ARE", "United Kingdom": "GBR",
    "United States": "USA", "Uruguay": "URY", "Uzbekistan": "UZB",
    "Venezuela": "VEN", "Vietnam": "VNM", "Zambia": "ZMB", "Zimbabwe": "ZWE",
}

# ---------------------------------------------------------------------------
# Sectors — the seven plotted sectors, in display order.
# "Industry" and the transport sub-sectors (Terrestrial / Air / Water) are in
# the workbook but deliberately excluded; Transport is the supplied aggregate.
# ---------------------------------------------------------------------------
SECTORS = [
    "Agriculture",
    "Transport",
    "Services",
    "Fossil Energy",
    "Electricity",
    "Energy intensive industries",
    "Other industries",
]

SECTOR_META = {
    "Agriculture": {
        "icon": "🌾",
        "description": (
            "Primary production of crops, livestock, fisheries and forestry. "
            "Strongly linked to land, water availability, food security and rural income."
        ),
    },
    "Transport": {
        "icon": "🚢",
        "description": (
            "Mobility and freight activities (land, air and water) connecting households, "
            "firms, tourism and trade. A major driver of fuel use and emissions."
        ),
    },
    "Services": {
        "icon": "🏦",
        "description": (
            "Market and public services supporting households, businesses, tourism and "
            "public welfare. Less energy-intensive per unit of output but large and "
            "fast-growing in many economies."
        ),
    },
    "Fossil Energy": {
        "icon": "🛢️",
        "description": (
            "Extraction and refining of fossil fuels — coal, crude oil, natural gas "
            "and petroleum products."
        ),
    },
    "Electricity": {
        "icon": "⚡",
        "description": "Generation, transmission and distribution of electricity.",
    },
    "Energy intensive industries": {
        "icon": "🏭",
        "description": (
            "Heavy industries with high energy use per unit of output, such as "
            "chemicals, metals, non-metallic minerals and paper."
        ),
    },
    "Other industries": {
        "icon": "🔧",
        "description": (
            "Remaining manufacturing and industrial activities not classified as "
            "energy-intensive."
        ),
    },
}

# ---------------------------------------------------------------------------
# Scenarios — one shared selector across all result tabs
# ---------------------------------------------------------------------------
SCENARIOS = {
    "BAU": {
        "label": "Business-as-usual (BAU)",
        "description": (
            "Future pathway without additional climate policy intervention. "
            "Economic activity evolves under SSP2–RCP4.5 ('middle-of-the-road'), "
            "with changes in GDP, capital, population and land use from LandGCH."
        ),
    },
    "NC": {
        "label": "National Commitments (NC)",
        "description": (
            "Policy-driven pathway in which countries implement their Nationally Determined "
            "Contributions (NDCs). The economic system responds to climate-policy shocks "
            "such as changes in energy use, emissions constraints and carbon taxes."
        ),
    },
    "NC vs BAU": {
        "label": "NC vs BAU",
        "description": (
            "Effect of the National Commitments relative to business-as-usual in 2050, "
            "as supplied by the model (not recomputed from the BAU and NC columns)."
        ),
    },
}

# Worksheet columns per scenario
SECTORAL_COLUMNS = {
    "BAU": "BAU_Growth_2017_2050_pct",
    "NC": "NDC_Growth_2017_2050_pct",
    "NC vs BAU": "NDC_vs_BAU_2050_pct",
}
EV_COLUMNS = {
    "BAU": "EV_BAU",
    "NC": "EV_NDC",
    "NC vs BAU": "Welfare_Effect_pct_BAU_2050_GDP",
}

# ---------------------------------------------------------------------------
# Result categories (one tab each)
# ---------------------------------------------------------------------------
RESULTS = {
    "QO": {
        "label": "Sectoral output",
        "noun": "sectoral output",
        "note": None,
    },
    "QFE": {
        "label": "Primary factor demand",
        "noun": "primary factor demand",
        "note": (
            "Sector-level demand for primary factors as supplied by the model. "
            "The series is not disaggregated by factor type (e.g. labour, capital, land)."
        ),
    },
    "QXW": {
        "label": "Export volumes",
        "noun": "export volumes",
        "note": None,
    },
    "EV": {
        "label": "Economic welfare – Equivalent Variation",
        "noun": "economic welfare (equivalent variation)",
        "note": None,
    },
}
SECTORAL_RESULTS = ["QO", "QFE", "QXW"]


@dataclass(frozen=True)
class Measure:
    """How a (result, scenario) combination is labelled and formatted."""

    kind: str          # "pct" or "usd"
    unit: str          # short unit label, e.g. "% change, 2017–2050"
    colorbar: str      # colour-bar title (may contain <br>)

    def fmt(self, value) -> str:
        if value is None or pd.isna(value):
            return "No data"
        if self.kind == "usd":
            return f"{value:,.0f} USD million"
        return f"{value:+.1f}%"


def get_measure(result: str, scenario: str) -> Measure:
    if result == "EV":
        if scenario == "NC vs BAU":
            return Measure("pct", "% of BAU 2050 GDP", "% of BAU<br>2050 GDP")
        return Measure("usd", "USD million", "USD million")
    if scenario == "NC vs BAU":
        return Measure("pct", "% difference vs BAU, 2050", "% diff. vs<br>BAU, 2050")
    return Measure("pct", "% change, 2017–2050", "% change<br>2017–2050")


# ---------------------------------------------------------------------------
# Loaders
# ---------------------------------------------------------------------------

def _clean_names(s: pd.Series) -> pd.Series:
    return s.astype(str).str.strip()


def _attach_iso3(df: pd.DataFrame) -> pd.DataFrame:
    df["iso3"] = df["country"].map(COUNTRY_ISO3)
    unmapped = sorted(df.loc[df["iso3"].isna(), "country"].unique())
    if unmapped:
        warnings.warn(f"No ISO-3 code for: {', '.join(unmapped)} — not shown on maps.")
    return df


def load_sectoral(sheet: str, filepath: str = DATA_FILE) -> pd.DataFrame:
    """
    Load a QO / QFE / QXW sheet in long format.

    Returns columns: country, iso3, sector, BAU, NC, NC vs BAU
    (country × the seven selected sectors; regional aggregates removed).
    """
    raw = pd.read_excel(filepath, sheet_name=sheet)
    raw = raw.rename(columns={raw.columns[0]: "Geography", raw.columns[1]: "Sector"})
    raw["Geography"] = _clean_names(raw["Geography"])
    raw["Sector"] = _clean_names(raw["Sector"])

    df = raw[
        ~raw["Geography"].isin(REGIONAL_AGGREGATES) & raw["Sector"].isin(SECTORS)
    ].copy()

    # Validate shape: every country should have each of the seven sectors once.
    if df.duplicated(["Geography", "Sector"]).any():
        raise ValueError(f"{sheet}: duplicate Geography/Sector rows in {filepath}")
    n_countries = df["Geography"].nunique()
    if n_countries != N_COUNTRIES or len(df) != N_COUNTRIES * len(SECTORS):
        warnings.warn(
            f"{sheet}: expected {N_COUNTRIES} countries × {len(SECTORS)} sectors "
            f"({N_COUNTRIES * len(SECTORS)} rows), found {n_countries} countries / {len(df)} rows."
        )

    out = pd.DataFrame(
        {
            "country": df["Geography"],
            "sector": df["Sector"],
            **{scen: pd.to_numeric(df[col], errors="coerce") for scen, col in SECTORAL_COLUMNS.items()},
        }
    ).reset_index(drop=True)
    return _attach_iso3(out)


def load_ev(filepath: str = DATA_FILE) -> pd.DataFrame:
    """
    Load the EV sheet. Returns columns: country, iso3, BAU, NC, NC vs BAU
    (one row per country; regional aggregates removed).
    """
    raw = pd.read_excel(filepath, sheet_name="EV")
    raw = raw.rename(columns={raw.columns[0]: "Geography"})
    raw["Geography"] = _clean_names(raw["Geography"])

    df = raw[~raw["Geography"].isin(REGIONAL_AGGREGATES)].copy()
    if df["Geography"].duplicated().any():
        raise ValueError(f"EV: duplicate Geography rows in {filepath}")
    if len(df) != N_COUNTRIES:
        warnings.warn(f"EV: expected {N_COUNTRIES} countries, found {len(df)}.")

    out = pd.DataFrame(
        {
            "country": df["Geography"],
            **{scen: pd.to_numeric(df[col], errors="coerce") for scen, col in EV_COLUMNS.items()},
        }
    ).reset_index(drop=True)
    return _attach_iso3(out)


def sector_values(df: pd.DataFrame, sector: str, scenario: str) -> pd.DataFrame:
    """Country-level values for one sector & scenario: columns country, iso3, value."""
    sub = df.loc[df["sector"] == sector, ["country", "iso3", scenario]]
    return sub.rename(columns={scenario: "value"}).reset_index(drop=True)


def get_summary_stats(values: pd.Series) -> dict:
    """Summary statistics over non-blank values."""
    col = values.dropna()
    return {
        "mean": col.mean() if len(col) else np.nan,
        "median": col.median() if len(col) else np.nan,
        "n_positive": int((col > 0).sum()),
        "n_negative": int((col < 0).sum()),
        "n_missing": int(values.isna().sum()),
    }

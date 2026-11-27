# EconomicGCH

**Economic System Explorer** — part of the Global Climate Hub platform.

Built on GTAP-E (Burniaux & Truong, 2002), a multi-region, multi-sector
Computable General Equilibrium model that explicitly represents energy
commodities and fossil-fuel CO₂ emissions.

## Pages

| Page | Description |
|------|-------------|
| **Introduction** | Overview of the CGE approach, model and scenarios |
| **Methodology** | How GTAP-E works: shocks, agent responses, new equilibrium |
| **Explore results** | Interactive world maps in four tabs — sectoral output, primary factor demand, export volumes and economic welfare (EV) |

## Sectors

Agriculture · Transport · Services · Fossil Energy · Electricity ·
Energy intensive industries · Other industries

## Scenarios

- **BAU** — Business-as-usual (SSP2–RCP4.5, no additional climate policy)
- **NC** — National Commitments (NDCs)
- **NC vs BAU** — Effect of NC relative to BAU in 2050

## Setup

```bash
# 1. Clone
git clone <repo-url>
cd economicgch

# 2. Create virtual environment
python -m venv .venv
source .venv/bin/activate      # Windows: .venv\Scripts\activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Run
streamlit run streamlit_app.py
```

## Project structure

```
economicgch/
├── streamlit_app.py        # Entry point & navigation
├── app_pages/
│   ├── introduction.py     # Introduction tab
│   ├── methodology.py      # Methodology tab
│   └── results.py          # Explore results tab (maps)
├── utils/
│   └── data.py             # Data loading, ISO-3 mapping, stats
├── data/
│   └── GTAP_BAU_vs_NDC.xlsx  # GTAP-E results: QO, QFE, QXW, EV sheets
├── .streamlit/
│   └── config.toml         # Theme & layout configuration
├── requirements.txt
├── .gitignore
└── README.md
```

## Data

`data/GTAP_BAU_vs_NDC.xlsx` holds the GTAP-E results for 128 countries plus
four regional aggregates (Africa, America, Asia, Europe — not plotted):

| Sheet | Content | BAU / NC columns | NC vs BAU column |
|---|---|---|---|
| `QO` | Sectoral output | `BAU_Growth_2017_2050_pct`, `NDC_Growth_2017_2050_pct` (% change 2017–2050) | `NDC_vs_BAU_2050_pct` (% difference, 2050) |
| `QFE` | Primary factor demand | same | same |
| `QXW` | Export volumes | same | same |
| `EV` | Equivalent variation | `EV_BAU`, `EV_NDC` (USD million) | `Welfare_Effect_pct_BAU_2050_GDP` (% of BAU 2050 GDP) |

Rows are matched by geography and sector name. Only seven sectors are
plotted; `Industry` and the transport sub-sectors are ignored. Values are
used exactly as supplied; blank cells show as "No data".

## References

- Hertel, T. W. (Ed.) (1997). *Global Trade Analysis*. Cambridge University Press.
- Burniaux, J.-M., & Truong, T. P. (2002). GTAP-E. GTAP Technical Paper No. 16.
- Aguiar, A., et al. (2022). The GTAP Data Base: Version 11. *JGEA*, 7(2).
- Dixon, P. B., & Jorgenson, D. W. (Eds.) (2013). *Handbook of CGE Modeling*. Elsevier.

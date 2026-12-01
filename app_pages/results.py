"""Explore results page — four result tabs sharing one scenario selector."""

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from utils.data import (
    DATA_FILE,
    RESULTS,
    SCENARIOS,
    SECTORAL_RESULTS,
    SECTOR_META,
    SECTORS,
    Measure,
    get_measure,
    get_summary_stats,
    load_ev,
    load_sectoral,
    sector_values,
)

# ---------------------------------------------------------------------------
# Colours (from the shared GCH theme)
# ---------------------------------------------------------------------------
NEG_COLOR = "#C62828"     # negative pole
POS_COLOR = "#1B6CA8"     # positive pole
MID_COLOR = "#E3E7EB"     # neutral grey midpoint
NO_DATA_COLOR = "#8E99A4" # "No data" fill — darker than the midpoint
LAND_COLOR = "#FFFFFF"    # countries not covered by the model

DIVERGING = [[0.0, NEG_COLOR], [0.5, MID_COLOR], [1.0, POS_COLOR]]
SEQUENTIAL = [[0.0, "#EEF4FB"], [0.5, "#3D8FBF"], [1.0, "#0A2D52"]]

CLIP_QUANTILE = 0.95  # colour range covers 95% of |values|; hover shows exact values


# ---------------------------------------------------------------------------
# Cached data
# ---------------------------------------------------------------------------

@st.cache_data(show_spinner="Loading GTAP results…")
def _load_all(filepath: str) -> dict[str, pd.DataFrame]:
    data = {sheet: load_sectoral(sheet, filepath) for sheet in SECTORAL_RESULTS}
    data["EV"] = load_ev(filepath)
    return data


# ---------------------------------------------------------------------------
# Map
# ---------------------------------------------------------------------------

def _color_encoding(values: pd.Series, measure: Measure) -> tuple[np.ndarray, dict, str]:
    """Return (z, colour-axis kwargs, caption about the colour scale)."""
    v = values.to_numpy(dtype=float)

    if measure.kind == "usd" and (v > 0).all():
        # EV levels span several orders of magnitude → log colour scale.
        z = np.log10(v)
        lo, hi = float(z.min()), float(z.max())
        ticks = np.arange(np.ceil(lo), np.floor(hi) + 1)
        return z, dict(
            colorscale=SEQUENTIAL,
            zmin=lo, zmax=hi,
            colorbar_tickvals=ticks,
            colorbar_ticktext=[f"{10 ** t:,.0f}" for t in ticks],
        ), "Logarithmic colour scale."

    lim = float(np.quantile(np.abs(v), CLIP_QUANTILE)) if len(v) else 1.0
    lim = lim or 1.0
    caption = ""
    if np.abs(v).max() > lim:
        caption = (
            f"Colour scale capped at ±{lim:,.0f}{'%' if measure.kind == 'pct' else ''} "
            f"({CLIP_QUANTILE:.0%} of countries); hover for exact values."
        )
    tick_suffix = "%" if measure.kind == "pct" else ""
    return np.clip(v, -lim, lim), dict(
        colorscale=DIVERGING, zmin=-lim, zmax=lim,
        colorbar_ticksuffix=tick_suffix,
    ), caption


def _make_map(
    vals: pd.DataFrame,
    measure: Measure,
    selected_country: str | None,
    height: int = 320,
) -> tuple[go.Figure, str]:
    """Choropleth of `vals` (country, iso3, value). Blank values are shown as 'No data'."""
    vals = vals.dropna(subset=["iso3"])
    has = vals[vals["value"].notna()]
    missing = vals[vals["value"].isna()]

    fig = go.Figure()
    caption = ""

    if not has.empty:
        z, color_kw, caption = _color_encoding(has["value"], measure)
        colorbar = dict(
            title=dict(text=measure.colorbar, side="right"),
            thickness=12,
            len=0.75,
            tickformat=",.0f",
        )
        for k in list(color_kw):
            if k.startswith("colorbar_"):
                colorbar[k.removeprefix("colorbar_")] = color_kw.pop(k)
        fig.add_trace(
            go.Choropleth(
                locations=has["iso3"],
                z=z,
                text=has["country"],
                customdata=[measure.fmt(v) for v in has["value"]],
                hovertemplate=(
                    "<b>%{text}</b><br>"
                    f"{measure.unit}: " "%{customdata}<extra></extra>"
                ),
                marker_line_width=0.4,
                marker_line_color="white",
                colorbar=colorbar,
                **color_kw,
            )
        )

    if not missing.empty:
        fig.add_trace(
            go.Choropleth(
                locations=missing["iso3"],
                z=np.zeros(len(missing)),
                text=missing["country"],
                colorscale=[[0, NO_DATA_COLOR], [1, NO_DATA_COLOR]],
                showscale=False,
                hovertemplate="<b>%{text}</b><br>No data<extra></extra>",
                marker_line_width=0.4,
                marker_line_color="white",
            )
        )

    # Highlight selected country
    if selected_country:
        sel = vals[vals["country"] == selected_country]
        if not sel.empty:
            fig.add_trace(
                go.Choropleth(
                    locations=sel["iso3"],
                    z=[1],
                    colorscale=[[0, "rgba(0,0,0,0)"], [1, "rgba(0,0,0,0)"]],
                    showscale=False,
                    marker_line_color="#FF4B4B",
                    marker_line_width=2.5,
                    hoverinfo="skip",
                )
            )

    fig.update_layout(
        margin=dict(l=0, r=0, t=0, b=0),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        geo=dict(
            showframe=False,
            showcoastlines=True,
            coastlinecolor="rgba(128,128,128,0.3)",
            showland=True,
            landcolor=LAND_COLOR,
            showocean=True,
            oceancolor="rgba(210,230,250,0.4)",
            showlakes=False,
            projection_type="natural earth",
            bgcolor="rgba(0,0,0,0)",
        ),
        height=height,
    )
    if missing.shape[0]:
        caption = (caption + " " if caption else "") + "Dark grey = no data."
    return fig, caption


def _metrics_row(values: pd.Series, measure: Measure):
    stats = get_summary_stats(values)
    cols = st.columns(5 if stats["n_missing"] else 4)
    cols[0].metric("Mean", measure.fmt(stats["mean"]))
    cols[1].metric("Median", measure.fmt(stats["median"]))
    cols[2].metric("Countries > 0", str(stats["n_positive"]))
    cols[3].metric("Countries < 0", str(stats["n_negative"]))
    if stats["n_missing"]:
        cols[4].metric("No data", str(stats["n_missing"]))


def _country_callout(vals: pd.DataFrame, measure: Measure, selected_country: str | None, what: str):
    if not selected_country:
        return
    row = vals[vals["country"] == selected_country]
    if row.empty:
        return
    st.metric(label=f"{selected_country} — {what}", value=measure.fmt(row["value"].iloc[0]))


# ---------------------------------------------------------------------------
# Tabs
# ---------------------------------------------------------------------------

def _sector_card(df, result, sector, scenario, measure, selected_country):
    meta = SECTOR_META[sector]
    vals = sector_values(df, sector, scenario)

    st.markdown(f"### {meta['icon']} {sector}")
    st.caption(meta["description"])
    _country_callout(vals, measure, selected_country, measure.unit)

    fig, caption = _make_map(vals, measure, selected_country)
    st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})
    if caption:
        st.caption(caption)
    _metrics_row(vals["value"], measure)


def _country_bar(df, result, scenario, measure, sectors, selected_country):
    row = df[(df["country"] == selected_country) & df["sector"].isin(sectors)]
    row = row.set_index("sector").reindex(sectors)
    values = row[scenario]

    y = values.fillna(0)
    fig = go.Figure(
        go.Bar(
            x=sectors,
            y=y,
            marker_color=[
                NO_DATA_COLOR if pd.isna(v) else (POS_COLOR if v >= 0 else NEG_COLOR)
                for v in values
            ],
            marker_cornerradius=4,
            text=[measure.fmt(v) for v in values],
            textposition="outside",
            cliponaxis=False,
            customdata=[measure.fmt(v) for v in values],
            hovertemplate="<b>%{x}</b><br>" f"{measure.unit}: " "%{customdata}<extra></extra>",
        )
    )
    fig.update_layout(
        showlegend=False,
        margin=dict(l=0, r=0, t=30, b=0),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        yaxis=dict(
            title=f"{RESULTS[result]['label']} ({measure.unit})",
            ticksuffix="%",
            zeroline=True,
            zerolinecolor="rgba(128,128,128,0.6)",
            gridcolor="rgba(128,128,128,0.15)",
        ),
        xaxis_title="",
        height=340,
    )
    st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})


def _intro_line(result: str, scenario: str, measure: Measure, n: int):
    noun = RESULTS[result]["noun"]
    scen_label = SCENARIOS[scenario]["label"]
    if result == "EV":
        if scenario == "NC vs BAU":
            text = (
                f"Showing the **welfare effect of National Commitments relative to BAU**, "
                f"as **% of BAU 2050 GDP**."
            )
        else:
            text = (
                f"Showing **{noun}** under the **{scen_label}** scenario, "
                f"in **USD million**."
            )
    elif scenario == "NC vs BAU":
        text = (
            f"Showing the **% difference in {noun} in 2050** under National Commitments "
            f"relative to BAU."
        )
    else:
        text = (
            f"Showing the **% change in {noun} between 2017 and 2050** under the "
            f"**{scen_label}** scenario."
        )
    st.markdown(f"{text} Each map covers {n} countries from the GTAP dataset.")
    if RESULTS[result]["note"]:
        st.caption(RESULTS[result]["note"])


def _sectoral_tab(df, result, scenario, sectors, selected_country):
    measure = get_measure(result, scenario)
    _intro_line(result, scenario, measure, df["country"].nunique())

    if not sectors:
        st.warning("Select at least one sector from the sidebar to display results.")
        return

    pairs = [sectors[i: i + 2] for i in range(0, len(sectors), 2)]
    for pair in pairs:
        cols = st.columns(2)
        for col, sector in zip(cols, pair):
            with col:
                _sector_card(df, result, sector, scenario, measure, selected_country)
        st.space("small")

    if selected_country:
        st.divider()
        st.subheader(
            f":material/bar_chart: {selected_country} — {RESULTS[result]['label'].lower()} by sector"
        )
        _country_bar(df, result, scenario, measure, sectors, selected_country)


def _ev_tab(df, scenario, selected_country):
    measure = get_measure("EV", scenario)
    _intro_line("EV", scenario, measure, df["country"].nunique())

    vals = df[["country", "iso3", scenario]].rename(columns={scenario: "value"})
    what = (
        "welfare effect (% of BAU 2050 GDP)" if scenario == "NC vs BAU"
        else "equivalent variation (USD million)"
    )
    _country_callout(vals, measure, selected_country, what)

    fig, caption = _make_map(vals, measure, selected_country, height=480)
    st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})
    if caption:
        st.caption(caption)
    _metrics_row(vals["value"], measure)


# ---------------------------------------------------------------------------
# Main render
# ---------------------------------------------------------------------------

def render():
    data = _load_all(DATA_FILE)

    # ── Sidebar controls ────────────────────────────────────────────────────
    with st.sidebar:
        st.subheader(":material/tune: Controls")

        scenario = st.selectbox(
            "Scenario",
            options=list(SCENARIOS),
            format_func=lambda s: SCENARIOS[s]["label"],
            index=0,
            help="Applies to all four result tabs.",
        )
        st.caption(SCENARIOS[scenario]["description"])

        st.divider()

        countries = sorted(data["EV"]["country"].tolist())
        selected_country = st.selectbox(
            "Highlight country",
            options=["None"] + countries,
            index=0,
            help="Select a country to highlight on all maps and show its values.",
        )
        selected_country = None if selected_country == "None" else selected_country

        st.divider()

        sectors_to_show = st.multiselect(
            "Sectors to display",
            options=SECTORS,
            default=SECTORS,
            help="Applies to the sectoral output, factor demand and export tabs.",
        )
        # Keep the canonical sector order regardless of selection order
        sectors_to_show = [s for s in SECTORS if s in sectors_to_show]

    # ── Result tabs ─────────────────────────────────────────────────────────
    tab_keys = SECTORAL_RESULTS + ["EV"]
    tabs = st.tabs([RESULTS[k]["label"] for k in tab_keys])
    for key, tab in zip(tab_keys, tabs):
        with tab:
            if key == "EV":
                _ev_tab(data["EV"], scenario, selected_country)
            else:
                _sectoral_tab(data[key], key, scenario, sectors_to_show, selected_country)

    # ── Methodology note ────────────────────────────────────────────────────
    st.divider()
    with st.expander(":material/info: Methodology note", expanded=False):
        st.markdown(
            """
            **How these values were estimated:**
            The GTAP-E model starts from a global benchmark equilibrium calibrated
            to the GTAP Data Base v11. Scenarios are introduced as shocks (changes
            in GDP, capital, population, labour, land use and/or climate-policy
            targets). Prices and quantities adjust across all sectors and regions
            until a new equilibrium is found.

            - **BAU / NC** — sectoral results are the % change between 2017 and
              2050; welfare is the equivalent variation in USD million.
            - **NC vs BAU** — sectoral results are the % difference between the NC
              and BAU pathways in 2050; welfare is expressed as % of BAU 2050 GDP.

            Values are shown exactly as supplied by the model. Regional aggregates
            (Africa, America, Asia, Europe) are not plotted.
            """
        )

        st.markdown("**Modelling workflow**")
        _, img_col, _ = st.columns([1, 3, 1])
        with img_col:
            st.image(
                "assets/modelling_workflow.jpg",
                caption=(
                    "Scenario assessment workflow (2017–2050): BAU and NC scenarios → "
                    "GTAP-E → sectoral output growth → national water accounts → "
                    "basin allocation → Aqueduct 4.0 availability → basin water stress."
                ),
                width="stretch",
            )

        st.markdown(
            """
            *Source: Burniaux & Truong (2002), GTAP-E Technical Paper No. 16;
            Aguiar et al. (2022), GTAP Data Base v11.*
            """
        )


render()

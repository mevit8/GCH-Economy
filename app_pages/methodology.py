import streamlit as st

from utils.data import SECTORS, SECTOR_META

st.markdown(
    """
    The CGE model starts from an **initial equilibrium** of the world economy,
    where each firm buys inputs, employs labour and capital, sells output, trades
    with other regions, pays taxes and responds to prices.
    """
)

st.subheader("How a scenario works")

st.info("**:material/bolt: Shock introduction**\n\nA scenario is introduced as a shock — for example faster GDP growth, lower agricultural productivity, a land constraint, higher energy prices or a climate-policy target.", icon=":material/bolt:")
st.info("**:material/sync: Agent responses**\n\nThe model traces how firms, households and governments respond: producers change input use and production levels, consumers adjust demand, trade flows shift, and prices move to restore balance.", icon=":material/sync:")
st.info("**:material/check_circle: New equilibrium**\n\nA new economic equilibrium is reached and compared with the initial or reference pathway to quantify the effect of the shock.", icon=":material/check_circle:")

st.subheader("Sector groups")

for _sector in SECTORS:
    _meta = SECTOR_META[_sector]
    with st.expander(f"{_meta['icon']} {_sector}", expanded=False):
        st.markdown(_meta["description"])

st.caption(
    "Transport is the model's aggregate transport sector (land, air and water "
    "combined); the transport sub-sectors are not shown separately."
)

st.subheader("Key outputs")
st.markdown(
    """
    The **Explore results** tab presents four result categories as choropleth
    world maps, with one shared scenario selector (BAU, NC, NC vs BAU):

    | Result | Coverage | BAU / NC | NC vs BAU |
    |---|---|---|---|
    | **Sectoral output** (QO) | Seven sectors | % change, 2017–2050 | % difference vs BAU, 2050 |
    | **Primary factor demand** (QFE) | Seven sectors | % change, 2017–2050 | % difference vs BAU, 2050 |
    | **Export volumes** (QXW) | Seven sectors | % change, 2017–2050 | % difference vs BAU, 2050 |
    | **Economic welfare – Equivalent Variation** (EV) | One value per country | USD million | % of BAU 2050 GDP |

    Primary factor demand is a sector-level series and is not split by factor
    type (labour, capital, land).
    """
)

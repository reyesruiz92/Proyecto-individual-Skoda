"""
Dashboard: When, where, with what and against whom should a brand launch electrified cars in Mexico?
Data: INEGI, Registro Administrativo de la Industria Automotriz de Vehículos Ligeros (RAIAVL).

Run:  streamlit run app.py
"""
from __future__ import annotations

import re
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

import limpieza as L

st.set_page_config(page_title="Škoda · Electrified Cars in Mexico", layout="wide")

# ----------------------------------------------------------------------------
# Style: Škoda colors. Gray for context, green for what matters
# ----------------------------------------------------------------------------
VERDE = "#0E3A2F"            # Škoda Emerald Green
VERDE_ELECTRICO = "#78FAAE"   # Škoda Electric Green (accents only)
VERDE_CLARO = "#A7D8BD"
GRIS_OSCURO = "#4D4D4D"
GRIS = "#8C8C8C"
GRIS_CLARO = "#D3D3D3"
FONDO_EVENTO = "#F1F1F1"
TEXTO = "#404040"
HEV, PHEV, BEV = "Hybrid (HEV)", "Plug-in hybrid (PHEV)", "Electric (BEV)"
TEC_COLOR = {HEV: "#C9CFCB", PHEV: VERDE, BEV: "#7F7F7F"}
TEC_ORDEN = [HEV, PHEV, BEV]
TEC_CORTO = {HEV: "Hybrid", PHEV: "Plug-in", BEV: "Electric"}
TEC_SING = {HEV: "hybrid", PHEV: "plug-in hybrid", BEV: "battery EV"}
TEC_PLURAL = {HEV: "hybrids", PHEV: "plug-in hybrids", BEV: "battery EVs"}
MESES = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
PLOTLY_CFG = {"displayModeBar": False}

# Translation of the data labels (limpieza.py keeps INEGI's Spanish names)
TR_TEC = {"Híbrido (HEV)": HEV, "Híbrido conectable (PHEV)": PHEV, "Eléctrico (BEV)": BEV}
TR_ORIGEN_MARCA = {"Japón": "Japan", "EE. UU.": "US", "Corea": "Korea", "Europa": "Europe", "Otro": "Other"}
TR_PAIS = {"México": "Mexico", "Alemania": "Germany", "Brasil": "Brazil", "Bélgica": "Belgium",
           "Canadá": "Canada", "Corea del Sur": "South Korea", "Eslovaquia": "Slovakia", "España": "Spain",
           "Estados Unidos": "United States", "Francia": "France", "Hungría": "Hungary", "Italia": "Italy",
           "Japón": "Japan", "Reino Unido": "United Kingdom", "República Checa": "Czech Republic",
           "Suecia": "Sweden", "Tailandia": "Thailand", "Turquía": "Turkey", "No especificado": "Unspecified",
           "Otros": "Others"}
TR_SEGMENTO = {"De Lujo": "Luxury", "Deportivos": "Sports", "Subcompactos": "Subcompact", "Pick Ups": "Pickups",
               "Compactos": "Compact", "SUV": "SUV", "Minivans": "Minivans"}
TR_ORIGEN = {"Importado": "Imported", "Nacional": "Domestic"}
TR_ESTATUS = {"Cifras Definitivas": "Final figures", "Cifras Revisadas": "Revised figures"}
TR_ENTIDAD = {"Ciudad de México": "Mexico City", "Estado de México": "State of Mexico",
              "No especificado": "Unspecified"}
TR_EVENTO = {"Pandemia": ("Pandemic", "COVID-19 pandemic: dealerships and plants closed (Mar–Jun 2020)"),
             "Escasez de chips": ("Chip shortage", "Global semiconductor shortage (2021–2022)"),
             "Aranceles ene 2026": ("Tariffs Jan 2026",
                                    "Tariff of up to 50% on cars from countries without a trade agreement, "
                                    "such as China (Jan 2026)")}
CDMX = "Mexico City"
ENTIDADES = {k: (TR_ENTIDAD.get(n, n), ab) for k, (n, ab) in L.ENTIDADES.items()}
CANDIDATAS_DEF = ["Nuevo León", "Jalisco", "Guanajuato", "Querétaro"]

st.markdown(f"""
<style>
  .block-container {{padding-top: 2rem; max-width: 1250px;}}
  h1 {{color: {VERDE};}}
  .titular {{color: {VERDE}; font-size: 1.15rem; font-weight: 600; margin: 0.2rem 0 0.1rem 0; line-height: 1.35;}}
  .titular b {{color: {VERDE}; font-weight: 800;}}
  .sub {{color: {GRIS_OSCURO}; font-size: 0.9rem; margin-bottom: 0.3rem;}}
  .reco {{border-left: 4px solid {VERDE_ELECTRICO}; padding: 0.6rem 1rem; background: #F1FAF5; margin: 0.4rem 0;}}
  .nota {{border-left: 4px solid {VERDE_ELECTRICO}; background: #F1FAF5; color: {VERDE}; padding: 0.8rem 1rem; border-radius: 0.5rem; margin: 0.5rem 0 1rem 0;}}
  .franja {{height: 6px; background: linear-gradient(90deg, {VERDE} 0 60%, {VERDE_ELECTRICO} 60% 100%); border-radius: 3px; margin: -0.6rem 0 0.8rem 0;}}
  div[data-testid="stMetricValue"] {{color: {VERDE};}}
</style>
""", unsafe_allow_html=True)


def titular(texto: str, sub: str | None = None) -> None:
    st.markdown(f"<div class='titular'>{texto}</div>", unsafe_allow_html=True)
    if sub:
        st.markdown(f"<div class='sub'>{sub}</div>", unsafe_allow_html=True)


def ojo(texto: str) -> None:
    st.caption(f"**Note:** {texto}")


def que_significa(texto: str) -> None:
    html = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", texto)
    st.markdown(f"<div class='nota'><b>So what does this mean?</b> {html}</div>", unsafe_allow_html=True)


def tecnologia_txt(mezcla: pd.Series, crec: pd.Series, cierre: bool = True) -> str:
    """Explains which type sells the most and which grows the fastest, based on the filtered data."""
    lider, chico = mezcla.idxmax(), mezcla.idxmin()
    if len(mezcla) == 1:
        return (f"You're only viewing {TEC_PLURAL[lider]}" +
                (f": they grew {crec[lider]:+.0f}% over the last year." if len(crec) else ".") +
                " Select all three types in the filters to compare them.")
    txt = f"The {TEC_SING[lider]} is the best seller ({mezcla[lider]:.0f}%)"
    if len(crec):
        rapida = crec.idxmax()
        txt += (", and also the fastest-growing." if rapida == lider else
                f", and the {TEC_SING[rapida]} is the fastest-growing ({crec[rapida]:+.0f}%).")
    else:
        txt += "."
    if len(mezcla) > 2:
        txt += f" The {TEC_SING[chico]} sells the least ({mezcla[chico]:.0f}%)."
    if cierre and BEV in mezcla.index and len(mezcla) > 1:
        txt += (" Selling only battery EVs would mean betting on a single type and depending on chargers "
                f"being available; with {recomendadas_txt(mezcla, crec)} we reach more people.")
    return txt


def recomendadas(mezcla: pd.Series, crec: pd.Series) -> list[str]:
    """Which types to sell: the best seller and the fastest-growing (or the second best seller if they match)."""
    elegidos = [mezcla.idxmax()]
    if len(crec) and crec.idxmax() not in elegidos:
        elegidos.append(crec.idxmax())
    elif len(mezcla) > 1:
        elegidos.append(mezcla.drop(elegidos[0]).idxmax())
    return sorted(elegidos, key=TEC_ORDEN.index)


def recomendadas_txt(mezcla: pd.Series, crec: pd.Series) -> str:
    return " and ".join(TEC_PLURAL[t] for t in recomendadas(mezcla, crec))


def n_fmt(n: float) -> str:
    n = float(n)
    if abs(n) >= 1e6:
        return f"{n / 1e6:.2f} M"
    if abs(n) >= 1e4:
        return f"{n / 1e3:.0f}k"
    return f"{n:,.0f}"


def estilo(fig: go.Figure, alto: int = 420, ysuf: str = "", ytitulo: str = "") -> go.Figure:
    fig.update_layout(template="plotly_white", height=alto, margin=dict(l=10, r=10, t=40, b=10),
                      font=dict(family="Source Sans Pro, Arial, sans-serif", size=13, color=TEXTO),
                      showlegend=False, plot_bgcolor="white", paper_bgcolor="white",
                      hoverlabel=dict(bgcolor="white", font_size=13))
    fig.update_xaxes(showgrid=False, showline=True, linecolor=GRIS_CLARO, ticks="")
    fig.update_yaxes(showgrid=True, gridcolor="#F0F0F0", zeroline=False, ticksuffix=ysuf, title=ytitulo)
    return fig


def mostrar(fig: go.Figure) -> None:
    st.plotly_chart(fig, width="stretch", config=PLOTLY_CFG, theme=None)


# ----------------------------------------------------------------------------
# Data
# ----------------------------------------------------------------------------
@st.cache_data(show_spinner="Loading INEGI data…")
def datos():
    v = L.cargar_ventas()
    e = L.cargar_electrificados()
    v["origen_marca"] = v["origen_marca"].replace(TR_ORIGEN_MARCA)
    v["pais_origen"] = v["pais_origen"].replace(TR_PAIS)
    v["segmento"] = v["segmento"].replace(TR_SEGMENTO)
    v["origen"] = v["origen"].replace(TR_ORIGEN)
    v["estatus"] = v["estatus"].replace(TR_ESTATUS)
    e["tecnologia"] = e["tecnologia"].replace(TR_TEC)
    e["entidad"] = e["entidad"].replace(TR_ENTIDAD)
    e["estatus"] = e["estatus"].replace(TR_ESTATUS)
    ev = L.eventos()
    ev["etiqueta"] = ev["corto"].map(lambda c: TR_EVENTO.get(c, (c, c))[1])
    ev["corto"] = ev["corto"].map(lambda c: TR_EVENTO.get(c, (c, c))[0])
    return v, e, L.cobertura_marcas(v), ev


ventas, elec, cobertura, eventos = datos()
ULTIMO = min(ventas["fecha"].max(), elec["fecha"].max())
PRIMER_ANIO = int(ventas["anio"].min())


def anotar_eventos(fig: go.Figure, x0: pd.Timestamp, x1: pd.Timestamp) -> None:
    """Shades the pandemic and chip shortage; dotted line at the tariff change."""
    for _, r in eventos.iterrows():
        if r["tipo"] == "periodo":
            fin = r["fin"] + pd.offsets.MonthEnd(0)
            if fin < x0 or r["inicio"] > x1:
                continue
            fig.add_vrect(x0=max(r["inicio"], x0), x1=min(fin, x1), fillcolor=FONDO_EVENTO, line_width=0,
                          layer="below")
            fig.add_annotation(x=max(r["inicio"], x0), y=1.0, yref="paper", text=r["corto"], showarrow=False,
                               xanchor="left", yanchor="bottom", font=dict(size=11, color=GRIS),
                               hovertext=r["etiqueta"])
        elif x0 <= r["inicio"] <= x1:
            fig.add_shape(type="line", x0=r["inicio"], x1=r["inicio"], y0=0, y1=1, yref="paper",
                          line=dict(color=GRIS_OSCURO, width=1, dash="dot"))
            fig.add_annotation(x=r["inicio"], y=1.0, yref="paper", text=r["corto"], showarrow=False,
                               xanchor="right", yanchor="bottom", font=dict(size=11, color=GRIS_OSCURO),
                               hovertext=r["etiqueta"])


def repartir(valores: dict, gap: float) -> dict:
    """Spreads out labels that would overlap in a slope chart."""
    pos, prev = {}, -1e9
    for k, val in sorted(valores.items(), key=lambda kv: kv[1]):
        pos[k] = prev = max(val, prev + gap)
    return pos


# ----------------------------------------------------------------------------
# Filters
# ----------------------------------------------------------------------------
with st.sidebar:
    st.header("Filters")
    ini, fin = st.slider("Years", PRIMER_ANIO, ULTIMO.year, (PRIMER_ANIO, ULTIMO.year),
                         help="To compare fairly, the same months of each year are always used.")
    if ini == fin:
        # A second year is needed for comparison: the previous one, or the next one if it's the first year.
        if fin > PRIMER_ANIO:
            ini = fin - 1
            st.caption(f"Comparing against {ini} so the change can be seen.")
        else:
            fin = ini + 1
            st.caption(f"Comparing {ini} vs {fin} so the change can be seen.")
    tecs = st.multiselect("Car type", TEC_ORDEN, default=TEC_ORDEN,
                          help="Electric: battery only · Plug-in: a hybrid you charge from a plug · "
                               "Hybrid: gasoline + a battery that charges itself")
    if not tecs:
        tecs = TEC_ORDEN
        st.caption("You didn't select any: showing all three.")
    # Mexico City is always shown separately as a benchmark, so it can't be a candidate
    # (if selected, it appears twice in the tables and breaks the Recommendation tab).
    nombres_ent = [n for k, (n, _) in ENTIDADES.items() if k != "99" and n != CDMX]
    candidatas = st.multiselect("Candidate states", sorted(nombres_ent), default=CANDIDATAS_DEF,
                                help="States where we plan to open the first dealerships. "
                                     "Mexico City always appears as a benchmark.")
    if not candidatas:
        candidatas = CANDIDATAS_DEF
    segmentos_todos = sorted(ventas["segmento"].unique())
    segmentos = st.multiselect("Vehicle type ('Against whom?' tab)", segmentos_todos,
                               default=segmentos_todos)
    if not segmentos:
        segmentos = segmentos_todos
    origen_foco = st.selectbox("Brand origin to highlight", ["China", "Japan", "US", "Korea", "Europe"],
                               help="Changes the 'Against whom?' tab: highlights brands from that origin.")
    st.divider()
    st.caption(f"**Source:** INEGI. Data from Jan {PRIMER_ANIO} to {MESES[ULTIMO.month - 1]} {ULTIMO.year}.")

MMAX = int(ventas.loc[ventas["anio"] == fin, "mes"].max())
PERIODO = "full year" if MMAX == 12 else f"Jan–{MESES[MMAX - 1]}"
X0, X1 = pd.Timestamp(ini, 1, 1), pd.Timestamp(fin, MMAX, 1)
PREV = fin - 1 if fin - 1 >= PRIMER_ANIO else None

ef = elec[elec["tecnologia"].isin(tecs)]
tecs_txt = "electrified vehicles" if len(tecs) == 3 else " + ".join(TEC_PLURAL[t] for t in tecs)


def ytd(df: pd.DataFrame, anio: int | None) -> float:
    if anio is None:
        return float("nan")
    return float(df.loc[(df["anio"] == anio) & (df["mes"] <= MMAX), "unidades"].sum())


def pct(a: float, b: float) -> float:
    return (a / b - 1) * 100 if b else float("nan")


def cambio(g: float) -> str:
    """'grew +56%' / 'fell 12%' depending on the sign."""
    return f"grew <b>{g:+.0f}%</b>" if g >= 0 else f"fell <b>{abs(g):.0f}%</b>"


tot_m = ventas.groupby("fecha")["unidades"].sum()
el_m = ef.groupby("fecha")["unidades"].sum().reindex(tot_m.index, fill_value=0)
share_m = el_m / tot_m * 100
share_12 = el_m.rolling(12).sum() / tot_m.rolling(12).sum() * 100

el_fin, el_prev, el_ini = ytd(ef, fin), ytd(ef, PREV), ytd(ef, ini)
tot_fin, tot_prev, tot_ini = ytd(ventas, fin), ytd(ventas, PREV), ytd(ventas, ini)
sh_fin, sh_ini = el_fin / tot_fin * 100, el_ini / tot_ini * 100
sh_prev = el_prev / tot_prev * 100 if PREV else float("nan")
sh_china_fin = ytd(ventas[ventas["origen_marca"] == "China"], fin) / tot_fin * 100
# The total market may have grown or shrunk depending on the start year chosen: the text adapts.
MERCADO_CAE = tot_fin < tot_ini
mercado_txt = (f"even though total car sales are {abs(pct(tot_fin, tot_ini)):.0f}% lower than in {ini}"
               if MERCADO_CAE else
               f"and total car sales are {pct(tot_fin, tot_ini):.0f}% higher than in {ini}")

# ----------------------------------------------------------------------------
# Header
# ----------------------------------------------------------------------------
st.image(str(Path(__file__).parent / "assets" / "skoda_logo.png"), width=170)  # logo: Wikimedia Commons
st.title("Electrified Cars in Mexico")
st.markdown("<div class='franja'></div>", unsafe_allow_html=True)
st.caption(f"When, where, with what and against whom should Škoda enter Mexico? · {ini}–{fin} · "
           f"comparing {PERIODO} of each year")
st.warning("**Some brands are missing.** BYD has never reported to INEGI, and Chirey, Omoda and MOTORNATION "
           "stopped reporting. That's why the electrified and Chinese-brand sales you see here "
           "**are a floor**: the real numbers are higher.")

tabs = st.tabs(["Context", "Is it time?", "Where?", "Which technology?",
                "Against whom?", "Recommendation", "Data"])

# ============================================================================
# 0. CONTEXT
# ============================================================================
with tabs[0]:
    c1, c2 = st.columns([1.1, 1])
    with c1:
        with st.container(border=True):
            st.subheader("Who am I and who is this for?")
            st.markdown(
                "I'm a market analyst at **Škoda**, the Czech brand of the Volkswagen Group. Škoda doesn't sell "
                "cars in Mexico yet, and we're evaluating an entry with hybrids, plug-in hybrids and electric "
                "cars built in Europe.\n\n"
                "I built this dashboard for the leadership team that will run the Mexico launch: general "
                "management, sales, and the team that will open the dealerships.\n\n"
                "With it, they need to decide whether we enter now, in which states we open the first "
                "dealerships, what type of cars we sell, and who we'll be competing against.")
        with st.container(border=True):
            st.subheader("The 4 questions I answer")
            st.markdown(
                "1. **Is it time?** Are enough of them being sold yet, or are they still rare?\n"
                "2. **Where?** Is everything sold in Mexico City, or are other states catching up?\n"
                "3. **Which technology?** What are people buying: hybrid, plug-in hybrid or fully electric?\n"
                "4. **Against whom?** How much have Chinese brands grown, and what changed with the 2026 "
                "tariffs?")
    with c2:
        with st.container(border=True):
            st.subheader("Where did I get the data?")
            st.markdown(
                "From INEGI, which publishes every month how many new cars each brand sells. I used two of its "
                "tables, from January 2016 to the latest month:\n\n"
                "| Table | What I use it for |\n|---|---|\n"
                "| **Hybrid and electric sales** | To see **in which state** they're sold and **what type** "
                "they are. |\n"
                "| **Sales of all cars** | To see total sales, **which brand** each car is and **which "
                "country** it comes from. |\n\n"
                "By combining them, I can calculate what share of the market is already electrified and how big "
                "the Chinese brands are, since they would be our competition.")
        with st.container(border=True):
            st.subheader("How to read the charts")
            st.markdown(
                "- Each title states **the conclusion**, and it updates when you change the filters.\n"
                "- I use **green** for what matters and **gray** for context.\n"
                f"- I always compare **the same months** of each year ({PERIODO}), so a good month isn't "
                f"mistaken for a trend.\n"
                "- Gray bands mark the **pandemic** and the **chip shortage**, and a dotted line marks the "
                "**January 2026 tariffs**.")

# ============================================================================
# 1. IS IT TIME?
# ============================================================================
with tabs[1]:
    k1, k2, k3, k4 = st.columns(4)
    k1.metric(f"Sold in {fin}", n_fmt(el_fin),
              f"{pct(el_fin, el_prev):+.0f}% vs {PREV}" if PREV else None)
    k2.metric("Market share", f"{sh_fin:.1f}%",
              f"{sh_fin - sh_prev:+.1f} pts vs {PREV}" if PREV else None)
    veces = el_fin / el_ini if el_ini else float("nan")
    k3.metric(f"Growth since {ini}", f"×{veces:.0f}" if veces >= 2 else f"{pct(el_fin, el_ini):+.0f}%",
              f"{sh_ini:.1f}% of sales in {ini}", delta_color="off")
    k4.metric(f"All cars, {fin}", n_fmt(tot_fin),
              f"{pct(tot_fin, tot_ini):+.0f}% vs {ini}", delta_color="off")

    with st.container(border=True):
        remate = "they're no longer a niche" if sh_fin >= 5 else "still few, but growing"
        titular(f"Electrified vehicles went from <b>{sh_ini:.1f}%</b> to <b>{sh_fin:.1f}%</b> of sales: "
                f"{remate}",
                f"Out of every 100 new cars sold in {fin}, about {sh_fin:.0f} were {tecs_txt}. "
                f"The green line adds up the last 12 months to smooth out the ups and downs; the gray dots are "
                f"individual months.")
        fig = go.Figure()
        s_m, s_12 = share_m.loc[X0:X1], share_12.loc[X0:X1]
        fig.add_trace(go.Scatter(x=s_m.index, y=s_m, mode="markers", marker=dict(color=GRIS_CLARO, size=5),
                                 hovertemplate="%{x|%b %Y}: %{y:.1f}% that month<extra></extra>"))
        fig.add_trace(go.Scatter(x=s_12.index, y=s_12, mode="lines", line=dict(color=VERDE, width=3),
                                 hovertemplate="%{x|%b %Y}: %{y:.1f}% (last 12 months)<extra></extra>"))
        if s_12.notna().any():
            fig.add_annotation(x=s_12.index[-1], y=s_12.iloc[-1], text=f"<b>{s_12.iloc[-1]:.1f}%</b>",
                               showarrow=False, xanchor="left", xshift=6, font=dict(color=VERDE, size=14))
        anotar_eventos(fig, X0, X1)
        mostrar(estilo(fig, 420, "%", "% of cars sold"))

    anual = (pd.DataFrame({"total": ventas[ventas["mes"] <= MMAX].groupby("anio")["unidades"].sum(),
                           "elec": ef[ef["mes"] <= MMAX].groupby("anio")["unidades"].sum()})
             .loc[ini:fin].fillna(0))
    min_anio = int(anual["total"].idxmin())
    c1, c2 = st.columns(2)
    with c1, st.container(border=True):
        titular(f"Today {abs(pct(tot_fin, tot_ini)):.0f}% "
                f"{'fewer' if tot_fin < tot_ini else 'more'} cars are sold than in {ini}…",
                f"All new cars, {PERIODO} of each year. The worst year was {min_anio}.")
        fig = go.Figure(go.Bar(x=anual.index, y=anual["total"], marker_color=[
            GRIS_OSCURO if a == fin else GRIS_CLARO for a in anual.index],
            text=[n_fmt(x) for x in anual["total"]], textposition="outside", cliponaxis=False,
            hovertemplate="%{x}: %{y:,.0f}<extra></extra>"))
        if ini <= 2020 <= fin:
            fig.add_annotation(x=2020, y=anual.loc[2020, "total"], text="Pandemic", yshift=28,
                               showarrow=False, font=dict(size=11, color=GRIS))
        estilo(fig, 330).update_yaxes(visible=False).update_xaxes(dtick=1)
        mostrar(fig)
    with c2, st.container(border=True):
        mult = el_fin / el_ini if el_ini else float("nan")
        conector = "but" if MERCADO_CAE else "and"
        subieron_en_pandemia = (ini <= 2019 <= fin - 1 and anual.loc[2020, "elec"] > anual.loc[2019, "elec"])
        titular(f"…{conector} electrified sales multiplied <b>×{mult:.0f}</b>" if mult >= 2 else
                f"…and electrified sales {cambio(pct(el_fin, el_ini))}",
                f"Sales of {tecs_txt}, {PERIODO} of each year."
                + (" They kept rising even during the pandemic." if subieron_en_pandemia else ""))
        fig = go.Figure(go.Bar(x=anual.index, y=anual["elec"], marker_color=[
            VERDE if a == fin else VERDE_CLARO for a in anual.index],
            text=[n_fmt(x) for x in anual["elec"]], textposition="outside", cliponaxis=False,
            hovertemplate="%{x}: %{y:,.0f}<extra></extra>"))
        estilo(fig, 330).update_yaxes(visible=False).update_xaxes(dtick=1)
        mostrar(fig)
    que_significa(
        ("Yes, it's time. " if sh_fin >= 5 else "They're still few, but rising. ")
        + f"In {fin}, 1 in every {100 / sh_fin:.0f} new cars was electrified, {mercado_txt}. "
        + ("In other words: the market isn't growing, but the electrified share is, and fast." if MERCADO_CAE else
           f"In other words: the market is growing, but electrified sales are growing much faster (×{mult:.0f} "
           f"vs {pct(tot_fin, tot_ini):+.0f}%), so they take a bigger slice every year."
           if mult >= 2 else
           "In other words: the market is growing and electrified vehicles are taking an ever-bigger slice."))
    ojo("it only counts brands that report to INEGI. Since BYD doesn't report, the real share is higher.")

# ============================================================================
# 2. WHERE?
# ============================================================================
with tabs[2]:
    pe = ef[(ef["mes"] <= MMAX) & (ef["id_entidad"] != "99")]
    por_ent = pe.pivot_table(index="entidad", columns="anio", values="unidades", aggfunc="sum").fillna(0)
    part = por_ent / por_ent.sum() * 100
    ab = dict(ENTIDADES.values())

    cdmx_i, cdmx_f = part.loc[CDMX, ini], part.loc[CDMX, fin]
    cand_i, cand_f = part.loc[candidatas, ini].sum(), part.loc[candidatas, fin].sum()
    with st.container(border=True):
        def verbo(a: float, b: float) -> str:
            return "rose" if round(b) > round(a) else "fell" if round(b) < round(a) else "stayed at"

        v_cdmx, v_cand = verbo(cdmx_i, cdmx_f), verbo(cand_i, cand_f)
        titular((f"Mexico City stayed at <b>{cdmx_f:.0f}%</b> of sales" if v_cdmx == "stayed at" else
                 f"Mexico City {v_cdmx} from <b>{cdmx_i:.0f}%</b> to <b>{cdmx_f:.0f}%</b> of sales") + "; " +
                (f"the candidate states stayed at <b>{cand_f:.0f}%</b>" if v_cand == "stayed at" else
                 f"the candidate states {v_cand} from {cand_i:.0f}% to <b>{cand_f:.0f}%</b>"),
                f"Share of {tecs_txt} sales made in each state, {ini} vs {fin}. "
                f"Green: candidate states. Dark gray: Mexico City.")

        top = part[fin].sort_values(ascending=False)
        mostrar_ent = list(dict.fromkeys([CDMX, "State of Mexico"] + candidatas + list(top.index[:6])))
        slope = part.loc[mostrar_ent, [ini, fin]].copy()
        slope.loc["Resto"] = 100 - slope.sum()
        n_resto = len(part) - len(mostrar_ent)
        nombre = {k: (f"Other {n_resto} states" if k == "Resto" else k) for k in slope.index}
        gap = max(slope.max().max(), 10) / 24
        izq, der = repartir(slope[ini].to_dict(), gap), repartir(slope[fin].to_dict(), gap)
        fig = go.Figure()
        for k in slope.index:
            y0, y1 = slope.loc[k, ini], slope.loc[k, fin]
            if k in candidatas:
                color, w, peso = VERDE, 3, "bold"
            elif k == CDMX:
                color, w, peso = GRIS_OSCURO, 3, "bold"
            else:
                color, w, peso = GRIS_CLARO, 1.5, "normal"
            txt_color = GRIS if color == GRIS_CLARO else color
            fig.add_trace(go.Scatter(x=[0, 1], y=[y0, y1], mode="lines+markers", line=dict(color=color, width=w),
                                     marker=dict(size=7 if w > 2 else 4, color=color),
                                     hovertemplate=f"{nombre[k]}<br>{ini}: {y0:.1f}%<br>{fin}: {y1:.1f}%<extra></extra>"))
            for x, y, lab, anchor in [(0, izq[k], f"{nombre[k]}  {y0:.1f}%", "right"),
                                      (1, der[k], f"{y1:.1f}%  {nombre[k]}", "left")]:
                fig.add_annotation(x=x, y=y, text=f"<b>{lab}</b>" if peso == "bold" else lab, showarrow=False,
                                   xanchor=anchor, xshift=-8 if anchor == "right" else 8,
                                   font=dict(color=txt_color, size=12))
        estilo(fig, 560)
        fig.update_xaxes(tickvals=[0, 1], ticktext=[f"<b>{ini}</b>", f"<b>{fin}</b>"], range=[-0.9, 1.9],
                         showline=False, tickfont=dict(size=14))
        fig.update_yaxes(visible=False, range=[-2, max(max(izq.values()), max(der.values())) + 3])
        mostrar(fig)

    if PREV and PREV in por_ent.columns:
        burb = pd.DataFrame({"part": part[fin], "u_fin": por_ent[fin], "u_prev": por_ent[PREV]})
        burb["crec"] = (burb["u_fin"] / burb["u_prev"] - 1) * 100
        burb.loc[burb["u_prev"] < 30, "crec"] = float("nan")
        burb = burb.dropna(subset=["crec"])
        g_nac = pct(pe.loc[pe["anio"] == fin, "unidades"].sum(), pe.loc[pe["anio"] == PREV, "unidades"].sum())
        g_cand = pct(por_ent.loc[candidatas, fin].sum(), por_ent.loc[candidatas, PREV].sum())
        g_cdmx = pct(por_ent.loc[CDMX, fin], por_ent.loc[CDMX, PREV])
        with st.container(border=True):
            titular(f"In {fin}, the candidate states {cambio(g_cand)}; Mexico City, {g_cdmx:+.0f}%, "
                    f"and the whole country, {g_nac:+.0f}%",
                    f"Each bubble is a state. Further right = sells more. Higher = grew more vs {PREV}. "
                    f"Bigger bubble = more cars sold. The top right is best: large states that are also "
                    f"growing fast.")
            colores = [VERDE if k in candidatas else GRIS_OSCURO if k == CDMX else GRIS_CLARO
                       for k in burb.index]
            fig = go.Figure(go.Scatter(
                x=burb["part"], y=burb["crec"], mode="markers+text", text=[ab[k] for k in burb.index],
                textposition="top center", textfont=dict(size=11, color=[c if c != GRIS_CLARO else GRIS for c in colores]),
                marker=dict(size=burb["u_fin"], sizemode="area", sizeref=2 * burb["u_fin"].max() / 55 ** 2,
                            sizemin=4, color=colores, line=dict(color="white", width=1)),
                customdata=list(zip(burb.index, burb["u_fin"], burb["u_prev"])),
                hovertemplate="<b>%{customdata[0]}</b><br>Share of sales: %{x:.1f}%<br>Growth: %{y:+.0f}%"
                              "<br>Cars: %{customdata[1]:,.0f} (before %{customdata[2]:,.0f})<extra></extra>"))
            fig.add_hline(y=g_nac, line=dict(color=GRIS, dash="dot", width=1),
                          annotation_text=f"National average {g_nac:+.0f}%", annotation_position="bottom right",
                          annotation_font=dict(size=11, color=GRIS))
            estilo(fig, 480, "%", f"Growth vs {PREV}")
            fig.update_xaxes(type="log", title="Share of national sales (%)",
                             ticksuffix="%", showgrid=True, gridcolor="#F5F5F5")
            mostrar(fig)
            st.caption("The horizontal axis is compressed so both large and small states fit. "
                       "States with fewer than 30 cars the previous year are left out: with so few, "
                       "any change looks exaggerated.")
    # The text depends on what the data shows with the selected filters.
    peso_txt = (f"Mexico City went from {cdmx_i:.0f}% to {cdmx_f:.0f}% of sales: it's losing weight. "
                if cdmx_f < cdmx_i - 0.5 else
                f"Mexico City went from {cdmx_i:.0f}% to {cdmx_f:.0f}% of sales: it's still the largest market. ")
    if PREV and PREV in por_ent.columns:
        crec_txt = (f"The candidate states grew faster than Mexico City in {fin} ({g_cand:+.0f}% vs "
                    f"{g_cdmx:+.0f}%): that's where we can win customers before everyone else arrives."
                    if g_cand > g_cdmx else
                    f"In {fin} Mexico City grew faster ({g_cdmx:+.0f}% vs {g_cand:+.0f}% for the candidates), "
                    f"but the candidates already account for {cand_f:.0f}% of sales and fewer brands compete "
                    f"there.")
    else:
        crec_txt = f"The candidate states already account for {cand_f:.0f}% of sales."
    que_significa(peso_txt + crec_txt)
    ojo("the data shows the state where the car was sold, not where the buyer lives.")

# ============================================================================
# 3. WHICH TECHNOLOGY?
# ============================================================================
with tabs[3]:
    with st.expander("What is each type?"):
        st.markdown(
            "- **Hybrid (HEV):** gasoline + a small battery that charges itself when braking. It isn't "
            "plugged in.\n"
            "- **Plug-in hybrid (PHEV):** a hybrid with a bigger battery that is charged from a plug. It can "
            "do short trips without gasoline.\n"
            "- **Electric (BEV):** battery only. It needs chargers.")
    tm = ef.groupby(["fecha", "tecnologia"])["unidades"].sum().unstack(fill_value=0)
    tm12 = tm.rolling(12).sum().loc[X0:X1]
    tech_fin = ef[(ef["anio"] == fin) & (ef["mes"] <= MMAX)].groupby("tecnologia")["unidades"].sum()
    tech_prev = ef[(ef["anio"] == PREV) & (ef["mes"] <= MMAX)].groupby("tecnologia")["unidades"].sum() \
        if PREV else pd.Series(dtype=float)
    crec_t = ((tech_fin / tech_prev - 1) * 100).dropna() if PREV else pd.Series(dtype=float)
    mezcla = tech_fin / tech_fin.sum() * 100
    lider = mezcla.idxmax()
    sub_t = "Cars sold of each type over the last 12 months."
    with st.container(border=True):
        if len(crec_t):
            rapida = crec_t.idxmax()
            if rapida == lider:
                titular(f"The <b>{TEC_SING[lider]}</b> is the best seller ({mezcla[lider]:.0f}%) and "
                        f"also the fastest-growing ({crec_t[rapida]:+.0f}% in {fin})", sub_t)
            else:
                titular(f"The <b>{TEC_SING[rapida]}</b> is growing the fastest ({crec_t[rapida]:+.0f}% in "
                        f"{fin}), but the {TEC_SING[lider]} is still the best seller "
                        f"({mezcla[lider]:.0f}%)", sub_t)
        else:
            titular(f"The {TEC_SING[lider]} is the best seller ({mezcla[lider]:.0f}%)", sub_t)
        fig = go.Figure()
        for t in [t for t in TEC_ORDEN if t in tm12.columns]:
            fig.add_trace(go.Scatter(x=tm12.index, y=tm12[t], name=TEC_CORTO[t], mode="lines", stackgroup="uno",
                                     line=dict(color=TEC_COLOR[t], width=0.5), fillcolor=TEC_COLOR[t],
                                     hovertemplate=f"{TEC_CORTO[t]}: " + "%{y:,.0f}<extra></extra>"))
        anotar_eventos(fig, X0, X1)
        estilo(fig, 420, "", "Cars, last 12 months")
        fig.update_layout(showlegend=True, hovermode="x unified",
                          legend=dict(orientation="h", y=-0.12, x=0, traceorder="normal"))
        mostrar(fig)

    c1, c2 = st.columns(2)
    with c1:
        if len(crec_t):
            with st.container(border=True):
                titular(f"How much did each one grow vs {PREV}?")
                orden = crec_t.sort_values()
                fig = go.Figure(go.Bar(x=orden, y=[TEC_CORTO[t] for t in orden.index], orientation="h",
                                       marker_color=[VERDE if t == rapida else GRIS_CLARO for t in orden.index],
                                       text=[f"{x:+.0f}%" for x in orden], textposition="outside",
                                       cliponaxis=False, hovertemplate="%{y}: %{x:+.1f}%<extra></extra>"))
                estilo(fig, 260).update_xaxes(visible=False)
                fig.update_yaxes(showgrid=False, tickfont=dict(size=14))
                mostrar(fig)
    with c2, st.container(border=True):
        titular(f"What do people buy in each state? ({fin})")
        mix = ef[(ef["anio"] == fin) & (ef["mes"] <= MMAX)]
        filas = {"Whole country": mix.groupby("tecnologia")["unidades"].sum()}
        for ent in [CDMX] + candidatas:
            filas[ent] = mix[mix["entidad"] == ent].groupby("tecnologia")["unidades"].sum()
        mixdf = pd.DataFrame(filas).T.fillna(0)
        mixdf = mixdf.div(mixdf.sum(axis=1), axis=0) * 100
        fig = go.Figure()
        for t in [t for t in TEC_ORDEN if t in mixdf.columns]:
            fig.add_trace(go.Bar(y=mixdf.index[::-1], x=mixdf[t][::-1], name=TEC_CORTO[t], orientation="h",
                                 marker_color=TEC_COLOR[t],
                                 text=[f"{x:.0f}%" if x >= 7 else "" for x in mixdf[t][::-1]],
                                 textposition="inside", insidetextanchor="middle",
                                 textfont=dict(color="white" if t != HEV else TEXTO),
                                 hovertemplate=f"{TEC_CORTO[t]}: " + "%{x:.1f}%<extra></extra>"))
        estilo(fig, 300).update_xaxes(visible=False)
        fig.update_layout(barmode="stack", showlegend=True, legend=dict(orientation="h", y=1.12, x=0))
        mostrar(fig)
    que_significa(tecnologia_txt(mezcla, crec_t))
    ojo("this table doesn't include the brand, so we don't know who sells each type. BYD, which is strong in "
        "battery EVs and plug-in hybrids, doesn't report: those two weigh more than what you see.")

# ============================================================================
# 4. AGAINST WHOM?
# ============================================================================
with tabs[4]:
    vs = ventas[ventas["segmento"].isin(segmentos)]
    seg_txt = "all vehicle types" if len(segmentos) == len(segmentos_todos) else ", ".join(segmentos)
    om = vs.groupby(["fecha", "origen_marca"])["unidades"].sum().unstack(fill_value=0)
    om12 = (om.rolling(12).sum().div(om.sum(axis=1).rolling(12).sum(), axis=0) * 100).loc[X0:X1]
    f_fin, f_prev, f_ini = (ytd(vs[vs["origen_marca"] == origen_foco], a) for a in (fin, PREV, ini))
    vs_fin, vs_prev, vs_ini = ytd(vs, fin), ytd(vs, PREV), ytd(vs, ini)
    sf_fin, sf_ini = f_fin / vs_fin * 100, f_ini / vs_ini * 100
    sf_prev = f_prev / vs_prev * 100 if PREV else float("nan")

    imp = vs[vs["origen"] == "Imported"]
    imp_fin = imp[(imp["anio"] == fin) & (imp["mes"] <= MMAX)]
    imp_prev = imp[(imp["anio"] == PREV) & (imp["mes"] <= MMAX)] if PREV else imp.iloc[0:0]
    ch_fin = imp_fin.loc[imp_fin["pais_origen"] == "China", "unidades"].sum() / max(imp_fin["unidades"].sum(), 1) * 100
    ch_prev = (imp_prev.loc[imp_prev["pais_origen"] == "China", "unidades"].sum()
               / max(imp_prev["unidades"].sum(), 1) * 100) if PREV else float("nan")
    nuevas = cobertura[(cobertura["origen_marca"] == origen_foco) & (cobertura["primer_mes"].dt.year == fin)]

    k1, k2, k3 = st.columns(3)
    k1.metric(f"Brands from {origen_foco}: market share", f"{sf_fin:.1f}%",
              f"{sf_fin - sf_prev:+.1f} pts vs {PREV}" if PREV else None)
    k2.metric("Imports coming from China", f"{ch_fin:.0f}%",
              f"{ch_fin - ch_prev:+.1f} pts vs {PREV}" if PREV else None)
    k3.metric(f"New brands from {origen_foco} in {fin}", f"{len(nuevas)}",
              ", ".join(nuevas["marca"]) if len(nuevas) else "none", delta_color="off")

    with st.container(border=True):
        titular(f"Brands from <b>{origen_foco}</b> went from {sf_ini:.1f}% to <b>{sf_fin:.1f}%</b> "
                f"of sales",
                f"Share of sales by brand origin ({seg_txt}), last 12 months. "
                f"Diamonds: brands from {origen_foco} entering. Crosses: brands that stop reporting.")
        fig = go.Figure()
        origenes = [o for o in ["Japan", "US", "Europe", "Korea", "China"] if o in om12.columns]
        for o in sorted(origenes, key=lambda o: o == origen_foco):
            foco = o == origen_foco
            s = om12[o].dropna()
            if s.empty:
                continue
            fig.add_trace(go.Scatter(x=s.index, y=s, mode="lines", line=dict(color=VERDE if foco else GRIS_CLARO,
                                     width=3 if foco else 2), hovertemplate=f"{o}: " + "%{y:.1f}%<extra></extra>"))
            fig.add_annotation(x=s.index[-1], y=s.iloc[-1], text=f"<b>{o} {s.iloc[-1]:.0f}%</b>" if foco else
                               f"{o} {s.iloc[-1]:.0f}%", showarrow=False, xanchor="left", xshift=6,
                               font=dict(color=VERDE if foco else GRIS, size=12))
        if origen_foco in om12.columns:
            serie = om12[origen_foco]
            for tipo, col, simbolo, pos in [("entra", "primer_mes", "diamond", "top center"),
                                            ("sale", "ultimo_mes", "x", "bottom center")]:
                sel = cobertura[(cobertura["origen_marca"] == origen_foco) &
                                (cobertura["entra_al_registro"] if tipo == "entra" else cobertura["dejo_de_reportar"])]
                sel = sel[(sel[col] >= X0) & (sel[col] <= X1)]
                for i, (mes, g) in enumerate(sel.groupby(col)):
                    yv = serie.get(mes)
                    yv = 0 if pd.isna(yv) else yv
                    verbo_m = "enters" if tipo == "entra" else "stops reporting"
                    fig.add_trace(go.Scatter(
                        x=[mes], y=[yv], mode="markers+text", text=[", ".join(g["marca"])],
                        textposition=pos, textfont=dict(size=10, color=VERDE if tipo == "entra" else GRIS_OSCURO),
                        marker=dict(symbol=simbolo, size=9, color=VERDE if tipo == "entra" else GRIS_OSCURO),
                        hovertemplate=f"{mes:%b %Y}: {', '.join(g['marca'])} {verbo_m}<extra></extra>"))
        anotar_eventos(fig, X0, X1)
        estilo(fig, 480, "%", "% of sales")
        fig.update_layout(margin=dict(r=90))
        mostrar(fig)

    c1, c2 = st.columns(2)
    with c1:
        fb = vs[(vs["origen_marca"] == origen_foco) & (vs["mes"] <= MMAX) & (vs["anio"].isin([fin, PREV]))]
        fb = fb.pivot_table(index="marca", columns="anio", values="unidades", aggfunc="sum").fillna(0)
        if fin in fb.columns:
            fb = fb.sort_values(fin).tail(15)
            salidas = set(cobertura.loc[cobertura["dejo_de_reportar"], "marca"])
            etiquetas = [f"{m} †" if m in salidas else m for m in fb.index]
            lider_m = fb[fin].idxmax()
            with st.container(border=True):
                titular(f"<b>{lider_m}</b> is the top seller among brands from {origen_foco}: "
                        f"{n_fmt(fb.loc[lider_m, fin])} cars",
                        f"Bar: {fin}. Gray dot: {PREV}. † = no longer reports.")
                fig = go.Figure(go.Bar(y=etiquetas, x=fb[fin], orientation="h", marker_color=VERDE,
                                       hovertemplate="%{y}: %{x:,.0f}<extra></extra>"))
                if PREV in fb.columns:
                    fig.add_trace(go.Scatter(y=etiquetas, x=fb[PREV], mode="markers",
                                             marker=dict(color=GRIS, size=9, line=dict(color="white", width=1)),
                                             hovertemplate=f"%{{y}} in {PREV}: " + "%{x:,.0f}<extra></extra>"))
                estilo(fig, 460).update_yaxes(showgrid=False)
                fig.update_xaxes(showgrid=True, gridcolor="#F0F0F0")
                mostrar(fig)
    with c2:
        seg = ventas[(ventas["mes"] <= MMAX) & ventas["anio"].isin([ini, fin])]
        seg = seg.assign(foco=seg["origen_marca"] == origen_foco)
        sp = seg.groupby(["segmento", "anio"]).apply(
            lambda g: g.loc[g["foco"], "unidades"].sum() / g["unidades"].sum() * 100, include_groups=False
        ).unstack()
        sp = sp.sort_values(fin)
        top_seg = sp[fin].idxmax()
        with st.container(border=True):
            titular(f"Where brands from {origen_foco} are strongest: <b>{top_seg}</b> "
                    f"({sp.loc[top_seg, fin]:.0f}%)",
                    f"Their share of each vehicle type, {ini} (gray) vs {fin} (green).")
            fig = go.Figure()
            for s_ in sp.index:
                sel_ = s_ in segmentos
                fig.add_trace(go.Scatter(x=[sp.loc[s_, ini], sp.loc[s_, fin]], y=[s_, s_], mode="lines",
                                         line=dict(color=VERDE_CLARO if sel_ else GRIS_CLARO, width=3),
                                         hoverinfo="skip"))
            fig.add_trace(go.Scatter(x=sp[ini], y=sp.index, mode="markers", marker=dict(color=GRIS, size=10),
                                     hovertemplate=f"%{{y}} {ini}: " + "%{x:.1f}%<extra></extra>"))
            fig.add_trace(go.Scatter(x=sp[fin], y=sp.index, mode="markers+text",
                                     marker=dict(color=[VERDE if s_ in segmentos else GRIS_CLARO for s_ in sp.index],
                                                 size=12),
                                     text=[f"{x:.0f}%" for x in sp[fin]], textposition="middle right",
                                     textfont=dict(color=VERDE),
                                     hovertemplate=f"%{{y}} {fin}: " + "%{x:.1f}%<extra></extra>"))
            estilo(fig, 460, "%").update_yaxes(showgrid=False)
            fig.update_xaxes(showgrid=True, gridcolor="#F0F0F0", title="% of that vehicle type")
            mostrar(fig)

    # Imports by country of origin
    ip = imp.groupby(["fecha", "pais_origen"])["unidades"].sum().unstack(fill_value=0)
    ip12 = (ip.rolling(12).sum().div(ip.sum(axis=1).rolling(12).sum(), axis=0) * 100).loc[X0:X1]
    rank = imp_fin.groupby("pais_origen")["unidades"].sum().sort_values(ascending=False)
    rank = rank.drop(labels=["Unspecified", "Others"], errors="ignore")
    paises = list(dict.fromkeys(["China"] + list(rank.index[:5])))
    pos_china = list(rank.index).index("China") + 1 if "China" in rank.index else None
    china_marcas = imp_fin[imp_fin["pais_origen"] == "China"]
    no_chinas = china_marcas.loc[china_marcas["origen_marca"] != "China", "unidades"].sum() / \
        max(china_marcas["unidades"].sum(), 1) * 100
    _no_ch = china_marcas[china_marcas["origen_marca"] != "China"].groupby("marca")["unidades"].sum()
    top_no_china = _no_ch.idxmax() if _no_ch.sum() > 0 else None
    lugar = {1: "the <b>top country</b>", 2: "the <b>second-largest country</b>",
             3: "the <b>third-largest country</b>"}.get(pos_china)
    if lugar:
        tit_imp = f"China is now {lugar} we import cars from: <b>{ch_fin:.0f}%</b> in {fin}"
    elif pos_china:
        tit_imp = f"China ranks #{pos_china} among the countries we import cars from ({ch_fin:.0f}% in {fin})"
    else:
        tit_imp = f"Almost no imported cars come from China ({ch_fin:.0f}% in {fin})"
    with st.container(border=True):
        titular(tit_imp,
                f"Where imported cars come from ({seg_txt}), last 12 months. "
                f"Note: 'made in China' is not the same as 'Chinese brand'. {no_chinas:.0f}% of what arrived "
                f"from China in {fin} was from non-Chinese brands"
                + (f" (mainly {top_no_china})." if top_no_china else "."))
        fig = go.Figure()
        for p in sorted(paises, key=lambda p: p == "China"):
            if p not in ip12.columns:
                continue
            s = ip12[p].dropna()
            foco = p == "China"
            fig.add_trace(go.Scatter(x=s.index, y=s, mode="lines", line=dict(color=VERDE if foco else GRIS_CLARO,
                                     width=3 if foco else 2), hovertemplate=f"{p}: " + "%{y:.1f}%<extra></extra>"))
            fig.add_annotation(x=s.index[-1], y=s.iloc[-1], text=f"<b>{p} {s.iloc[-1]:.0f}%</b>" if foco else
                               f"{p} {s.iloc[-1]:.0f}%", showarrow=False, xanchor="left", xshift=6,
                               font=dict(color=VERDE if foco else GRIS, size=12))
        anotar_eventos(fig, X0, X1)
        estilo(fig, 420, "%", "% of imports")
        fig.update_layout(margin=dict(r=120))
        mostrar(fig)
    ch_vol = ventas[(ventas["origen_marca"] == "China") & (ventas["anio"] == fin) & (ventas["mes"] <= MMAX)]
    ch_vol = ch_vol.groupby("segmento")["unidades"].sum()
    SEG_CH, SEG_CH_PCT = (ch_vol.idxmax(), ch_vol.max() / ch_vol.sum() * 100) if ch_vol.sum() > 0 else ("—", 0)
    arancel_txt = (f"Even so, through {MESES[MMAX - 1]} {fin} China **has not dropped** as a share of imports "
                   f"({ch_prev:.0f}% → {ch_fin:.0f}%): the tariff isn't showing yet."
                   if PREV and fin >= 2026 and ch_fin >= ch_prev else
                   f"China went from {ch_prev:.0f}% to {ch_fin:.0f}% of imports." if PREV else "")
    que_significa(
        f"Chinese brands are the direct competition: {SEG_CH_PCT:.0f}% of what they sell is in the {SEG_CH} "
        f"segment. Since January 2026 they pay a higher tariff to bring cars from China. {arancel_txt} We would "
        f"bring our cars from Europe, which has a trade agreement with Mexico, so we can come in cheaper "
        f"than them.")
    ojo("BYD doesn't report, and Chirey and Omoda stopped reporting in March 2025. The Chinese drop in 2025 is "
        "partly because those brands no longer appear, not because they sell less. GAC was added with data back "
        "to January 2024.")

# ============================================================================
# 5. RECOMMENDATION
# ============================================================================
with tabs[5]:
    COL_AUTOS, COL_PARTE = "Cars sold", "Share of country (%)"
    COL_CREC, COL_VECES, COL_PHEV = f"Growth vs {PREV} (%)", f"Times vs {ini}", "% plug-in hybrids"
    FILA_CAND = "Candidates (combined)"
    pe5 = ef[(ef["mes"] <= MMAX) & (ef["id_entidad"] != "99")]
    t = pe5.pivot_table(index="entidad", columns="anio", values="unidades", aggfunc="sum").fillna(0)
    tabla = pd.DataFrame({
        COL_AUTOS: t[fin],
        COL_PARTE: t[fin] / t[fin].sum() * 100,
        COL_CREC: (t[fin] / t[PREV] - 1) * 100 if PREV else float("nan"),
        COL_VECES: t[fin] / t[ini].replace(0, float("nan")),
    })
    phev = pe5[(pe5["anio"] == fin) & (pe5["tecnologia"] == PHEV)].groupby("entidad")["unidades"].sum()
    tabla[COL_PHEV] = (phev / t[fin] * 100).reindex(tabla.index)
    filas = [CDMX] + candidatas
    tabla_c = tabla.loc[filas]
    tabla_c.loc[FILA_CAND] = [
        t.loc[candidatas, fin].sum(), tabla.loc[candidatas, COL_PARTE].sum(),
        pct(t.loc[candidatas, fin].sum(), t.loc[candidatas, PREV].sum()) if PREV else float("nan"),
        t.loc[candidatas, fin].sum() / max(t.loc[candidatas, ini].sum(), 1),
        phev.reindex(candidatas).sum() / t.loc[candidatas, fin].sum() * 100]

    lista_cand = f"{', '.join(candidatas[:-1])} and {candidatas[-1]}" if len(candidatas) > 1 else candidatas[0]
    with st.container(border=True):
        titular(f"Enter now, starting with <b>{lista_cand}</b>",
                f"With {recomendadas_txt(mezcla, crec_t)}"
                + (" (not only battery EVs)" if BEV not in recomendadas(mezcla, crec_t) and len(mezcla) > 1
                   else "")
                + ", and with prices designed to compete against the Chinese brands.")
        st.markdown(
            f"<div class='reco'><b>When: now.</b> Electrified vehicles are already {sh_fin:.1f}% of sales "
            f"and grew {pct(el_fin, el_prev):+.0f}% over the last year, {mercado_txt}.</div>"
            f"<div class='reco'><b>Where: outside Mexico City.</b> The candidate states already hold "
            f"{tabla_c.loc[FILA_CAND, COL_PARTE]:.0f}% of sales and are growing "
            f"{tabla_c.loc[FILA_CAND, COL_CREC]:+.0f}%. Mexico City is growing "
            f"{tabla_c.loc[CDMX, COL_CREC]:+.0f}% and is already covered by the established brands.</div>"
            f"<div class='reco'><b>What to sell: {recomendadas_txt(mezcla, crec_t)}.</b> "
            f"{tecnologia_txt(mezcla, crec_t, cierre=False)}</div>"
            f"<div class='reco'><b>Against whom: the Chinese brands.</b> They hold at least "
            f"{sh_china_fin:.1f}% of sales (BYD doesn't report, so it's more), and {SEG_CH_PCT:.0f}% of what "
            f"they sell is in the {SEG_CH} segment. Since 2026 they pay a higher tariff; since we bring our cars "
            f"from Europe, which has a trade agreement with Mexico, we come in cheaper.</div>",
            unsafe_allow_html=True)

    with st.container(border=True):
        titular("The candidate states, one by one", f"Sales of {tecs_txt}, {PERIODO} {fin}.")
        st.dataframe(tabla_c.style.format({
            COL_AUTOS: "{:,.0f}", COL_PARTE: "{:.1f}", COL_CREC: "{:+.0f}",
            COL_VECES: "×{:.1f}", COL_PHEV: "{:.0f}"}, na_rep="—"), width="stretch")

    with st.container(border=True):
        st.subheader("What to watch")
        st.markdown(
            f"- **Whether the tariff really slows China down.** Through {MESES[MMAX - 1]} {fin}, China went "
            f"from {ch_prev:.0f}% to {ch_fin:.0f}% of imports. The effect may take time (cars that were already "
            f"in inventory), or Chinese brands may absorb the cost, build cars in Mexico, or import them from "
            f"another country.\n"
            "- **Whether BYD or Chirey start reporting again.** Chinese brands will jump in the data, but only "
            "because they're being counted, not because they suddenly sell more.\n"
            "- **Chargers in the candidate states.** INEGI doesn't measure them, but without chargers people "
            "won't move from plug-in hybrids to fully electric cars.")

# ============================================================================
# 6. DATA
# ============================================================================
with tabs[6]:
    with st.container(border=True):
        titular("Which brands appear each year?",
                "Cars sold by brand and year. An empty cell = that brand wasn't reporting that year. "
                "That's why totals also change when a brand enters or leaves.")
        hm = ventas.pivot_table(index="marca", columns="anio", values="unidades", aggfunc="sum").fillna(0)
        orden = cobertura.set_index("marca").reindex(hm.index)
        hm = hm.loc[orden.sort_values(["origen_marca", "primer_mes"]).index]
        hm = hm[[a for a in hm.columns if ini <= a <= fin]]
        z = np.log10(hm.where(hm > 0))                      # log scale; cells without sales stay empty
        etiquetas_y = [f"{m} ({orden.loc[m, 'origen_marca']})" for m in hm.index]
        fig = go.Figure(go.Heatmap(
            z=z.values, x=[str(a) for a in hm.columns], y=etiquetas_y,
            colorscale=[[0, "#E6F4EC"], [1, VERDE]], showscale=False, xgap=2, ygap=1,
            customdata=hm.values, hovertemplate="%{y}, %{x}: %{customdata:,.0f} cars<extra></extra>"))
        estilo(fig, 22 * len(hm) + 60)
        fig.update_yaxes(autorange="reversed", showgrid=False, tickfont=dict(size=11))
        fig.update_xaxes(side="top", showline=False)
        mostrar(fig)

    c1, c2 = st.columns(2)
    with c1, st.container(border=True):
        st.subheader("Things to keep in mind")
        st.markdown(
            "- **Missing brands.** BYD has never reported. Chirey and Omoda stopped in March 2025, and "
            "MOTORNATION in June 2026. GAC was added later, with data back to January 2024.\n"
            "- **What INEGI doesn't measure.** Prices, chargers, plant-level output, or which brand sells which "
            "type of car in which state (the electrified table has no brand and the sales table has no state).\n"
            "- **Country of origin.** INEGI gives a code without a name; I identified each one by checking "
            "which brands it includes (for example, MG, Geely and Chirey → China). Only 914 cars remained "
            "unidentified.\n"
            "- **Figures that may change.** 2016–2022 are final; from 2023 on, brands can still revise them. "
            "2026 runs through October.\n"
            "- **Negative numbers.** There are 24 records with negative sales (returns or adjustments, 2,197 "
            "cars in total). I kept them as INEGI publishes them.")
    with c2:
        with st.container(border=True):
            st.subheader("How final are the figures?")
            est = ventas.groupby(["anio", "estatus"])["fecha"].agg(lambda s: f"{MESES[s.dt.month.min() - 1]}–"
                                                                          f"{MESES[s.dt.month.max() - 1]}").unstack()
            est.index.name, est.columns.name = "Year", None
            st.dataframe(est.fillna("—"), width="stretch")
        with st.container(border=True):
            st.subheader("How did I prepare the data?")
            st.markdown(
                "- **Files used:** INEGI's two RAIAVL tables, one CSV per year from 2016 to 2026 (22 files in "
                "`data/raw/`), downloaded in November 2026 and covering January 2016 to October 2026: "
                "*hybrid and electric sales* (`raiavl_hibrido_…`) and *retail sales of all vehicles* "
                "(`raiavl_venta_…`).\n"
                "- Everything is in the code (`limpieza.py`): I built the dates, unified brand names "
                "(JETOUR → Jetour), filled months without sales with 0, and checked that everything added up.\n"
                f"- I always compare the same months ({PERIODO}) and use 12-month sums so that one good or bad "
                f"month doesn't mislead.\n"
                "- Electrified % = hybrid and electric sales ÷ sales of all cars. Both tables come from the "
                "same brands.")
            st.download_button("Download sales (CSV)", ventas.to_csv(index=False).encode("utf-8"),
                               "sales_clean.csv", "text/csv")
            st.download_button("Download electrified sales (CSV)", elec.to_csv(index=False).encode("utf-8"),
                               "electrified_clean.csv", "text/csv")

st.caption("Source: INEGI, Registro Administrativo de la Industria Automotriz de Vehículos Ligeros (RAIAVL). "
           "Author's own analysis.")

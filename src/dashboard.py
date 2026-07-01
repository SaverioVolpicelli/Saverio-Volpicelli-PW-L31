from __future__ import annotations

import sqlite3
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st


ROOT = Path(__file__).resolve().parents[1]
DB_PATH = ROOT / "data" / "warehouse" / "on_demand_dw.sqlite"
CHART_COLORS = ["#0B6EBD", "#2E8B57", "#E09F3E", "#C44536", "#6C5CE7", "#008C95"]


@st.cache_data
def load_data(db_mtime: float) -> pd.DataFrame:
    with sqlite3.connect(DB_PATH) as conn:
        df = pd.read_sql_query("SELECT * FROM v_richieste_analisi", conn)
    df["data"] = pd.to_datetime(df["data"])
    return df


def format_eur(value: float) -> str:
    return f"{format_number_it(value)} EUR"


def format_number_it(value: float) -> str:
    return f"{value:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def returning_rate(df: pd.DataFrame) -> float:
    valid = df[df["is_annullata"] == 0]
    if valid.empty:
        return 0.0
    requests_by_customer = valid.groupby("cliente_id").size()
    return float((requests_by_customer >= 2).sum() / requests_by_customer.size)


def short_supplier_name(name: str) -> str:
    parts = name.split()
    return " ".join(parts[1:]) if len(parts) > 1 else name


def donut_chart(df: pd.DataFrame, label: str, value: str) -> alt.Chart:
    return (
        alt.Chart(df)
        .mark_arc(innerRadius=54, outerRadius=92)
        .encode(
            theta=alt.Theta(f"{value}:Q"),
            color=alt.Color(
                f"{label}:N",
                scale=alt.Scale(range=CHART_COLORS),
                legend=alt.Legend(title=None, orient="bottom", columns=3, labelLimit=220),
            ),
            tooltip=[alt.Tooltip(f"{label}:N", title=label), alt.Tooltip(f"{value}:Q", title=value)],
        )
        .properties(height=340)
        .configure_view(stroke=None)
        .configure(padding={"left": 20, "right": 20, "top": 10, "bottom": 55})
        .configure_legend(labelLimit=220, symbolSize=90)
        .interactive()
    )


def horizontal_bar(df: pd.DataFrame, label: str, value: str, value_title: str) -> alt.Chart:
    return (
        alt.Chart(df)
        .mark_bar(cornerRadiusEnd=4)
        .encode(
            x=alt.X(f"{value}:Q", title=value_title),
            y=alt.Y(f"{label}:N", sort="-x", title=None, axis=alt.Axis(labelLimit=180)),
            color=alt.value("#0B6EBD"),
            tooltip=[alt.Tooltip(f"{label}:N", title=label), alt.Tooltip(f"{value}:Q", title=value_title)],
        )
    )


st.set_page_config(page_title="Dashboard startup on-demand", page_icon=":material/analytics:", layout="wide")
st.title("Analisi startup on-demand")

if not DB_PATH.exists():
    st.error("Database non trovato. Eseguire prima `python3 src/build_warehouse.py`.")
    st.stop()

df = load_data(DB_PATH.stat().st_mtime)
min_date = df["data"].min().date()
max_date = df["data"].max().date()

with st.sidebar:
    st.header("Filtri")
    period = st.date_input("Periodo", value=(min_date, max_date), min_value=min_date, max_value=max_date)
    zones = sorted(df["zona_cliente"].unique())
    categories = sorted(df["categoria_servizio"].unique())
    selected_zone = st.selectbox("Zona", ["Tutte"] + zones)
    selected_category = st.selectbox("Categoria servizio", ["Tutte"] + categories)

if len(period) != 2:
    st.warning("Selezionare una data iniziale e una data finale.")
    st.stop()

start_date, end_date = period
filtered = df[
    (df["data"].dt.date >= start_date)
    & (df["data"].dt.date <= end_date)
]
if selected_zone != "Tutte":
    filtered = filtered[filtered["zona_cliente"] == selected_zone]
if selected_category != "Tutte":
    filtered = filtered[filtered["categoria_servizio"] == selected_category]

if filtered.empty:
    st.warning("Nessun dato disponibile per i filtri selezionati.")
    st.stop()

valid = filtered[filtered["is_annullata"] == 0]
total_requests = len(filtered)
revenue = filtered["importo"].sum()
avg_time = valid["tempo_erogazione_min"].mean()
active_customers = valid["cliente_id"].nunique()
rate = returning_rate(filtered)

with st.container(horizontal=True):
    st.metric("Richieste", f"{total_requests:,}".replace(",", "."), border=True)
    st.metric("Incassi (EUR)", format_number_it(revenue), border=True)
    st.metric("Tempo medio", f"{avg_time:.1f} min" if pd.notna(avg_time) else "0 min", border=True)
    st.metric("Clienti attivi", f"{active_customers:,}".replace(",", "."), border=True)
    st.metric("Tasso ritorno", f"{rate:.1%}", border=True)

daily = filtered.groupby("data").size().rename("richieste").reset_index()
with st.container(border=True):
    st.subheader("Andamento richieste")
    trend = (
        alt.Chart(daily)
        .mark_line(point=True, color="#0B6EBD")
        .encode(
            x=alt.X("data:T", title="Data"),
            y=alt.Y("richieste:Q", title="Richieste"),
            tooltip=[alt.Tooltip("data:T", title="Data"), alt.Tooltip("richieste:Q", title="Richieste")],
        )
        .properties(height=360)
    )
    st.altair_chart(trend, width="stretch")

status_counts = filtered.groupby("stato").size().reset_index(name="richieste")
category_counts = (
    filtered.groupby("categoria_servizio").size().sort_values(ascending=False).rename("richieste").reset_index()
)
zone_counts = filtered.groupby("zona_cliente").size().sort_values(ascending=False).rename("richieste").reset_index()
top_suppliers = (
    filtered.groupby("nome_fornitore")["importo"]
    .sum()
    .sort_values(ascending=False)
    .head(5)
    .rename("incassi")
    .reset_index()
)
top_suppliers["fornitore_grafico"] = top_suppliers["nome_fornitore"].map(short_supplier_name)

overview_left, overview_right = st.columns(2)
with overview_left.container(border=True):
    st.subheader("Stato richieste")
    st.altair_chart(donut_chart(status_counts, "stato", "richieste"), width="stretch")
    st.dataframe(status_counts.rename(columns={"stato": "Stato", "richieste": "Richieste"}), hide_index=True)

with overview_right.container(border=True):
    st.subheader("Richieste per categoria")
    st.altair_chart(donut_chart(category_counts, "categoria_servizio", "richieste"), width="stretch")
    st.dataframe(
        category_counts.rename(columns={"categoria_servizio": "Categoria", "richieste": "Richieste"}),
        hide_index=True,
    )

geo_col, supplier_col = st.columns(2)
with geo_col.container(border=True, height="stretch"):
    st.subheader("Richieste per zona")
    st.altair_chart(horizontal_bar(zone_counts, "zona_cliente", "richieste", "Richieste").properties(height=260), width="stretch")
    st.dataframe(zone_counts.rename(columns={"zona_cliente": "Zona", "richieste": "Richieste"}), hide_index=True)

with supplier_col.container(border=True, height="stretch"):
    st.subheader("Top 5 fornitori per incassi")
    st.altair_chart(
        horizontal_bar(top_suppliers, "fornitore_grafico", "incassi", "Incassi EUR").properties(height=260),
        width="stretch",
    )
    st.dataframe(
        top_suppliers[["nome_fornitore", "incassi"]].rename(columns={"nome_fornitore": "Fornitore", "incassi": "Incassi"}),
        column_config={"Incassi": st.column_config.NumberColumn("Incassi", format="%.2f EUR")},
        hide_index=True,
    )

with st.container(border=True):
    st.subheader("Incassi per categoria")
    category_revenue = (
        filtered.groupby("categoria_servizio")["importo"]
        .sum()
        .sort_values(ascending=False)
        .rename("incassi")
        .reset_index()
    )
    revenue_chart, revenue_table = st.columns([2, 1])
    with revenue_chart:
        st.altair_chart(donut_chart(category_revenue, "categoria_servizio", "incassi"), width="stretch")
    with revenue_table:
        st.dataframe(
            category_revenue.rename(columns={"categoria_servizio": "Categoria", "incassi": "Incassi"}),
            column_config={"Incassi": st.column_config.NumberColumn("Incassi", format="%.2f EUR")},
            hide_index=True,
        )

st.subheader("Dati analitici")
table = filtered[
    [
        "richiesta_id",
        "data",
        "zona_cliente",
        "categoria_servizio",
        "nome_fornitore",
        "importo",
        "tempo_erogazione_min",
        "stato",
    ]
].sort_values("data", ascending=False).rename(
    columns={
        "richiesta_id": "Richiesta",
        "data": "Data",
        "zona_cliente": "Zona",
        "categoria_servizio": "Categoria",
        "nome_fornitore": "Fornitore",
        "importo": "Importo",
        "tempo_erogazione_min": "Tempo min",
        "stato": "Stato",
    }
    )
st.dataframe(
    table,
    width="stretch",
    hide_index=True,
)

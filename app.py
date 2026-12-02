"""
Tablero: Asteroides que pasan cerca de la Tierra
Herramientas de Visualización · IDIA224 · Unidad III
Autor: Alexis Sánchez Sixto
Universidad Politécnica de Querétaro

Fuente de datos: NASA NeoWs (Near Earth Object Web Service), https://api.nasa.gov
La llave se lee de st.secrets["nasa_token"]; nunca se escribe en el código.
"""

from datetime import date, timedelta

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import requests
import streamlit as st

# ---------------------------------------------------------------------------
# Configuración general y paleta del curso
# ---------------------------------------------------------------------------
st.set_page_config(
    page_title="Asteroides cercanos a la Tierra",
    page_icon="☄️",
    layout="wide",
)

GRIS = "#B9C3D1"      # contexto
AZUL = "#1C4C9A"      # lo que se destaca
PALETA = ["#E69F00", "#56B4E9", "#009E73", "#0072B2"]  # varios colores

URL_FEED = "https://api.nasa.gov/neo/rest/v1/feed"
MAX_DIAS = 84          # 12 semanas = 12 peticiones como máximo
DIAS_POR_PETICION = 7  # límite de la API NeoWs

CLASES_TAMANO = [
    "Menos de 25 m",
    "25 a 50 m",
    "50 a 100 m",
    "100 a 300 m",
    "300 m a 1 km",
    "Más de 1 km",
]
CORTES_TAMANO = [0, 25, 50, 100, 300, 1000, np.inf]


class ErrorAPI(Exception):
    """Error controlado al consultar la API; su mensaje se muestra al usuario."""


# ---------------------------------------------------------------------------
# Consulta a la API (con caché)
# ---------------------------------------------------------------------------
@st.cache_data(ttl=60 * 60 * 6, show_spinner=False)
def consultar_semana(inicio: date, fin: date, token: str) -> list[dict]:
    """Pide a NeoWs un bloque de hasta 7 días y regresa los registros crudos."""
    parametros = {
        "start_date": inicio.isoformat(),
        "end_date": fin.isoformat(),
        "api_key": token,
    }
    try:
        resp = requests.get(URL_FEED, params=parametros, timeout=20)
    except requests.exceptions.Timeout:
        raise ErrorAPI("La API de la NASA tardó demasiado en responder. Intenta de nuevo en un momento.")
    except requests.exceptions.RequestException:
        raise ErrorAPI("No fue posible conectarse con la API de la NASA. Revisa tu conexión a internet.")

    if resp.status_code == 403:
        raise ErrorAPI("La API rechazó la llave (403). Revisa que el token guardado en Secrets sea correcto.")
    if resp.status_code == 429:
        raise ErrorAPI("Se agotó el límite de peticiones de la llave (429). Espera unos minutos y recarga.")
    if resp.status_code != 200:
        raise ErrorAPI(f"La API respondió con un error inesperado (código {resp.status_code}).")

    try:
        datos = resp.json()
    except ValueError:
        raise ErrorAPI("La API respondió, pero no en formato JSON.")

    if "near_earth_objects" not in datos:
        raise ErrorAPI("La respuesta de la API no trae la sección 'near_earth_objects'.")

    registros = []
    for dia, asteroides in datos["near_earth_objects"].items():
        for a in asteroides:
            try:
                acercamiento = a["close_approach_data"][0]
                diam = a["estimated_diameter"]["meters"]
                registros.append({
                    "id": a.get("id"),
                    "nombre": a.get("name", "").strip("()"),
                    "fecha": acercamiento.get("close_approach_date", dia),
                    "diametro_m": (float(diam["estimated_diameter_min"]) + float(diam["estimated_diameter_max"])) / 2,
                    "velocidad_kms": float(acercamiento["relative_velocity"]["kilometers_per_second"]),
                    "distancia_lunar": float(acercamiento["miss_distance"]["lunar"]),
                    "distancia_km": float(acercamiento["miss_distance"]["kilometers"]),
                    "magnitud": a.get("absolute_magnitude_h"),
                    "peligroso": bool(a.get("is_potentially_hazardous_asteroid", False)),
                })
            except (KeyError, IndexError, TypeError, ValueError):
                continue  # registro incompleto: se descarta
    return registros


def bloques_semanales(inicio: date, fin: date):
    """Parte el rango en bloques de máximo 7 días (lo que permite NeoWs)."""
    actual = inicio
    while actual <= fin:
        fin_bloque = min(actual + timedelta(days=DIAS_POR_PETICION - 1), fin)
        yield actual, fin_bloque
        actual = fin_bloque + timedelta(days=1)


def limpiar(registros: list[dict]) -> pd.DataFrame:
    """Convierte a DataFrame, quita duplicados y nulos y agrega la clase de tamaño."""
    df = pd.DataFrame(registros)
    if df.empty:
        return df
    df["fecha"] = pd.to_datetime(df["fecha"], errors="coerce")
    df = df.dropna(subset=["fecha", "diametro_m", "velocidad_kms", "distancia_lunar"])
    df = df.drop_duplicates(subset=["id", "fecha"])
    df["clase_tamano"] = pd.cut(
        df["diametro_m"], bins=CORTES_TAMANO, labels=CLASES_TAMANO, right=False
    )
    df["categoria"] = np.where(df["peligroso"], "Potencialmente peligroso", "No peligroso")
    return df.reset_index(drop=True)


def estilo(fig: go.Figure, titulo: str, eje_x: str, eje_y: str, leyenda: bool = False) -> go.Figure:
    """Aplica las reglas de diseño del curso a una figura."""
    fig.update_layout(
        title=dict(text=titulo, font=dict(size=17)),
        template="simple_white",
        showlegend=leyenda,
        margin=dict(l=10, r=10, t=70, b=10),
        height=420,
        font=dict(size=13),
    )
    fig.update_xaxes(title_text=eje_x)
    fig.update_yaxes(title_text=eje_y)
    return fig


# ---------------------------------------------------------------------------
# Token (Fase 3): solo desde st.secrets
# ---------------------------------------------------------------------------
st.title("☄️ Asteroides que pasan cerca de la Tierra")
st.caption(
    "Datos de NASA NeoWs (Near Earth Object Web Service). "
    "Cada registro es un acercamiento de un asteroide a la Tierra. · Alexis Sánchez Sixto · IDIA224"
)

try:
    TOKEN = st.secrets["nasa_token"]
except Exception:
    TOKEN = None

if not TOKEN or TOKEN == "AQUI_VA_TU_TOKEN":
    st.error(
        "No se encontró la llave de la API. "
        "En tu equipo, crea `.streamlit/secrets.toml` con la línea `nasa_token = \"...\"`; "
        "en Streamlit Cloud, pégala en **Settings → Secrets**."
    )
    st.stop()

# ---------------------------------------------------------------------------
# Barra lateral: controles
# ---------------------------------------------------------------------------
st.sidebar.header("Filtros")

hoy = date.today()
rango = st.sidebar.date_input(
    "Rango de fechas de acercamiento",
    value=(hoy - timedelta(days=55), hoy),
    max_value=hoy + timedelta(days=365),
    help=f"Máximo {MAX_DIAS} días. Cada 7 días es una petición a la API.",
)

if not isinstance(rango, (tuple, list)) or len(rango) != 2:
    st.info("Elige la fecha final del rango en la barra lateral para continuar.")
    st.stop()

inicio, fin = rango
if (fin - inicio).days + 1 > MAX_DIAS:
    st.warning(f"El rango elegido es de {(fin - inicio).days + 1} días. Elige como máximo {MAX_DIAS} días.")
    st.stop()

# Descarga (con caché por bloque semanal)
registros = []
with st.spinner("Consultando la API de la NASA..."):
    try:
        for a, b in bloques_semanales(inicio, fin):
            registros.extend(consultar_semana(a, b, TOKEN))
    except ErrorAPI as e:
        st.error(str(e))
        st.stop()

datos = limpiar(registros)
if datos.empty:
    st.warning("La API no devolvió asteroides para el rango elegido. Prueba con otras fechas.")
    st.stop()

clases_disponibles = [c for c in CLASES_TAMANO if c in set(datos["clase_tamano"].dropna())]
clases_sel = st.sidebar.multiselect(
    "Tamaño del asteroide",
    options=clases_disponibles,
    default=clases_disponibles,
)

solo_peligrosos = st.sidebar.toggle(
    "Solo potencialmente peligrosos",
    value=False,
    help="La NASA marca así a los asteroides de más de ~140 m cuya órbita puede acercarse a menos de 0.05 UA.",
)

dist_max = float(np.ceil(datos["distancia_lunar"].max()))
lim_dist = st.sidebar.slider(
    "Distancia máxima de paso (distancias lunares)",
    min_value=1.0,
    max_value=max(dist_max, 2.0),
    value=max(dist_max, 2.0),
    step=1.0,
    help="1 distancia lunar ≈ 384,400 km.",
)

st.sidebar.divider()
st.sidebar.caption(f"Registros descargados y limpios: **{len(datos):,}**")

# Aplicar filtros
df = datos[
    datos["clase_tamano"].isin(clases_sel)
    & (datos["distancia_lunar"] <= lim_dist)
]
if solo_peligrosos:
    df = df[df["peligroso"]]

if df.empty:
    st.warning("No hay asteroides que cumplan con los filtros elegidos. Amplía el rango o quita algún filtro.")
    st.stop()

# ---------------------------------------------------------------------------
# Indicadores
# ---------------------------------------------------------------------------
mas_cercano = df.loc[df["distancia_lunar"].idxmin()]
pct_peligrosos = df["peligroso"].mean() * 100

c1, c2, c3, c4 = st.columns(4)
c1.metric("Acercamientos en el periodo", f"{len(df):,}")
c2.metric("Potencialmente peligrosos", f"{pct_peligrosos:.1f} %", help=f"{int(df['peligroso'].sum())} asteroides")
c3.metric(
    "Paso más cercano",
    f"{mas_cercano['distancia_lunar']:.2f} DL",
    help=f"{mas_cercano['nombre']} el {mas_cercano['fecha']:%d/%m/%Y} "
         f"({mas_cercano['distancia_km']:,.0f} km)",
)
c4.metric("Velocidad mediana", f"{df['velocidad_kms'].median():.1f} km/s")

st.divider()

# ---------------------------------------------------------------------------
# Gráficas
# ---------------------------------------------------------------------------
col_a, col_b = st.columns(2)

# 1) DISTRIBUCIÓN: velocidad relativa
with col_a:
    vel = df["velocidad_kms"]
    q1, med, q3 = vel.quantile([0.25, 0.5, 0.75])
    fig1 = px.histogram(df, x="velocidad_kms", nbins=30, color_discrete_sequence=[GRIS])
    fig1.add_vline(x=med, line_color=AZUL, line_width=3,
                   annotation_text=f"Mediana {med:.1f} km/s", annotation_font_color=AZUL)
    fig1.update_traces(marker_line_color="white", marker_line_width=1,
                       hovertemplate="%{x} km/s<br>%{y} asteroides<extra></extra>")
    estilo(fig1,
           f"La mitad de los asteroides viaja entre {q1:.0f} y {q3:.0f} km/s; el más rápido llega a {vel.max():.0f} km/s",
           "Velocidad relativa a la Tierra (km/s)", "Número de asteroides")
    st.plotly_chart(fig1, use_container_width=True)
    st.caption(
        f"**Distribución.** Mediana de {med:.1f} km/s; el 50 % central está entre {q1:.1f} y {q3:.1f} km/s. "
        f"Hay {int((vel > q3 + 1.5 * (q3 - q1)).sum())} casos extremos por arriba de {q3 + 1.5 * (q3 - q1):.1f} km/s."
    )

# 2) COMPARACIÓN: cuántos hay por clase de tamaño
with col_b:
    conteo = (
        df["clase_tamano"].value_counts()
        .reindex([c for c in CLASES_TAMANO if c in clases_sel])
        .fillna(0)
        .reset_index()
    )
    conteo.columns = ["clase", "n"]
    conteo["pct"] = conteo["n"] / conteo["n"].sum() * 100
    top = conteo.loc[conteo["n"].idxmax()]
    colores = [AZUL if c == top["clase"] else GRIS for c in conteo["clase"]]
    fig2 = go.Figure(go.Bar(
        x=conteo["clase"], y=conteo["n"], marker_color=colores,
        text=[f"{p:.0f} %" for p in conteo["pct"]], textposition="outside",
        hovertemplate="%{x}<br>%{y} asteroides<extra></extra>",
    ))
    estilo(fig2,
           f"El grupo más numeroso es el de {top['clase'].lower()}: {top['pct']:.0f} % de los acercamientos",
           "Diámetro estimado (clase de tamaño)", "Número de asteroides")
    fig2.update_yaxes(range=[0, conteo["n"].max() * 1.15])
    st.plotly_chart(fig2, use_container_width=True)
    grandes = conteo.loc[conteo["clase"].isin(["300 m a 1 km", "Más de 1 km"]), "pct"].sum()
    st.caption(
        f"**Comparación.** {top['pct']:.0f} % de los asteroides está en la clase «{top['clase']}». "
        f"Los de 300 m o más suman {grandes:.1f} %."
    )

col_c, col_d = st.columns(2)

# 3) RELACIÓN: tamaño vs. distancia de paso
with col_c:
    # Spearman = correlación de Pearson sobre los rangos (no necesita scipy)
    rho = df["diametro_m"].rank().corr(df["distancia_lunar"].rank()) if len(df) > 2 else np.nan
    if np.isnan(rho):
        frase = "No hay suficientes datos para medir la relación entre tamaño y distancia"
    elif abs(rho) < 0.2:
        frase = f"El tamaño casi no anticipa qué tan cerca pasa un asteroide (ρ = {rho:.2f})"
    elif rho > 0:
        fuerza = "fuerte" if rho >= 0.5 else "moderada"
        frase = f"Los asteroides más grandes tienden a pasar más lejos: relación {fuerza} (ρ = {rho:.2f})"
    else:
        fuerza = "fuerte" if rho <= -0.5 else "moderada"
        frase = f"Los asteroides más grandes tienden a pasar más cerca: relación {fuerza} (ρ = {rho:.2f})"

    fig3 = px.scatter(
        df.sort_values("peligroso"),
        x="diametro_m", y="distancia_lunar", color="categoria",
        color_discrete_map={"No peligroso": GRIS, "Potencialmente peligroso": AZUL},
        log_x=True, log_y=True, opacity=0.8,
        hover_data={"nombre": True, "diametro_m": ":.0f", "distancia_lunar": ":.1f", "categoria": False},
        labels={"categoria": ""},
    )
    estilo(fig3, frase, "Diámetro estimado (m, escala log)", "Distancia de paso (distancias lunares, escala log)",
           leyenda=True)
    fig3.update_layout(legend=dict(orientation="h", y=-0.2, x=0))
    st.plotly_chart(fig3, use_container_width=True)
    st.caption(
        f"**Relación.** Correlación de Spearman ρ = {rho:.2f}. Los puntos azules son los marcados como "
        f"potencialmente peligrosos ({int(df['peligroso'].sum())})."
    )

# 4) EVOLUCIÓN: acercamientos por día
with col_d:
    diario = df.groupby(df["fecha"].dt.normalize()).size().rename("n").reset_index()
    todas = pd.DataFrame({"fecha": pd.date_range(diario["fecha"].min(), diario["fecha"].max(), freq="D")})
    diario = todas.merge(diario, on="fecha", how="left").fillna({"n": 0})
    pico = diario.loc[diario["n"].idxmax()]
    promedio = diario["n"].mean()

    fig4 = go.Figure()
    fig4.add_trace(go.Scatter(
        x=diario["fecha"], y=diario["n"], mode="lines+markers",
        line=dict(color=GRIS, width=2), marker=dict(color=GRIS, size=6),
        hovertemplate="%{x|%d/%m/%Y}<br>%{y} acercamientos<extra></extra>",
    ))
    fig4.add_trace(go.Scatter(
        x=[pico["fecha"]], y=[pico["n"]], mode="markers+text",
        marker=dict(color=AZUL, size=12), text=[f"{int(pico['n'])}"], textposition="top center",
        textfont=dict(color=AZUL), hoverinfo="skip",
    ))
    fig4.add_hline(y=promedio, line_dash="dot", line_color=AZUL,
                   annotation_text=f"Promedio {promedio:.1f} por día", annotation_font_color=AZUL)
    estilo(fig4,
           f"El día con más acercamientos fue el {pico['fecha']:%d/%m/%Y}, con {int(pico['n'])} asteroides",
           "Fecha de acercamiento", "Acercamientos por día (número de asteroides)")
    fig4.update_yaxes(range=[0, diario["n"].max() * 1.2])
    st.plotly_chart(fig4, use_container_width=True)
    st.caption(
        f"**Evolución.** En promedio pasan {promedio:.1f} asteroides por día; el mínimo fue {int(diario['n'].min())} "
        f"y el máximo {int(pico['n'])}."
    )

# ---------------------------------------------------------------------------
# Tabla de apoyo
# ---------------------------------------------------------------------------
with st.expander("Los 10 pasos más cercanos del periodo"):
    tabla = (
        df.nsmallest(10, "distancia_lunar")[
            ["nombre", "fecha", "diametro_m", "velocidad_kms", "distancia_lunar", "distancia_km", "peligroso"]
        ]
        .rename(columns={
            "nombre": "Asteroide", "fecha": "Fecha", "diametro_m": "Diámetro (m)",
            "velocidad_kms": "Velocidad (km/s)", "distancia_lunar": "Distancia (DL)",
            "distancia_km": "Distancia (km)", "peligroso": "¿Potencialmente peligroso?",
        })
    )
    tabla["Fecha"] = tabla["Fecha"].dt.strftime("%d/%m/%Y")
    st.dataframe(
        tabla, hide_index=True, use_container_width=True,
        column_config={
            "Diámetro (m)": st.column_config.NumberColumn(format="%.0f"),
            "Velocidad (km/s)": st.column_config.NumberColumn(format="%.1f"),
            "Distancia (DL)": st.column_config.NumberColumn(format="%.2f"),
            "Distancia (km)": st.column_config.NumberColumn(format="%.0f"),
        },
    )

st.caption("DL = distancia lunar (≈ 384,400 km). Fuente: NASA NeoWs · api.nasa.gov")
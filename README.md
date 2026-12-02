# ☄️ Asteroides que pasan cerca de la Tierra

Tablero en Streamlit que consume la API **NASA NeoWs** (Near Earth Object Web Service) con llave.
Herramientas de Visualización · IDIA224 · Unidad III — **Alexis Sánchez Sixto**, Universidad Politécnica de Querétaro.

- **App publicada:** https://_______.streamlit.app
- **API:** https://api.nasa.gov (llave gratuita e inmediata, responde JSON)

## Qué muestra

| Gráfica | Tipo de pregunta | Pregunta |
|---|---|---|
| Histograma de velocidad | Distribución | ¿A qué velocidad pasan? ¿Hay casos extremos? |
| Barras por clase de tamaño | Comparación | ¿Qué tamaño de asteroide es el más común? |
| Dispersión tamaño vs. distancia | Relación | ¿Los más grandes pasan más cerca o más lejos? |
| Línea de acercamientos por día | Evolución | ¿Cómo cambia el número de acercamientos día con día? |

Controles en la barra lateral: rango de fechas, tamaño del asteroide, solo potencialmente peligrosos y distancia máxima de paso.

## Correr en tu equipo

```bash
python -m venv venv
source venv/bin/activate          # Windows: venv\Scripts\activate
pip install -r requirements.txt
mkdir -p .streamlit
cp secrets.toml.ejemplo .streamlit/secrets.toml   # y pon tu llave real
streamlit run app.py
```

## Token

La llave **no** está en este repositorio. El código la lee con `st.secrets["nasa_token"]`:
- En local: `.streamlit/secrets.toml` (ignorado por `.gitignore`).
- En Streamlit Cloud: *Settings → Secrets*.

El archivo `secrets.toml.ejemplo` muestra la forma que debe tener.

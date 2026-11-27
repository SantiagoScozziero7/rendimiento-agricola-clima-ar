# 🌾 Rendimiento agrícola y clima en Argentina (1981–2024)

[![Dashboard en vivo](https://img.shields.io/badge/Dashboard-en%20vivo-success?logo=streamlit)](https://rendimiento-agricola-clima-ar-vqh6jlawuaxa85257kxvqp.streamlit.app/)
![Python](https://img.shields.io/badge/Python-3.11-blue)
![scikit--learn](https://img.shields.io/badge/scikit--learn-ML-orange)

**[➡️ Ver el dashboard en vivo](https://rendimiento-agricola-clima-ar-vqh6jlawuaxa85257kxvqp.streamlit.app/)**

![Dashboard - vista general](src/screenshot/agroclima-imagen1.png)

Proyecto de Machine Learning end-to-end que combina 44 años de datos de producción agrícola y clima
en Argentina para **predecir el rendimiento de los cultivos** (kg/ha), **descubrir zonas agroclimáticas**
de forma no supervisada, y **explicar** qué factores mueven ese rendimiento.

---

## Contexto

Este proyecto se desarrolló como trabajo de equipo para la materia **Aprendizaje Automático** de la
Tecnicatura en Ciencias de Datos e Inteligencia Artificial (UGR — Universidad del Gran Rosario),
con el objetivo de aplicar en un caso real las tres grandes familias de modelos vistas en la cursada:
**aprendizaje supervisado, no supervisado y redes neuronales**.

## El problema

¿Qué tan bien se puede predecir el rendimiento de un cultivo (en kg/ha) a partir del clima de la
campaña, la ubicación (provincia/departamento) y el año? Y, más allá de predecir: ¿existen regiones
climáticas naturales en Argentina que ayuden a entender por qué el rendimiento varía tanto entre
zonas?

## Datos

| Fuente | Contenido | Cobertura |
|---|---|---|
| [Estimaciones Agrícolas — MAGyP](https://datos.magyp.gob.ar/dataset/estimaciones-agricolas) | Superficie sembrada/cosechada, producción y rendimiento por cultivo, provincia y departamento | 1981–2024, ~40 cultivos, 23 provincias |
| [NASA POWER](https://power.larc.nasa.gov/) | Temperatura, humedad, precipitación y radiación solar | Anual, por provincia |

Ambas fuentes se combinaron por provincia + año, dando un dataset final de **~111.400 filas** sin
nulos (`data/processed/df_recortado.csv`).

## Enfoque

El trabajo se organizó en tres etapas, siguiendo el programa de la materia:

### 1. Aprendizaje supervisado — predecir el rendimiento

Se compararon **seis modelos** de regresión (objetivo transformado con `log1p` para estabilizar la
varianza entre cultivos de rendimiento muy distinto, como cártamo ~700 kg/ha vs. caña de azúcar
~36.000 kg/ha), bajo un split 80/20 estratificado por cultivo y validación cruzada de 5 folds:

| Modelo | R² test | MAE test (kg/ha) | Tiempo (s) |
|---|---|---|---|
| Regresión Lineal | 0.821 | 1.020 | 0.4 |
| Random Forest | 0.942 | 484 | 105 |
| **LightGBM (optimizado) — ganador** | **0.942** | **500** | **7** |
| MLP (red neuronal) | 0.916 | 687 | 128.5 |

**LightGBM** fue elegido como modelo final por tres razones: es el más estable en validación
cruzada, entrena en una fracción del tiempo de Random Forest, y se interpreta bien con SHAP.

Con **SHAP**, el cultivo explica el 58 % de cada predicción, el clima el 12 %, y el año (que
refleja la mejora tecnológica a lo largo del tiempo) casi el 10 %. Los efectos climáticos son
agronómicamente coherentes: el rendimiento cae por encima de ~20 °C de temperatura media, y la
lluvia óptima se ubica entre 800 y 1.100 mm.

La **red neuronal (MLP)** se incluyó para contrastar empíricamente una idea conocida en la
literatura: en datos tabulares heterogéneos, el gradient boosting suele igualar o superar a las
redes neuronales. El resultado lo confirma — el MLP mejora ampliamente sobre la regresión lineal,
pero no alcanza a LightGBM, y tarda 18 veces más en entrenar.

### 2. Aprendizaje no supervisado — zonas agroclimáticas

Sobre el clima promedio de cada departamento (sin ver rendimiento ni cultivo), se aplicó **PCA**
seguido de **K-Means**:

- 2 componentes principales explican ~91 % de la varianza climática: un eje de temperatura
  (frío→cálido) y un eje de humedad (seco→húmedo).
- **K = 5** (elegido combinando codo, silhouette, dendrograma jerárquico e interpretabilidad)
  produce zonas que coinciden con las regiones agroclimáticas conocidas de Argentina: templada
  húmeda (pampeana), subtropical húmeda (Mesopotamia), fría (Patagonia y Puna), cálida subhúmeda
  (NOA y Chaco) y árida (Cuyo).
- Agregar la zona como variable al modelo supervisado **no mejora la predicción** de forma
  significativa (R² 0.9419 → 0.9426): la información ya estaba, implícita, en el clima y el
  departamento. Su valor es **interpretativo**, no predictivo — permite resumir el error y el
  comportamiento del modelo en 5 regiones en vez de 490 departamentos.
### 3. Dashboard interactivo

Una app de Streamlit ([demo en vivo](https://rendimiento-agricola-clima-ar-vqh6jlawuaxa85257kxvqp.streamlit.app/))
con:

- KPIs generales y evolución temporal de superficie y producción.
- Rankings de cultivos por producción, superficie y rendimiento.
- **Mapa interactivo de Argentina** (provincias, vía [API Georef](https://datos.gob.ar/dataset/jgm-servicio-normalizacion-datos-geograficos),
  CC-BY 4.0): al hacer click en una provincia se muestra su rendimiento promedio, cultivo
  dominante y evolución en el tiempo.
- Filtros por cultivo y rango de años.
## Resultados y conclusión

El modelo ganador (LightGBM) explica el 94 % de la variación del rendimiento con un error promedio
de 500 kg/ha, siendo el cultivo y la ubicación geográfica los factores de mayor peso, por delante
del clima de una campaña puntual. Esto sugiere que, para este problema, "dónde y qué se siembra"
importa más que "qué pasó con el clima ese año" — aunque el clima sigue siendo un factor
relevante y agronómicamente coherente dentro del modelo.

## Limitaciones y trabajo futuro

- El split aleatorio estratificado por cultivo mezcla años entre entrenamiento y prueba. Una
  validación temporal (entrenar hasta un año *t* y predecir en adelante) daría una estimación más
  realista para un escenario de pronóstico, y quedó identificada como mejora pendiente.
- El clima se resume de forma anual; no captura ventanas críticas del ciclo del cultivo (floración,
  llenado de grano) ni eventos extremos puntuales.
- No se incluyen variables logísticas (distancia a puertos, rutas, costos de flete) — el proyecto
  se enfoca en rendimiento agronómico, no en competitividad comercial.
## Cómo ejecutar localmente

```bash
git clone https://github.com/SantiagoScozziero7/rendimiento-agricola-clima-ar.git
cd rendimiento-agricola-clima-ar

python -m venv .venv
source .venv/bin/activate      # Windows: .venv\Scripts\activate

pip install -r requirements.txt
pre-commit install

# Dashboard
streamlit run app/dashboard.py

# Notebooks (EDA, modelado supervisado, no supervisado, red neuronal)
jupyter notebook notebooks/
```

## Estructura del repositorio

```
rendimiento-agricola-clima-ar/
├── app/
│   ├── dashboard.py          # App principal de Streamlit
│   └── mapa_provincias.py    # Mapa interactivo de provincias (click → detalle)
├── data/
│   ├── raw/                  # Fuentes originales (MAGyP, NASA POWER)
│   └── processed/            # Datasets limpios y combinados
├── notebooks/                # Limpieza, EDA, modelado supervisado/no supervisado/red neuronal
├── src/agroclima/            # Funciones compartidas (preparación de datos, métricas)
├── tests/                    # Tests unitarios (pytest)
├── requirements.txt
├── .pre-commit-config.yaml
└── README.md
```

## Tecnologías

Python · pandas · scikit-learn · LightGBM · SHAP · Plotly · Streamlit · pytest · pre-commit (black, ruff, nbstripout)

## Créditos de datos

- Datos agrícolas: Ministerio de Agricultura, Ganadería y Pesca de la Nación (MAGyP), vía su
  [portal de datos abiertos](https://datos.magyp.gob.ar/dataset/estimaciones-agricolas).
- Datos climáticos: [NASA POWER Project](https://power.larc.nasa.gov/), acceso público.
- Polígonos de provincias: [API Georef](https://datos.gob.ar/dataset/jgm-servicio-normalizacion-datos-geograficos)
  (Jefatura de Gabinete de Ministros, Argentina), licencia CC-BY 4.0.

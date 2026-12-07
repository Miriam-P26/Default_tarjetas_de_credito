"""Aplicación Streamlit: riesgo de incumplimiento de tarjetas de crédito.

TP integrador - Implementación de modelos de aprendizaje automático.
Ejercicio académico con datos públicos de clientes de tarjetas de crédito (Taiwán, 2005).

Qué hace:
  1. Calcula la probabilidad de incumplimiento de UN cliente (formulario).
  2. Calcula la probabilidad de muchos clientes a la vez (archivo CSV).
  3. Registra cada uso en una bitácora (bitacora.csv).
  4. Muestra la ficha del modelo (versión, umbral y columnas de entrada).
"""
import sys
import json
import time
from datetime import datetime
from pathlib import Path

import pandas as pd
import sklearn
import streamlit as st

RAIZ = Path(__file__).parent
sys.path.append(str(RAIZ.parent / "modelo"))

RUTA_MODELO = RAIZ.parent / "modelo" / "modelo_v1"
RUTA_BITACORA = RAIZ / "bitacora.csv"

MESES = {
    "sep": "septiembre",
    "ago": "agosto",
    "jul": "julio",
    "jun": "junio",
    "may": "mayo",
    "abr": "abril",
}
EDUCACION = {1: "Posgrado", 2: "Universitario", 3: "Secundario", 4: "Otros"}

# Valores iniciales del formulario (aproximadamente típicos en el conjunto de datos).
FACTURA_INICIAL = {"sep": 22400, "ago": 21200, "jul": 20100, "jun": 19000, "may": 18100, "abr": 17100}
PAGO_INICIAL = {"sep": 2100, "ago": 2000, "jul": 1800, "jun": 1500, "may": 1500, "abr": 1500}


# ---------------------------------------------------------------------------
# Funciones de trabajo (no dependen de la pantalla)
# ---------------------------------------------------------------------------
@st.cache_resource
def cargar_modelo():
    """Carga el modelo empaquetado con MLflow y su archivo de configuración."""
    import mlflow.sklearn

    modelo = mlflow.sklearn.load_model(str(RUTA_MODELO))
    config = json.loads((RUTA_MODELO / "configuracion.json").read_text(encoding="utf-8"))
    return modelo, config


def predecir(modelo, datos, columnas, umbral):
    """Devuelve los datos con la probabilidad de incumplimiento y la decisión, y el tiempo usado."""
    inicio = time.perf_counter()
    probabilidades = modelo.predict_proba(datos[columnas])[:, 1]
    segundos = time.perf_counter() - inicio

    resultado = datos.copy()
    resultado["probabilidad_incumplimiento"] = probabilidades.round(4)
    resultado["decision"] = ["Rechazar" if p >= umbral else "Aprobar" for p in probabilidades]
    return resultado, segundos


def registrar_bitacora(config, canal, resultado, segundos):
    """Agrega una fila a la bitácora con los datos mínimos de auditoría."""
    n = len(resultado)
    if n == 1:
        fila_cliente = resultado.iloc[0]
        resumen = (
            f"limite={fila_cliente['limite_credito']}; edad={fila_cliente['edad']}; "
            f"estado_pago_sep={fila_cliente['estado_pago_sep']}"
        )
        decision = fila_cliente["decision"]
    else:
        resumen = f"archivo con {n} clientes; limite promedio={resultado['limite_credito'].mean():.0f}"
        decision = f"{(resultado['decision'] == 'Rechazar').sum()} de {n} rechazados"

    registro = {
        "fecha_hora": datetime.now().isoformat(timespec="seconds"),
        "version_modelo": config.get("version_modelo", "s/d"),
        "canal": canal,
        "clientes": n,
        "resumen_entrada": resumen,
        "probabilidad_incumplimiento": round(float(resultado["probabilidad_incumplimiento"].mean()), 4),
        "decision": decision,
        "tiempo_ejecucion_s": round(segundos, 4),
        "version_sklearn": sklearn.__version__,
        "version_pandas": pd.__version__,
    }
    try:
        pd.DataFrame([registro]).to_csv(
            RUTA_BITACORA, mode="a", header=not RUTA_BITACORA.exists(), index=False
        )
    except OSError:
        st.warning("No se pudo guardar la bitácora en el servidor.")


# ---------------------------------------------------------------------------
# Pantalla
# ---------------------------------------------------------------------------
def pestana_un_cliente(modelo, config, columnas, umbral):
    st.subheader("Evaluar a un cliente")
    st.write(
        "Completá los datos del cliente (los valores iniciales son aproximadamente típicos) "
        "y presioná **Calcular riesgo**."
    )

    with st.form("formulario_cliente"):
        c1, c2, c3 = st.columns(3)
        limite = c1.number_input("Límite de crédito (NT$)", min_value=0, value=140000, step=10000)
        edad = c2.number_input("Edad", min_value=18, max_value=100, value=34, step=1)
        educacion = c3.selectbox(
            "Nivel educativo",
            options=list(EDUCACION),
            format_func=lambda k: EDUCACION[k],
            index=1,
        )

        st.markdown("**Estado de pago de cada mes** (−2, −1 y 0: sin atraso; 1 a 9: meses de atraso)")
        cols = st.columns(len(MESES))
        estados = {
            m: cols[i].number_input(MESES[m].capitalize(), min_value=-2, max_value=9, value=0, step=1, key=f"estado_{m}")
            for i, m in enumerate(MESES)
        }

        st.markdown("**Monto facturado de cada mes** (NT$)")
        cols = st.columns(len(MESES))
        facturas = {
            m: cols[i].number_input(MESES[m].capitalize(), min_value=-500000, value=FACTURA_INICIAL[m], step=1000, key=f"factura_{m}")
            for i, m in enumerate(MESES)
        }

        st.markdown("**Monto pagado de cada mes** (NT$)")
        cols = st.columns(len(MESES))
        pagos = {
            m: cols[i].number_input(MESES[m].capitalize(), min_value=0, value=PAGO_INICIAL[m], step=500, key=f"pago_{m}")
            for i, m in enumerate(MESES)
        }

        enviado = st.form_submit_button("Calcular riesgo")

    if enviado:
        fila = {"limite_credito": limite, "educacion": educacion, "edad": edad}
        fila.update({f"estado_pago_{m}": v for m, v in estados.items()})
        fila.update({f"factura_{m}": v for m, v in facturas.items()})
        fila.update({f"pago_{m}": v for m, v in pagos.items()})

        resultado, segundos = predecir(modelo, pd.DataFrame([fila]), columnas, umbral)
        registrar_bitacora(config, "formulario", resultado, segundos)

        probabilidad = float(resultado.loc[0, "probabilidad_incumplimiento"])
        decision = resultado.loc[0, "decision"]

        m1, m2 = st.columns(2)
        m1.metric("Probabilidad de incumplimiento", f"{probabilidad:.1%}")
        m2.metric("Umbral de decisión", f"{umbral:.0%}")
        if decision == "Rechazar":
            st.error("Decisión sugerida: **RECHAZAR**. La probabilidad supera el umbral de decisión.")
        else:
            st.success("Decisión sugerida: **APROBAR**. La probabilidad está por debajo del umbral de decisión.")
        st.caption(f"Tiempo de cálculo: {segundos * 1000:.1f} ms")


def pestana_archivo(modelo, config, columnas, umbral):
    st.subheader("Evaluar muchos clientes con un archivo")
    st.write(
        "Subí un archivo CSV con una fila por cliente. Tiene que incluir estas columnas "
        "(puede traer otras, que se ignoran):"
    )
    st.code(", ".join(columnas))

    archivo = st.file_uploader("Archivo CSV", type="csv")
    if archivo is None:
        return

    datos = pd.read_csv(archivo)
    faltantes = [c for c in columnas if c not in datos.columns]
    if faltantes:
        st.error(f"Faltan estas columnas en el archivo: {', '.join(faltantes)}")
        return

    resultado, segundos = predecir(modelo, datos, columnas, umbral)

    clave = f"{archivo.name}-{archivo.size}"
    if st.session_state.get("ultimo_archivo") != clave:
        registrar_bitacora(config, "archivo", resultado, segundos)
        st.session_state["ultimo_archivo"] = clave

    rechazados = int((resultado["decision"] == "Rechazar").sum())
    k1, k2, k3 = st.columns(3)
    k1.metric("Clientes evaluados", f"{len(resultado):,}")
    k2.metric("Rechazados", f"{rechazados:,}")
    k3.metric("Porcentaje rechazado", f"{rechazados / len(resultado):.1%}")

    st.dataframe(resultado.head(50))
    st.download_button(
        "Descargar predicciones (CSV)",
        data=resultado.to_csv(index=False).encode("utf-8"),
        file_name="predicciones.csv",
        mime="text/csv",
    )


def pestana_bitacora():
    st.subheader("Bitácora de uso")
    st.write(
        "Cada predicción queda registrada con fecha y hora, versión del modelo, resumen de los datos de "
        "entrada, resultado, tiempo de ejecución y versiones del software."
    )
    if RUTA_BITACORA.exists():
        bitacora = pd.read_csv(RUTA_BITACORA)
        st.dataframe(bitacora.iloc[::-1].head(100))
        st.download_button(
            "Descargar bitácora (CSV)",
            data=bitacora.to_csv(index=False).encode("utf-8"),
            file_name="bitacora.csv",
            mime="text/csv",
        )
    else:
        st.info("Todavía no hay registros. Hacé una predicción en la primera o en la segunda pestaña.")
    st.caption(
        "En Streamlit Community Cloud los archivos que genera la aplicación pueden borrarse al reiniciarla; "
        "por eso conviene descargar la bitácora."
    )


def pestana_ficha(config, columnas, umbral):
    st.subheader("Ficha del modelo")
    st.write(f"**Modelo:** {config.get('modelo', 's/d')}")
    st.write(f"**Versión:** {config.get('version_modelo', 's/d')}")
    st.write(f"**Umbral de decisión:** {umbral:.2f} (se rechaza si la probabilidad de incumplir es igual o mayor)")
    st.write(
        "**Variables sensibles no utilizadas como predictores:** "
        + ", ".join(config.get("variables_sensibles_excluidas", []))
    )
    st.write("**Columnas de entrada:**")
    st.code(", ".join(columnas))
    st.write("**Limitaciones**")
    st.markdown(
        "- Ejercicio académico con datos públicos de Taiwán de 2005; no debe usarse para decisiones reales.\n"
        "- Los costos que definen el umbral son supuestos de trabajo.\n"
        "- El modelo da una probabilidad: la decisión final debe ser revisada por una persona."
    )


def main():
    st.set_page_config(page_title="Riesgo de incumplimiento", page_icon="💳", layout="wide")
    st.title("Riesgo de incumplimiento de tarjetas de crédito")
    st.caption("TP integrador · Implementación de modelos de aprendizaje automático")

    modelo, config = cargar_modelo()
    columnas = config["columnas_entrada"]
    umbral = float(config["umbral_decision"])

    t1, t2, t3, t4 = st.tabs(["Un cliente", "Archivo de clientes", "Bitácora", "Ficha del modelo"])
    with t1:
        pestana_un_cliente(modelo, config, columnas, umbral)
    with t2:
        pestana_archivo(modelo, config, columnas, umbral)
    with t3:
        pestana_bitacora()
    with t4:
        pestana_ficha(config, columnas, umbral)


if __name__ == "__main__":
    main()

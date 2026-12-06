
"""Transformaciones sin estado del modelo de default de tarjetas (no aprenden nada de los datos)."""
import pandas as pd

PAGOS = ["pago_sep", "pago_ago", "pago_jul", "pago_jun", "pago_may", "pago_abr"]
NUEVAS = ["utilizacion_credito", "promedio_pagos"]


def limpiar(datos):
    """Reglas del EDA: categorías poco frecuentes de educación y estado civil a 'otros'."""
    datos = datos.copy()
    if "educacion" in datos.columns:
        datos["educacion"] = datos["educacion"].replace({0: 4, 5: 4, 6: 4})
    if "estado_civil" in datos.columns:
        datos["estado_civil"] = datos["estado_civil"].replace({0: 3})
    return datos


def agregar_predictores(datos):
    """Variables nuevas de la opción 2."""
    datos = datos.copy()
    datos["utilizacion_credito"] = datos["factura_sep"] / (datos["limite_credito"] + 1)  # qué parte del límite usa
    datos["promedio_pagos"] = datos[PAGOS].mean(axis=1)                                   # cuánto paga en promedio
    return datos

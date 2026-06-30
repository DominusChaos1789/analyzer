# -*- coding: utf-8 -*-
"""Estadísticas y exportación a Excel."""
from __future__ import annotations

import logging
import os
from datetime import datetime
from typing import Dict, Optional

import pandas as pd

from .config import DEFAULT_OUTPUT_DIR

logger = logging.getLogger(__name__)

# Columnas por hoja del reporte
_COLS_DECISION = ['conversacion_id', 'cedula', 'numero_celular', 'conversacion_completa',
                  'confianza', 'mensaje_clave', 'razon_decision', 'oferta_detectada_en_posicion',
                  'proveedor', 'fecha_reporte']
_COLS_SIN_OFERTA = ['conversacion_id', 'cedula', 'numero_celular', 'conversacion_completa',
                    'mensaje_clave', 'razon_decision']
_COLS_TODOS = ['conversacion_id', 'cedula', 'numero_celular', 'fecha_inicio', 'confianza',
               'mensaje_clave', 'total_mensajes', 'sentimiento_promedio', 'razon_decision',
               'oferta_detectada_en_posicion', 'mensaje_clave']


def generate_statistics(df: pd.DataFrame) -> Dict:
    """Métricas agregadas del análisis."""
    total = len(df)
    def count(value):
        return len(df[df['acepto_oferta'] == value])

    aceptaciones = count('SÍ')
    rechazos = count('NO')
    sin_oferta = count('SIN OFERTA FINANCIERA')
    sin_respuesta = count('SIN RESPUESTA CLIENTE')
    errores = count('ERROR')

    con_oferta = total - sin_oferta - sin_respuesta - errores
    tasa = (aceptaciones / con_oferta * 100) if con_oferta > 0 else 0

    conf_si = df[df['acepto_oferta'] == 'SÍ']['confianza'].mean()
    conf_no = df[df['acepto_oferta'] == 'NO']['confianza'].mean()
    sentimiento = df['sentimiento_promedio'].mean()

    def safe(x, nd):
        return round(x, nd) if not pd.isna(x) else 0

    return {
        "fecha_analisis": datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
        "version_sistema": "2.7 - Patrones flujo real + Tasa 0% + Urgencia + Elección plazo",
        "total_conversaciones": total,
        "conversaciones_con_oferta_financiera": con_oferta,
        "aceptaciones": aceptaciones,
        "rechazos": rechazos,
        "sin_oferta": sin_oferta,
        "sin_respuesta": sin_respuesta,
        "errores": errores,
        "tasa_aceptacion_real_pct": round(tasa, 2),
        "confianza_promedio_aceptaciones": safe(conf_si, 2),
        "confianza_promedio_rechazos": safe(conf_no, 2),
        "sentimiento_promedio_general": safe(sentimiento, 3),
        "clientes_unicos": df['cedula'].nunique(),
        "ofertas_detectadas": "Tasa 0%, Cancelación, Prórroga, Gran Beneficio, Ayuda Al día, Pago Mora",
    }


def _write_sheet(writer, df, value, columns, sheet_name):
    """Escribe una hoja filtrando por decisión; devuelve nº de filas."""
    subset = df[df['acepto_oferta'] == value].copy()
    if subset.empty:
        return 0
    cols = [c for c in columns if c in subset.columns]
    subset[cols].to_excel(writer, sheet_name=sheet_name, index=False)
    return len(subset)


def save_analysis(df: pd.DataFrame, output_file: Optional[str] = None) -> Optional[str]:
    """Genera el Excel con todas las hojas. Devuelve la ruta (o un backup)."""
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    output_file = output_file or f"{DEFAULT_OUTPUT_DIR}/analisis_contextual_v2.7_{timestamp}.xlsx"

    try:
        logger.info("Iniciando guardado v2.7 de %d registros", len(df))
        with pd.ExcelWriter(output_file, engine='openpyxl') as writer:
            n = _write_sheet(writer, df, 'SÍ', _COLS_DECISION, 'ACEPTARON')
            print(f"✅ ACEPTARON v2.7: {n:,} registros")
            n = _write_sheet(writer, df, 'NO', _COLS_DECISION, 'RECHAZARON')
            print(f"❌ RECHAZARON v2.7: {n:,} registros")
            n = _write_sheet(writer, df, 'SIN OFERTA FINANCIERA', _COLS_SIN_OFERTA, 'SIN_OFERTA_FINANCIERA')
            print(f"⚠️ SIN_OFERTA_FINANCIERA v2.7: {n:,} registros")

            cols_todos = [c for c in dict.fromkeys(_COLS_TODOS) if c in df.columns]
            df[cols_todos].to_excel(writer, sheet_name='TODOS_RESULTADOS', index=False)
            print(f"📊 TODOS_RESULTADOS v2.7: {len(df):,} registros")

            pd.DataFrame([generate_statistics(df)]).to_excel(
                writer, sheet_name='ESTADISTICAS_V2_7', index=False)
            df.to_excel(writer, sheet_name='DETALLE_COMPLETO', index=False)

        print(f"✅ Excel contextual v2.7 generado: {output_file}")
        logger.info("Archivo v2.7 guardado: %s", output_file)
        return output_file

    except Exception as e:
        logger.error("Error guardando archivo v2.7: %s", e)
        try:
            backup = f"backup_analisis_v2.7_{timestamp}.xlsx"
            df.to_excel(backup, index=False)
            print(f"💾 Archivo de respaldo v2.7 creado: {backup}")
            return backup
        except Exception:
            print("❌ No se pudo crear archivo de respaldo v2.7")
            return None

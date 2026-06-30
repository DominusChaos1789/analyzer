# -*- coding: utf-8 -*-
"""Orquestador: une detección, extracción, visualización y reporte."""
from __future__ import annotations

import logging
from typing import Dict, List, Optional, Tuple

import pandas as pd

from . import field_extraction, reporting
from .config import (COL_CEDULA, COL_CONVERSATION_ID, COL_FECHA_ENVIO,
                     COL_FECHA_REPORTE, COL_FECHA_RESPUESTA, COL_MENSAJE,
                     COL_NUMERO_CELULAR, COL_PROVEEDOR, COL_REMITENTE,
                     DEFAULT_INPUT_PATH, REMITENTE_BOT, REMITENTE_CLIENTE)
from .offer_detection import evaluate_client_response, find_offer_position
from .visualization import build_conversation_script

logger = logging.getLogger(__name__)


def _safe_cell(row, idx, default=''):
    return row.iloc[idx] if len(row) > idx else default


def _safe_meta(conversation_data, idx, default='N/A'):
    try:
        first = conversation_data.iloc[0]
        return str(first.iloc[idx]) if len(first) > idx else default
    except Exception:
        return default


class ContextualAnalyzer:
    """Analizador contextual de conversaciones de WhatsApp (Banco de Bogotá)."""

    # ---- Conversión de filas crudas a mensajes ----------------------------
    @staticmethod
    def _rows_to_messages(conversation_data: pd.DataFrame) -> List[Dict]:
        messages = []
        for _, row in conversation_data.iterrows():
            raw = str(_safe_cell(row, COL_REMITENTE)).strip()
            remitente = REMITENTE_BOT if raw in ('', 'nan') or pd.isna(_safe_cell(row, COL_REMITENTE)) else raw
            messages.append({
                'fecha_envio': _safe_cell(row, COL_FECHA_ENVIO),
                'fecha_respuesta': _safe_cell(row, COL_FECHA_RESPUESTA),
                'remitente': remitente,
                'mensaje': str(_safe_cell(row, COL_MENSAJE)).strip(),
            })
        return messages

    @staticmethod
    def _empty_result(reason: str, messages, client_messages, offer_position,
                      acepto, conversation_id, offer_type, numero_celular,
                      proveedor, fecha_reporte) -> Dict:
        return {
            'acepto_oferta': acepto,
            'confianza': 0,
            'mensaje_clave': reason,
            'conversacion_completa': build_conversation_script(
                messages, conversation_id, offer_type, numero_celular),
            'fecha_inicio': str(messages[0]['fecha_envio']).split()[0] if messages else '',
            'fecha_ultima_respuesta': (str(client_messages[-1]['fecha_respuesta']).split()[0]
                                       if client_messages else ''),
            'total_mensajes': len(messages),
            'sentimiento_promedio': 0,
            'razon_decision': reason,
            'oferta_detectada_en_posicion': offer_position if offer_position is not None else 'No detectada',
            'proveedor': proveedor,
            'fecha_reporte': fecha_reporte,
            'numero_celular': numero_celular,
        }

    # ---- Procesamiento de una conversación --------------------------------
    def process_conversation(self, conversation_data: pd.DataFrame,
                             conversation_id=None) -> Dict:
        try:
            messages = self._rows_to_messages(conversation_data)
            proveedor = _safe_meta(conversation_data, COL_PROVEEDOR)
            fecha_reporte = _safe_meta(conversation_data, COL_FECHA_REPORTE)
            numero_celular = _safe_meta(conversation_data, COL_NUMERO_CELULAR)
            if numero_celular.lower() == 'nan':
                numero_celular = 'N/A'

            offer_position, offer_type = find_offer_position(messages)
            client_messages = [m for m in messages if m['remitente'] == REMITENTE_CLIENTE]

            if not client_messages:
                return self._empty_result(
                    'No hay mensajes del cliente', messages, client_messages,
                    offer_position, 'SIN RESPUESTA CLIENTE', conversation_id,
                    offer_type, numero_celular, proveedor, fecha_reporte)

            if offer_position is None:
                return self._empty_result(
                    'No se detectó oferta financiera real', messages, client_messages,
                    None, 'SIN OFERTA FINANCIERA', conversation_id,
                    offer_type, numero_celular, proveedor, fecha_reporte)

            best_score, accepted, reason = evaluate_client_response(
                messages, offer_position, offer_type)

            sentimientos = []
            for i, msg in enumerate(messages):
                if i > offer_position and msg['remitente'] == REMITENTE_CLIENTE:
                    from . import sentiment
                    sentimientos.extend(sentiment.analyze(msg['mensaje']).values())
            avg_sentiment = sum(sentimientos) / len(sentimientos) if sentimientos else 0

            return {
                'acepto_oferta': "SÍ" if accepted else "NO",
                'confianza': abs(best_score),
                'mensaje_clave': reason,
                'conversacion_completa': build_conversation_script(
                    messages, conversation_id, offer_type, numero_celular),
                'fecha_inicio': str(messages[0]['fecha_envio']).split()[0] if messages else '',
                'fecha_ultima_respuesta': str(client_messages[-1]['fecha_respuesta']).split()[0],
                'total_mensajes': len(messages),
                'sentimiento_promedio': round(avg_sentiment, 3),
                'razon_decision': reason,
                'oferta_detectada_en_posicion': offer_position + 1,
                'proveedor': proveedor,
                'fecha_reporte': fecha_reporte,
                'numero_celular': numero_celular,
            }

        except Exception as e:
            error_msg = f"Error procesando conversación v2.7: {e}"
            logger.error(error_msg)
            return {
                'acepto_oferta': 'ERROR', 'confianza': 0, 'mensaje_clave': error_msg,
                'conversacion_completa': 'Error en procesamiento v2.7', 'fecha_inicio': '',
                'fecha_ultima_respuesta': '', 'total_mensajes': 0, 'sentimiento_promedio': 0,
                'razon_decision': error_msg, 'oferta_detectada_en_posicion': 'Error',
                'proveedor': 'N/A', 'fecha_reporte': 'N/A', 'numero_celular': 'N/A',
            }

    # ---- DataFrame "extra" con campos extraídos ---------------------------
    def build_extra_dataframe(self, df: pd.DataFrame) -> pd.DataFrame:
        df.columns = df.columns.str.strip()
        filas = []
        for _, row in df.iterrows():
            campos = field_extraction.extract_fields(row["conversacion_completa"])
            for c in campos:
                filas.append({
                    "cedula": row["cedula"],
                    "conversacion_id": row["conversacion_id"],
                    "conversacion_completa": row["conversacion_completa"],
                    "fecha_ultima_respuesta": row["fecha_ultima_respuesta"],
                    **c,
                })

        df_extra = pd.DataFrame(filas).replace("", pd.NA)
        df_extra["tipo_analisis"] = "analisis contextual"
        df_extra = df_extra[df_extra["tipo_negociacion"] != "Acuerdos de pago"]
        return df_extra

    # ---- Procesamiento de archivo completo --------------------------------
    def process_file(self, filepath: str = DEFAULT_INPUT_PATH) -> Optional[pd.DataFrame]:
        import os
        print(f"📁 Buscando archivo: {filepath}")
        if not os.path.exists(filepath):
            print(f"❌ Error: Archivo no encontrado: {filepath}")
            logger.error("Archivo no encontrado: %s", filepath)
            return None

        print("📂 Cargando datos...")
        df = pd.read_excel(filepath)
        print(f"✅ Datos cargados: {len(df):,} registros")

        groups = df.groupby(df.iloc[:, COL_CONVERSATION_ID])
        total = len(groups)
        print(f"📊 Encontradas {total:,} conversaciones únicas")

        results = []
        for i, (conversation_id, conversation_data) in enumerate(groups):
            if pd.isna(conversation_id):
                continue
            cedula = _safe_cell(conversation_data.iloc[0], COL_CEDULA) if len(conversation_data) else ''
            result = self.process_conversation(conversation_data, conversation_id)
            result.update({'conversacion_id': str(conversation_id), 'cedula': str(cedula)})
            results.append(result)
            if i % 50 == 0:
                print(f"⏳ Progreso v2.7: {i + 1}/{total} ({(i + 1) / total * 100:.1f}%)")

        print(f"✅ Análisis v2.7 completado: {len(results):,} conversaciones procesadas")
        return pd.DataFrame(results)

    # ---- Atajo: procesar y guardar ----------------------------------------
    def run(self, filepath: str = DEFAULT_INPUT_PATH) -> Tuple[Optional[pd.DataFrame], Optional[str]]:
        df = self.process_file(filepath)
        if df is None:
            return None, None
        output_file = reporting.save_analysis(df)
        stats = reporting.generate_statistics(df)
        print("\n📊 === ANÁLISIS CONTEXTUAL v2.7 COMPLETADO ===")
        print(f"📊 Total conversaciones: {stats['total_conversaciones']:,}")
        print(f"🎯 Con oferta financiera: {stats['conversaciones_con_oferta_financiera']:,}")
        print(f"✅ Aceptaciones REALES: {stats['aceptaciones']:,}")
        print(f"❌ Rechazos: {stats['rechazos']:,}")
        print(f"📈 Tasa de aceptación REAL: {stats['tasa_aceptacion_real_pct']:.2f}%")
        return df, output_file

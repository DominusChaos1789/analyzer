# -*- coding: utf-8 -*-
"""Constantes de configuración: umbrales, columnas del Excel y rutas."""

# --- Umbrales de decisión (v2.7) ---
OFFER_SCORE_THRESHOLD = 5          # score mínimo para considerar un mensaje como oferta
ACCEPTANCE_CONFIDENCE = 70         # score mínimo del cliente para decisión "SÍ"
MIN_FLOW_VARIABLES = 3             # nº de variables de plantilla para sumar bonus
MIN_FINANCIAL_INDICATORS = 2       # nº de indicadores financieros para confirmar oferta
FINANCIAL_VALIDATION_FROM = 10     # se valida lo financiero solo si el score ya superó esto

# --- Índices de columnas en el Excel de entrada (0-based) ---
COL_FECHA_ENVIO = 1
COL_CEDULA = 2
COL_NUMERO_CELULAR = 7
COL_CONVERSATION_ID = 9
COL_MENSAJE = 11
COL_FECHA_RESPUESTA = 12
COL_REMITENTE = 5
COL_PROVEEDOR = 17
COL_FECHA_REPORTE = 18

# --- Remitentes ---
REMITENTE_BOT = "Bot"
REMITENTE_CLIENTE = "Usuario"

# --- Rutas (aproximadas; quedaron parcialmente fuera de pantalla en el video) ---
DEFAULT_INPUT_PATH = "//f-vsasbi02/SASSHARE/Output/BdB/WHT/COB/CONSOLIDADO_FLUJO/consolidado.xlsx"
DEFAULT_OUTPUT_DIR = "//f-vsasbi02/SASSHARE/.../Users/jdbarriosh/Documents"

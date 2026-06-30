# -*- coding: utf-8 -*-
"""
analyzer_bogota
===============
Refactor modular del analizador contextual de conversaciones de WhatsApp
(Banco de Bogotá, v2.7). Detecta ofertas financieras hechas a clientes en mora,
determina si el cliente aceptó, extrae los campos del acuerdo y genera reportes.

Este paquete es una versión REORGANIZADA y más legible del script original
`Analyzer_Banco_Bogota.py` (reconstruido desde video). El comportamiento se
mantiene; lo que cambia es la estructura:

    patterns.py        -> Todas las tablas de regex/scores como DATOS
    sentiment.py       -> Análisis de sentimiento (NLP opcional)
    offer_detection.py -> Detección y scoring de ofertas + decisión del cliente
    field_extraction.py-> Extracción de cédula, tasa, plazo, fecha, cuota, etc.
    visualization.py   -> Render del "guión" de la conversación
    reporting.py       -> Estadísticas y exportación a Excel
    analyzer.py        -> Orquestador (ContextualAnalyzer)
    config.py          -> Constantes/umbrales/rutas

⚠️ Las expresiones regulares provienen de una reconstrucción aproximada;
revísalas contra el original antes de usar en producción.
"""
from .analyzer import ContextualAnalyzer

__all__ = ["ContextualAnalyzer"]
__version__ = "2.7"

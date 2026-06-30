# -*- coding: utf-8 -*-
"""
Analyzer_Banco_Bogota.py
========================
Sistema de Análisis Contextual de conversaciones de WhatsApp (v2.7) para
detectar y clasificar las OFERTAS que el banco (Banco de Bogotá) hace a
clientes con deudas en mora: detección de ofertas, scoring, extracción de
campos (cédula, obligaciones, tasa, plazo, fecha de pago, cuota, abono),
detección de aceptación del cliente y confirmación del bot, y exportación a Excel.

⚠️ ORIGEN / EXACTITUD
Este archivo fue RECONSTRUIDO a partir de un video (grabación de pantalla
hecha con celular: `1000024996.mp4`) del archivo original
`analyzer_extractor_modified.py` (~1.727 líneas, clase WhatsAppContextualAnalyzer).
La estructura, los métodos, el flujo lógico y los textos (print/logging) son
fieles. Sin embargo, por la calidad de la grabación (pulso, ángulo, reflejos),
MUCHAS EXPRESIONES REGULARES y algunos valores numéricos (scores) son
APROXIMADOS y deben revisarse contra el original antes de ejecutar en producción.
Las secciones marcadas con "NOTA"/"aproximadas" son las menos legibles
(CUOTA/ABONO, CÉDULA, OBLIGACIONES y algunas rutas de archivo).
"""
import re
import pandas as pd
import logging
from datetime import datetime
import warnings
import os
warnings.filterwarnings('ignore')

# Configurar logging avanzado
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('analyzer.log', encoding='utf-8'),
        logging.StreamHandler()
    ]
)

print("🔥 === SISTEMA SÚPER INTELIGENTE DE ANÁLISIS CONTEXTUAL v2.7 ===")
print("✅ CORRECCIÓN v2.7: Flujo real completo + Soluciones específicas + Número celular")
print("🎯 ENTRENADO: Todas las ofertas del flujo de producción real")
print("🆕 NUEVO: Solución AL DÍA, Rebaja Intereses, Tasa 0%, Pago Mora Condiciones, DataCrédito")
print("📉 UMBRAL REDUCIDO: Score ≥5 para máxima sensibilidad")
print("0️⃣ TASA 0%: Detecta ofertas de cero interés automáticamente")
print("📮 PAGO MORA: Detecta 'Pago Mora de Contado para tu CARTERA/TARJETA'")
print("🤖 BOT CONFIRMA: '¡Perfecto! en los próximos días aplicaremos tu solicitud'")
print("📱 CELULAR: Incluye número de celular (columna 8) en reportes y guión")
print("=" * 70)

# TextBlob y NLTK
try:
    from textblob import TextBlob
    import nltk
    try:
        nltk.data.find('tokenizers/punkt')
        nltk.data.find('corpora/vader_lexicon')
    except LookupError:
        print("📥 Descargando recursos de NLTK...")
        try:
            nltk.download('punkt', quiet=True)
            nltk.download('vader_lexicon', quiet=True)
            nltk.download('punkt_tab', quiet=True)
        except:
            print("⚠️ Algunos recursos NLTK no se pudieron descargar")
    TEXTBLOB_AVAILABLE = True
    print("✅ TextBlob + NLTK: Análisis de sentimiento ACTIVO")
except ImportError:
    TEXTBLOB_AVAILABLE = False
    print("⚠️ TextBlob no disponible")

# FuzzyWuzzy
try:
    from fuzzywuzzy import fuzz, process
    FUZZYWUZZY_AVAILABLE = True
    print("✅ FuzzyWuzzy: Coincidencias aproximadas ACTIVO")
except ImportError:
    FUZZYWUZZY_AVAILABLE = False
    print("⚠️ FuzzyWuzzy no disponible")

# spaCy
try:
    import spacy
    nlp = spacy.load("es_core_news_sm")
    SPACY_AVAILABLE = True
    print("✅ spaCy: Análisis de entidades y contexto ACTIVO")
except (ImportError, OSError) as e:
    SPACY_AVAILABLE = False
    print("⚠️ spaCy no disponible")

# BERT Transformers
try:
    from transformers import pipeline
    import ssl
    import urllib3

    ssl._create_default_https_context = ssl._create_unverified_context
    urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

    print("🧠 Cargando modelo BERT...")
    sentiment_pipeline = pipeline(
        "sentiment-analysis",
        model="nlptown/bert-base-multilingual-uncased-sentiment",
        return_all_scores=True
    )
    TRANSFORMERS_AVAILABLE = True
    print("🧠 BERT Transformers: Análisis contextual ACTIVO")
except Exception as e:
    TRANSFORMERS_AVAILABLE = False
    print("⚠️ BERT Transformers no disponible")

print(f"\n🔧 ESTADO DEL SISTEMA:")
print(f"   TextBlob: {'✅' if TEXTBLOB_AVAILABLE else '❌'}")
print(f"   FuzzyWuzzy: {'✅' if FUZZYWUZZY_AVAILABLE else '❌'}")
print(f"   spaCy: {'✅' if SPACY_AVAILABLE else '❌'}")
print(f"   BERT: {'✅' if TRANSFORMERS_AVAILABLE else '❌'}")
print("=" * 70)


class WhatsAppContextualAnalyzer:
    def __init__(self):
        # Patrones de no-ofertas (falsos positivos)
        self.patrones_no_oferta = [
            r'tratamiento.*datos.*personales',
            r'política.*tratamiento.*datos',
            r'autorización.*datos',
            r'términos.*condiciones.*generales',
            r'tipo.*documento',
            r'número.*identificación',
            r'información.*correcta',
            r'tipo.*asesoría',
            r'selecciona.*opción',
            r'menú.*anterior'
        ]

        # Patrones de aceptación AMPLIADOS v2.7
        self.patrones_aceptacion_oferta = [
            (r'\b(sí,?\s*estoy\s+de\s+acuerdo)\b', 100),
            (r'\b(si,?\s*estoy\s+de\s+acuerdo)\b', 100),
            (r'\b(acepto\s+la\s+oferta)\b', 98),
            (r'\b(acepto\s+la\s+propuesta)\b', 98),
            (r'\b(acepto\s+todo)\b', 95),
            (r'\b(perfecto,?\s*acepto)\b', 95),
            (r'\b(sí,?\s*acepto)\b', 90),
            (r'\b(si,?\s*acepto)\b', 90),
            (r'\b(dale,?\s*acepto)\b', 88),
            (r'\b(ok,?\s*acepto)\b', 85),
            (r'\b(me\s+parece\s+bien)\b', 85),
            (r'\b(está\s+bien)\b', 80),
            (r'\b(de\s+acuerdo)\b', 80),
            (r'\b(acepto)\b', 80),
            (r'\b(aceptar)\b', 80),
            (r'\b(me\s+interesa)\b', 90),
            (r'\b(información)\b', 60),
            (r'\b(quiero\s+saber\s+más)\b', 60),
            (r'\b(acepto\s+las\s+condiciones)\b', 95),
            (r'\b(estoy\s+interesado)\b', 95),
            (r'\b(me\s+parece\s+excelente)\b', 88),
            (r'\b(vamos\s+adelante)\b', 90),
            (r'\b(hagamos\s+el\s+trato)\b', 95),
            (r'\b(acepto\s+la\s+oferta)\b', 100),
            (r'\b(sí)\b', 95),
            (r'\b(si)\b', 95),
            (r'\b(confirmo)\b', 90),
            (r'\b(confirmamos)\b', 90),
            (r'\b(continuamos)\b', 90),
            (r'\b(ok)\b', 85),
            (r'\b(okay)\b', 85),
            # NUEVO v2.7: "OK" como aceptación
            (r'\b(ok)\b', 85),
            (r'\b(\d{1,2}\s+meses)\b', 95),
            (r'\b(\d{1,2}\s+meses?)\b', 95),
            (r'\b(12\s+meses?|24\s+meses?|48\s+meses?|60\s+meses?|72\s+meses?)\b', 90),
            # NUEVO v2.7: Respuestas específicas del flujo - elección de plazos
            (r'\b(24\s+meses)\b', 90),   # Elección de 24 meses
            (r'\b(36\s+meses)\b', 90),   # Elección de 36 meses
            (r'\b(48\s+meses)\b', 90),   # Elección de 48 meses
            (r'\b(60\s+meses)\b', 90),   # Elección de 60 meses
            (r'\b(72\s+meses)\b', 90),   # Elección de 72 meses
            # NUEVO v2.7: Botones del flujo
            (r'\b(aceptar)\b', 95),      # Sin \b porque puede venir como botón
            # NUEVO v2.7: Variantes específicas del flujo real
            (r'aceptar', 95),            # "ACEPTAR", "Aceptar", "aceptar"
            (r'información', 70)         # Botón "Información" - interés menor
        ]

        self.patrones_rechazo = [
            (r'\b(no\s+acepto)\b', -100),
            (r'\b(rechazo\s+la\s+oferta)\b', -100),
            (r'\b(no\s+me\s+interesa)\b', -95),
            (r'\b(no\s+estoy\s+de\s+acuerdo)\b', -95),
            (r'\b(no\s+gracias)\b', -90),
            (r'\b(no\s+quiero)\b', -88),
            (r'\b(no\s+me\s+sirve)\b', -85),
            (r'\b(no\s+puedo)\b', -80),
            (r'\b(después)\b', -75),
            (r'\b(despues)\b', -75),
            (r'\b(mañana)\b', -75),
            (r'\b(más\s+tarde)\b', -75),
            (r'\b(lo\s+pienso)\b', -70),
            (r'\b(déjame\s+pensarlo)\b', -70),
            (r'\b(déjame\s+pensar)\b', -70),
            (r'\b(tal\s+vez\s+luego)\b', -70),
            (r'\b(no\s+sé)\b', -65),
            (r'\b(no\s+se)\b', -60),
            (r'\b(no\s+me\s+convence)\b', -80),
            (r'\b(prefiero\s+no)\b', -80),
            (r'\b(no\s+es\s+para\s+mí)\b', -90)
        ]

        logging.info("Analizador contextual v2.7 inicializado - Patrones del flujo real + Tasa 0% + Pago Mora")

    def detect_real_offer_position(self, messages):
        """Detecta ofertas financieras reales - v2.7 CON PATRONES DEL FLUJO REAL Y ELECCIÓN PLAZO"""
        offer_positions = []
        for i, msg in enumerate(messages):
            if msg['remitente'] == 'Bot':
                text = str(msg['mensaje']).lower()
                offer_score = 0

                # PASO 1: OFERTAS ESPECÍFICAS DEL FLUJO REAL (MÁXIMA PRIORIDAD)

                # TASA 0% - OFERTA ESPECIAL (Score +20) - NUEVA v2.7
                if re.search(r'tasa\s*0%.*si,?\s*existe.*cero\s*por\s*ciento', text):
                    offer_score += 20
                    logging.info("OFERTA TASA 0% DETECTADA")
                elif re.search(r'redferimos\s*el\s*saldo.*tasa.*0%', text):
                    offer_score += 20
                    logging.info("OFERTA REDIFERIMIENTO TASA 0% DETECTADA")
                elif re.search(r'sin\s*pagar\s*intereses.*ponerte\s*al\s*día', text):
                    offer_score += 20
                    logging.info("OFERTA SIN INTERESES DETECTADA")

                # CANCELACIÓN TOTAL (Score +18) - NUEVA v2.7
                elif re.search(r'cancelación\s*total.*el\s*día', text):
                    offer_score += 18
                    logging.info("OFERTA CANCELACIÓN TOTAL DETECTADA")

                # PRÓRROGA / CAMPAÑA ESPECIAL (Score +17) - NUEVA v2.7
                elif re.search(r'prórroga.*campaña\s*especial', text):
                    offer_score += 17
                    logging.info("OFERTA PRÓRROGA CAMPAÑA ESPECIAL DETECTADA")
                elif re.search(r'trasladar\s*el\s*capital\s*vencido\s*al\s*final', text):
                    offer_score += 17
                    logging.info("OFERTA PRÓRROGA CON TRASLADO DETECTADA")

                # ELECCIÓN DE PLAZO - NUEVA ESPECÍFICA (Score +17) - NUEVA v2.7
                elif re.search(r'podrás\s*elegir\s*un\s*nuevo\s*plazo\s*para\s*pagar\s*tu\s*tarjeta', text):
                    offer_score += 17
                    logging.info("OFERTA ELECCIÓN PLAZO TARJETA ESPECÍFICA DETECTADA")
                elif re.search(r'podrás\s*elegir\s*nuevo\s*plazo\s*para\s*pagar\s*tu\s*tarjeta', text):
                    offer_score += 17
                    logging.info("OFERTA ELECCIÓN PLAZO TARJETA SIMPLE DETECTADA")

                # ACTUALIZAR TARJETA DE CRÉDITO (Score +16) - NUEVA v2.7
                elif re.search(r'actualizar\s*tu\s*tarjeta\s*de\s*crédito', text):
                    offer_score += 16
                    logging.info("OFERTA ACTUALIZAR TARJETA DETECTADA")
                elif re.search(r'reduciendo\s*tus\s*cuotas\s*mensuales\s*con\s*plazos', text):
                    offer_score += 16
                    logging.info("OFERTA REDUCIR CUOTAS CON PLAZOS DETECTADA")

                # ELECCIÓN DE PLAZOS ESPECÍFICA (Score +16) - NUEVA v2.7
                elif re.search(r'elegir\s*tu\s*plazo.*24.*36.*48.*60', text):
                    offer_score += 16
                    logging.info("OFERTA PLAZOS FORMATO ESPECÍFICO DETECTADA")
                elif re.search(r'24\s*36\s*48\s*60\s*meses', text):
                    offer_score += 16
                    logging.info("OFERTA PLAZOS FORMATO ESPECÍFICO DETECTADA")
                elif re.search(r'ahora,?\s*elige\s*tu\s*plazo', text):
                    offer_score += 16
                    logging.info("OFERTA ELIGE PLAZO DETECTADA")

                # NOVACIÓN TARJETA DE CRÉDITO (Score +15) - EXISTENTE MEJORADA
                elif re.search(r'novación\s*para\s*tu\s*producto', text):
                    offer_score += 15
                    logging.info("OFERTA NOVACIÓN DETECTADA")

                # PAGO MORA DE CONTADO (Score +15) - NUEVO v2.7
                elif re.search(r'pago\s*mora\s*de\s*contado\s*para\s*tu\s*(cartera|tarjeta)', text):
                    offer_score += 15
                    logging.info("OFERTA PAGO MORA DETECTADA")
                elif re.search(r'pago\s*mora\s*de\s*contado\s*para\s*tu\s*(cartera|tarjeta)\*', text):
                    offer_score += 15
                    logging.info("OFERTA PAGO MORA DE CONTADO DETECTADA")
                elif re.search(r'\*?pago\s*mora\*?\s*de\s*contado\s*para\s*tu\s*(cartera|tarjeta)\*?', text):
                    offer_score += 15
                    logging.info("OFERTA PAGO MORA DE CONTADO CON ASTERISCOS DETECTADA")

                # CONSOLIDACIÓN CON BENEFICIO (Score +15) - EXISTENTE
                elif re.search(r'consolidación\s*con\s*(baja)\s*en\s*cuenta|beneficio', text):
                    offer_score += 15
                    logging.info("OFERTA CONSOLIDACIÓN CON BENEFICIO DETECTADA")

                # AMPLIACIÓN DE PLAZO (Score +15) - EXISTENTE
                elif re.search(r'ampliación\s*de\s*plazo', text):
                    offer_score += 15
                    logging.info("OFERTA AMPLIACIÓN DE PLAZO DETECTADA")

                # CONSOLIDACIÓN Y MEJORA (Score +15) - EXISTENTE
                elif re.search(r'mejora\s*de\s*condiciones', text):
                    offer_score += 15
                    logging.info("OFERTA CONSOLIDACIÓN Y MEJORA DETECTADA")

                # BENEFICIO ESPECÍFICO - AJUSTE CUOTAS VENCIDAS (Score +18) - NUEVO v2.7
                elif re.search(r'gran\s*beneficio\s*para\s*ti.*ajustamos\s*al\s*100%.*cuotas\s*vencidas', text):
                    offer_score += 18
                    logging.info("OFERTA GRAN BENEFICIO AJUSTE CUOTAS DETECTADA")
                elif re.search(r'ajustamos\s*el\s*100%\s*de\s*tus\s*cuotas\s*vencidas.*producto\s*terminado', text):
                    offer_score += 18
                    logging.info("OFERTA AJUSTE 100% CUOTAS VENCIDAS DETECTADA")

                # AYUDA PONERSE AL DÍA (Score +17) - NUEVO v2.7
                elif re.search(r'tenemos\s*un\s*gran\s*beneficio\s*para\s*ti.*pongas\s*al\s*día\s*con\s*tu\s*producto\s*financiero', text):
                    offer_score += 17
                    logging.info("OFERTA AYUDA PONERSE AL DÍA DETECTADA")
                elif re.search(r'ayudamos\s*para\s*que\s*te\s*pongas\s*al\s*día.*producto', text):
                    offer_score += 17
                    logging.info("OFERTA AYUDA PONERSE AL DÍA DETECTADA")
                elif re.search(r'ayudamos\s*con\s*facilidades\s*de\s*pago\s*para\s*que\s*estés\s*al\s*día', text):
                    offer_score += 15
                    logging.info("OFERTA FACILIDADES PAGO AL DÍA DETECTADA")

                # TASA DE INTERÉS ESPECÍFICA (Score +16) - NUEVO v2.7
                elif re.search(r'bajamos\s*tu\s*tasa\s*de\s*interés\s*al\s*0%\s*\(?\.?\d?\.?\)?', text):
                    offer_score += 16
                    logging.info("OFERTA BAJA TASA ESPECÍFICA DETECTADA")
                elif re.search(r'reduciendo\s*la\s*tasa\s*de\s*interés\s*al\s*0%\s*sea', text):
                    offer_score += 16
                    logging.info("OFERTA REDUCCIÓN TASA ESPECÍFICA DETECTADA")

                # BAJA EN CUENTA CUOTAS VENCIDAS (Score +16) - NUEVO v2.7
                elif re.search(r'obtienes\s*una\s*baja\s*en\s*cuenta\s*de\s*tus\s*cuotas\s*vencidas', text):
                    offer_score += 16
                    logging.info("OFERTA BAJA CUENTA CUOTAS VENCIDAS DETECTADA")
                elif re.search(r'ajustamos\s*el\s*100%\s*de\s*los\s*intereses\s*acumulados.*cuotas\s*vencidas', text):
                    offer_score += 16
                    logging.info("OFERTA AJUSTE 100% INTERESES DETECTADA")

                # TRASLADO CAPITAL VENCIDO (Score +15) - NUEVO v2.7
                elif re.search(r'el\s*capital\s*vencido\s*lo\s*trasladaremos\s*a\s*la\s*última\s*cuota', text):
                    offer_score += 15
                    logging.info("OFERTA TRASLADO CAPITAL VENCIDO DETECTADA")

                # SOLUCIÓN PARA ESTAR AL DÍA (Score +17) - NUEVO v2.7
                elif re.search(r'tenemos\s*la\s*solución\s*para\s*que\s*estés\s*al\s*día\s*con\s*tu\s*crédito\s*terminado', text):
                    offer_score += 17
                    logging.info("OFERTA SOLUCIÓN ESTAR AL DÍA DETECTADA")

                # REBAJA INTERESES ACUMULADOS (Score +16) - NUEVO v2.7
                elif re.search(r'rebajamos\s*tus\s*intereses\s*acumulados\s*en\s*tus\s*cuotas\s*vencidas', text):
                    offer_score += 16
                    logging.info("OFERTA REBAJA INTERESES ACUMULADOS DETECTADA")

                # BAJA 100% INTERESES (Score +17) - NUEVO v2.7
                elif re.search(r'realizaremos\s*una\s*baja\s*en\s*cuenta\s*del\s*100%\s*de\s*tus\s*intereses', text):
                    offer_score += 17
                    logging.info("OFERTA BAJA 100% INTERESES DETECTADA")

                # TASA 0% ESPECÍFICA (Score +18) - NUEVO v2.7
                elif re.search(r'bajaremos\s*tu\s*tasa\s*de\s*interés\s*al\s*0%\s*\(?\.?\d?\.?\)?', text):
                    offer_score += 18
                    logging.info("OFERTA TASA 0% ESPECÍFICA DETECTADA")

                # PAGO MORA CONTADO CONDICIONES (Score +16) - NUEVO v2.7
                elif re.search(r'un\s*pago\s*mora\s*de\s*contado\s*con\s*estas\s*condiciones', text):
                    offer_score += 16
                    logging.info("OFERTA PAGO MORA CONTADO CONDICIONES DETECTADA")

                # NO PAGO INMEDIATO (Score +15) - NUEVO v2.7
                elif re.search(r'no\s*necesitas\s*realizar\s*un\s*pago\s*inmediato', text):
                    offer_score += 15
                    logging.info("OFERTA NO PAGO INMEDIATO DETECTADA")

                # TOMAR OFERTA SOLO HOY (Score +15) - NUEVO v2.7
                elif re.search(r'sí\s*quieres\s*tomar\s*esta\s*oferta\s*solo\s*por\s*hoy', text):
                    offer_score += 15
                    logging.info("OFERTA TOMAR SOLO HOY DETECTADA")

                # MANTENER CUOTA Y PLAZO (Score +13) - NUEVO v2.7
                elif re.search(r'mantendremos\s*el\s*valor\s*de\s*la\s*cuota\s*y\s*plazo', text):
                    offer_score += 13
                    logging.info("OFERTA MANTENER CUOTA PLAZO DETECTADA")

                # QUEDAR AL DÍA DATACRÉDITO (Score +14) - NUEVO v2.7
                elif re.search(r'quedaras\s*al\s*día\s*en\s*tu\s*datacrédito', text):
                    offer_score += 14
                    logging.info("OFERTA QUEDAR AL DÍA DATACRÉDITO DETECTADA")

                # PASO 2: FRASES MOTIVACIONALES DEL FLUJO (Score +8-14) - NUEVAS v2.7
                else:
                    motivational_patterns = [
                        (r'deje\s*de\s*preocuparte\s*por\s*tus\s*deudas', 14),
                        (r'libérate\s*de\s*tus\s*deudas\s*más\s*rápido', 14),
                        (r'tenemos\s*una\s*solución\s*que\s*no\s*querrás\s*perder', 13),
                        (r'impulsa\s*tus\s*finanzas\s*personales.*alcanzar\s*metas', 12),
                        (r'tenemos\s*una\s*alternativa\s*para\s*ayudarte\s*ti', 11),
                        (r'queremos\s*impulsar\s*tus\s*finanzas', 10),
                        (r'podemos\s*consolidar\s*productos.*reducción\s*tasa', 12),
                        (r'podemos\s*ayudarte\s*a\s*actualizar', 11),
                        (r'consolidar\s*la\s*deuda\s*de\s*tus\s*productos', 10),
                        (r'reducción\s*\d*%.*tasa\s*de\s*interés', 12),
                        (r'podemos\s*consolidar\s*tus\s*productos', 10),
                        (r'increíble\s*reducción.*tasa\s*de\s*interés', 12),
                        (r'reducción\s*para\s*ti', 10),
                        # NUEVOS PATRONES DEL FLUJO REAL v2.7
                        (r'da\s*un\s*paso\s*hacia\s*la\s*tranquilidad\s*financiera', 12),
                        (r'te\s*damos\s*una\s*solución\s*pensada\s*en\s*ti', 11),
                        (r'no\s*necesitas\s*hacer\s*ningún\s*abono\s*inicial', 10),
                        (r'estos\s*beneficios\s*por\s*ti.*central\s*de\s*riesgo', 9),
                        (r'reflejando\s*responsabilidad\s*financiera', 8),
                        (r'bajamos\s*tus\s*próximas\s*cuotas', 9),
                        (r'solo\s*por\s*hoy,?\s*acepta\s*este\s*beneficio', 12),
                        # NUEVOS DEL FLUJO ADICIONAL v2.7
                        (r'queremos\s*ayudarte\s*a\s*ponerte\s*al\s*día\s*con\s*tu\s*crédito', 11),
                        (r'para\s*que\s*tus\s*próximas\s*cuotas\s*disminuyan', 10),
                        (r'mantendremos\s*el\s*valor\s*de\s*tu\s*crédito', 9),
                        (r'puedes\s*hacer\s*tu\s*pago\s*en\s*los\s*siguientes\s*canales', 8)
                    ]

                    for pattern, score in motivational_patterns:
                        if re.search(pattern, text):
                            offer_score += score
                            logging.info(f"FRASE MOTIVACIONAL DETECTADA: {pattern[:40]}")
                            break  # Solo una frase motivacional por mensaje

                # PASO 3: INDICADORES DE URGENCIA (Score +3-6) - NUEVOS v2.7
                urgency_patterns = [
                    (r'tienes\s*24\s*horas\s*para\s*responder', 6),
                    (r'es\s*por\s*tiempo\s*limitado', 5),
                    (r'válida\s*solo\s*hasta\s*hoy', 6),
                    (r'no\s*la\s*dejes\s*pasar', 4),
                    (r'no\s*dejes\s*pasar', 5),
                    (r'oportunidad.*válida.*hasta.*hoy', 5),
                    (r'esta\s*oportunidad\s*es\s*válida\s*solo\s*hasta\s*hoy', 6)
                ]

                for pattern, score in urgency_patterns:
                    if re.search(pattern, text):
                        offer_score += score
                        logging.info(f"URGENCIA DETECTADA: {pattern[:30]}")

                # PASO 4: ELEMENTOS ESPECÍFICOS DEL FLUJO (Score +2-4) - NUEVOS v2.7
                flow_elements = [
                    (r'\d*%.*producto\d?', 4),
                    (r'buenas\s*noticias.*no\s*requiere\s*pago\s*inicial', 4),
                    (r'aprovecha\s*esta\s*oportunidad', 3),
                    (r'selecciona.*aceptar', 3),
                    (r'términos\s*y\s*condiciones.*https?://', 2),
                    (r'será\s*reportado.*como\s*reestructurada', 2),
                    (r'puede\s*afectar\s*tu\s*historial\s*de\s*crédito', 2),
                    (r'sí\s*te\s*interesa\s*esta\s*alternativa', 3),
                    # NUEVOS ELEMENTOS DEL FLUJO REAL v2.7
                    (r'haz\s*clic\s*en\s*aceptar\s*para\s*aprovechar', 3),
                    (r'para\s*saber\s*más\s*selecciona.*información', 3),
                    (r'producto\s*terminado\s*financiero\s*terminado.*sí\s*de', 3),
                    (r'crédito\s*terminado.*sí\s*de', 3),
                    (r'realiza\s*tu\s*próximo\s*pago\s*antes\s*del', 3),
                    (r'las\s*condiciones\s*de\s*tus\s*producto\s*continúan\s*igual', 2),
                    # NUEVOS DEL FLUJO ADICIONAL v2.7
                    (r'haz\s*clic\s*en.*aplican\s*oferta', 4),
                    (r'términos\s*y\s*condiciones.*https?://bit\.ly', 3),
                    (r'oferta\s*válida\s*hasta\s*el\s*día\s*de', 3),
                    (r'formato\s*sistema\s*nacional\s*de\s*recaudos.*hoy', 2),
                    (r'cuenta\s*000778175.*normalización\s*de\s*cartera', 2),
                    (r'referencia\s*1.*número\s*de\s*cédula', 2),
                    (r'referencia\s*2.*número\s*de\s*plazo', 2),
                    (r'aval\s*pay\s*center.*avalpaycenter\.com', 2),
                    (r'pago\s*de\s*l\$.*antes\s*del\s*\d*\s*de', 3)
                ]

                for pattern, score in flow_elements:
                    if re.search(pattern, text):
                        offer_score += score
                        logging.info(f"ELEMENTO FLUJO DETECTADO: {pattern[:30]}")

                # PASO 5: VARIABLES DEL FLUJO (Score +2) - NUEVAS v2.7
                flow_variables = [
                    r'\[saldo_total\]',
                    r'\[cuota_nueva\]',
                    r'\[tasa_campaña\]',
                    r'\[pago_requerido\]',
                    r'\[descuento_interes\]',
                    r'\[plazo\]',
                    r'\[4_ultimos_digitos\]',
                    r'\[fecha_pago\]'
                ]

                variable_count = 0
                for pattern in flow_variables:
                    if re.search(pattern, text):
                        variable_count += 1

                if variable_count >= 3:
                    offer_score += variable_count * 2
                    logging.info(f"VARIABLES DEL FLUJO: {variable_count}")

                # PASO 6: VALIDACIÓN FINANCIERA MEJORADA v2.7
                if offer_score >= 10:
                    financial_patterns = [
                        r'producto.*\d+',
                        r'saldo.*\$[\d,\.]+',
                        r'cuota.*\$[\d,\.]+',
                        r'tasa.*\d+%.*ea',
                        r'plazo.*\d+.*mes',
                        r'pago.*requerido.*\$[\d,\.]+',
                        r'baja\s*en\s*cuenta.*\$[\d,\.]+',
                        r'reducción.*\d+%',
                        r'descuento.*\$[\d,\.]+',
                        r'\$0.*no\s*requiere\s*pago',
                        r'tasa\s*nueva.*\d+%',
                        r'cuota\s*nueva.*\$[\d,\.]+',
                        # Variables del flujo
                        r'\[saldo_total\]',
                        r'\[cuota_nueva\]',
                        r'\[tasa_campaña\]',
                        # NUEVOS INDICADORES DEL FLUJO REAL v2.7
                        r'producto\s*(terminado|financiero\s*terminado)\s*en\s*\d+',
                        r'crédito\s*terminado\s*en\s*\d+',
                        r'tasa\s*de\s*interés\s*al\s*0%\s*\(?\.?\d?\.?\)?',
                        r'100%\s*cuotas\s*vencidas',
                        r'100%\s*intereses\s*acumulados',
                        r'no\s*necesitas\s*hacer\s*ningún\s*abono\s*inicial',
                        # NUEVOS DEL FLUJO ADICIONAL v2.7
                        r'pago\s*de\s*l\$\s*de\s*antes\s*del\s*\d+\s*de',
                        r'reduciendo\s*la\s*tasa\s*de\s*interés\s*al\s*0%\s*\(?\.?\d?\.?\)?',
                        r'bajaremos\s*tu\s*tasa\s*de\s*interés\s*al\s*0%\s*\(?\.?\d?\.?\)?.*tus\s*intereses',
                        r'intereses\s*acumulados\s*en\s*tus\s*cuotas\s*vencidas',
                        r'capital\s*vencido\s*lo\s*trasladaremos\s*a\s*la\s*última\s*cuota',
                        r'valor\s*de\s*la\s*cuota\s*y\s*plazo',
                        r'cuenta\s*000778175',
                        r'sistema\s*nacional\s*de\s*recaudos',
                        r'datacrédito'
                    ]

                    financial_count = 0
                    for pattern in financial_patterns:
                        if re.search(pattern, text):
                            financial_count += 1

                    if financial_count >= 2:   # Umbral reducido v2.7
                        offer_score += financial_count * 2
                        logging.info(f"Oferta confirmada con {financial_count} indicadores financieros")
                    else:
                        offer_score = max(3, offer_score // 2)   # Penalización menor v2.7
                        logging.info("Score reducido por pocos indicadores financieros")

                # FILTRAR FALSOS POSITIVOS
                false_positive_patterns = [
                    r'tratamiento.*datos.*personales',
                    r'política.*tratamiento.*datos',
                    r'autorización.*datos',
                    r'términos.*condiciones.*generales',
                    r'tipo.*documento',
                    r'número.*identificación',
                    r'información.*correcta',
                    r'selecciona.*opción'
                ]

                is_false_positive = False
                for pattern in false_positive_patterns:
                    if re.search(pattern, text):
                        is_false_positive = True
                        break

                if is_false_positive:
                    offer_score = 0
                    logging.info("Mensaje filtrado como falso positivo")
                    continue

                # UMBRAL PARA CONSIDERAR COMO OFERTA v2.7 (Reducido a 5)
                threshold = 5

                if offer_score >= threshold:
                    offer_positions.append({
                        'position': i,
                        'score': offer_score,
                        'message': text[:500]
                    })
                    logging.info(f"OFERTA CONFIRMADA v2.7: posición {i}, score {offer_score}")

        if offer_positions:
            best_offer = max(offer_positions, key=lambda x: x['score'])
            logging.info(f"MEJOR OFERTA v2.7: score {best_offer['score']} en posición {best_offer['position']}")
            return best_offer['position'], "oferta"

        logging.warning("No se detectó ninguna oferta financiera v2.7")
        return None, None

    def analyze_responses_after_offer(self, messages, offer_position, offer_type=None):
        """Analiza respuestas después de la oferta - v2.7"""
        if offer_position is None:
            return 0, False, "No se detectó oferta financiera real"

        # DETECTAR CONFIRMACIÓN DEL BOT v2.7
        for i, msg in enumerate(messages):
            if i > offer_position and msg['remitente'] == 'Bot':
                bot_text = str(msg['mensaje']).lower()
                # Patrón clave: "En los próximos días aplicaremos tu solicitud"
                if re.search(r'en\s*los\s*próximos\s*días\s*aplicaremos\s*tu\s*solicitud', bot_text):
                    logging.info("CONFIRMACIÓN DEL BOT DETECTADA v2.7")
                    return 100, True, "Confirmación automática: Bot confirmó aplicación de oferta"
                # Patrón alternativo: ¡Perfecto! + algo sobre aplicar
                elif re.search(r'perfecto.*aplicaremos', bot_text):
                    logging.info("CONFIRMACIÓN DEL BOT DETECTADA: Perfecto + aplicaremos")
                    return 98, True, "Confirmación automática: Bot confirmó con Perfecto"
                # NUEVO v2.7: Patrón específico del flujo real
                elif re.search(r'¡perfecto!.*en\s*los\s*próximos\s*días', bot_text):
                    logging.info("CONFIRMACIÓN DEL BOT EXACTA DETECTADA v2.7")
                    return 100, True, "Confirmación automática: ¡Perfecto! en los próximos días"

        # Obtener solo mensajes del cliente después de la oferta
        client_responses_after_offer = []
        for i, msg in enumerate(messages):
            if i > offer_position and msg['remitente'] == 'Usuario':
                client_responses_after_offer.append(msg)

        if not client_responses_after_offer:
            return 0, False, "Cliente no respondió después de la oferta"

        best_score = 0
        best_message = ""
        final_decision = "NO"
        final_reason = ""

        for msg in client_responses_after_offer:
            score, is_acceptance, reason = self.analyze_message_contextual(msg['mensaje'])

            if abs(score) > abs(best_score):
                best_score = score
                best_message = msg['mensaje']
                final_reason = reason
                final_decision = "SÍ" if is_acceptance and score > 70 else "NO"

        return best_score, final_decision == "SÍ", f"{final_reason}"

    def analyze_message_contextual(self, message):
        """Análisis contextual de mensaje individual - v2.7"""
        if pd.isna(message) or str(message).strip() == '':
            return 0, False, "Mensaje vacío"

        text = str(message).lower().strip()
        acceptance_score = 0
        is_acceptance = False
        reason = ""

        # Verificar patrones de aceptación v2.7
        max_acceptance = 0
        for pattern, confidence in self.patrones_aceptacion_oferta:
            if re.search(pattern, text, re.IGNORECASE):
                if confidence > max_acceptance:
                    max_acceptance = confidence
                    acceptance_score = confidence
                    is_acceptance = True
                    reason = f"Aceptación v2.7: '{pattern}' (confianza: {confidence})"

        # Verificar patrones de rechazo
        max_rejection = 0
        for pattern, confidence in self.patrones_rechazo:
            if re.search(pattern, text, re.IGNORECASE):
                if abs(confidence) > max_rejection:
                    max_rejection = abs(confidence)
                    acceptance_score = confidence
                    is_acceptance = False
                    reason = f"Rechazo v2.7: '{pattern}' (confianza: {abs(confidence)})"

        # Análisis de sentimiento adicional
        try:
            sentiments = self.analyze_sentiment_advanced(text)
            if sentiments:
                avg_sentiment = sum(sentiments.values()) / len(sentiments)
                sentiment_boost = int(avg_sentiment * 15)
                acceptance_score += sentiment_boost

                if sentiment_boost != 0:
                    reason += f" | Sentimiento: {avg_sentiment:.2f} (boost: {sentiment_boost})"
        except:
            pass

        return acceptance_score, is_acceptance, reason

    def analyze_sentiment_advanced(self, text):
        """Análisis de sentimiento avanzado - v2.7"""
        sentiments = {}

        # NOTA: las listas de palabras continúan fuera del borde de la pantalla en el video
        palabras_positivas = ['bueno', 'excelente', 'perfecto', 'genial', 'bien', 'acepto', 'me gusta', 'interesa']
        palabras_negativas = ['no', 'malo', 'terrible', 'rechazo', 'no me gusta', 'no interesa', 'después', 'pero']

        text_lower = text.lower()
        score_pos = sum(2 if palabra in text_lower else 0 for palabra in palabras_positivas)
        score_neg = sum(2 if palabra in text_lower else 0 for palabra in palabras_negativas)

        if score_pos > score_neg:
            sentiments['basic'] = min(0.8, score_pos * 0.15)
        elif score_neg > score_pos:
            sentiments['basic'] = max(-0.8, -score_neg * 0.15)
        else:
            sentiments['basic'] = 0

        # TextBlob
        if TEXTBLOB_AVAILABLE:
            try:
                blob = TextBlob(text)
                sentiments['textblob'] = blob.sentiment.polarity
            except:
                sentiments['textblob'] = 0

        # BERT
        if TRANSFORMERS_AVAILABLE:
            try:
                result = sentiment_pipeline(text[:512])
                score_map = {'1 star': -1, '2 stars': -0.5, '3 stars': 0, '4 stars': 0.5, '5 stars': 1}
                total_score = 0
                for item in result:
                    label = item['label']
                    score = item['score']
                    if label in score_map:
                        total_score += score_map[label] * score
                sentiments['bert'] = total_score
            except:
                sentiments['bert'] = 0

        return sentiments

    def create_conversation_visual(self, messages, conversation_id=None, offer_type=None, numero_celular=None):
        """Crea conversación visual estilo guión teatral - v2.7"""
        script_lines = []

        script_lines.append("=== 💬 CONVERSACIÓN COMPLETA v2.7 ===")
        script_lines.append(f"📊 Inicio: {messages[0]['fecha_envio'] if messages else 'N/A'}")
        script_lines.append(f"📊 Total mensajes: {len(messages)}")
        if conversation_id:
            script_lines.append(f"🆔 ID Conversación: {conversation_id}")
        script_lines.append("")
        if numero_celular:
            script_lines.append(f"📱 Número Celular: {numero_celular}")
        script_lines.append("")
        script_lines.append("=== 🎬 DESARROLLO DE LA CONVERSACIÓN ===")

        offer_position, detected_type = self.detect_real_offer_position(messages)

        for i, msg in enumerate(messages):
            remitente = "🤖 BOT" if msg['remitente'] == 'Bot' else "👤 CLIENTE"
            icono = "🤖" if msg['remitente'] == 'Bot' else "👤"
            mensaje = str(msg['mensaje'])[:800]

            if offer_position is not None and (i - 1) == offer_position:
                # marca OFERTAS REALES detectadas v2.7
                script_lines.append(f"{icono} {remitente}: {mensaje}  ⭐ [OFERTA FINANCIERA v2.7]")
            else:
                # Verificar si es la pregunta sobre condiciones
                is_question_pattern = r'¿estás.*de.*acuerdo.*con.*las.*nuevas.*condiciones.*de.*tu.*producto'
                is_question_about_offer = re.search(is_question_pattern, mensaje.lower())

                # Verificar si es una oferta específica pero no detectada en la posición principal
                specific_offer_patterns = [
                    r'novación\s*para\s*tu',
                    r'pago\s*mora',
                    r'pago\s*mora\s*de\s*contado\s*para\s*tu\s*(cartera|tarjeta)',
                    r'pago\s*mora\s*de\s*contado\s*para\s*tu\s*(cartera|tarjeta)\*',
                    r'consolidación',
                    r'ampliación\s*de\s*plazo',
                    r'cancelación\s*total',
                    r'tasa\s*0%.*cero\s*por\s*ciento',
                    r'podrás\s*escoger\s*un\s*nuevo\s*plazo\s*para\s*pagar\s*tu\s*tarjeta',
                    r'prórroga.*campaña.*especial',
                    r'actualizar\s*tu\s*tarjeta\s*de\s*crédito',
                    # NUEVOS PATRONES DEL FLUJO REAL v2.7
                    r'tenemos\s*un\s*gran\s*beneficio\s*para\s*ti.*ajustamos.*cuotas\s*vencidas',
                    r'ajustamos\s*el\s*100%\s*de\s*tus\s*cuotas\s*vencidas',
                    r'te\s*ayudamos\s*para\s*que\s*te\s*pongas\s*al\s*día.*producto\s*financiero',
                    r'te\s*ayudamos\s*con\s*facilidades\s*de\s*pago.*estés\s*al\s*día',
                    r'bajamos\s*tu\s*tasa\s*de\s*interés\s*al\s*0%',
                    r'obtienes\s*una\s*baja\s*en\s*cuenta\s*de\s*tus\s*cuotas\s*vencidas',
                    r'el\s*capital\s*vencido\s*lo\s*trasladaremos\s*a\s*la\s*última\s*cuota',
                    # NUEVOS DEL FLUJO ADICIONAL v2.7
                    r'tenemos\s*la\s*solución\s*para\s*que\s*estés\s*al\s*día.*crédito.*terminado',
                    r'rebajamos\s*tus\s*intereses\s*acumulados.*cuotas\s*vencidas',
                    r'realizaremos\s*una\s*baja\s*en\s*cuenta\s*del\s*100%.*intereses',
                    r'bajaremos\s*tu\s*tasa\s*de\s*interés\s*al\s*0%\s*\(?\.?\d?\.?\)?',
                    r'un\s*pago\s*mora\s*de\s*contado\s*con\s*estas\s*condiciones',
                    r'no\s*necesitas\s*realizar\s*un\s*pago\s*inmediato',
                    r'si\s*quieres\s*tomar\s*esta\s*oferta\s*solo\s*por\s*hoy',
                    r'mantendremos\s*el\s*valor\s*de\s*la\s*cuota\s*y\s*plazo',
                    r'quedaras\s*al\s*día\s*en\s*tu\s*datacrédito'
                ]

                is_specific_offer = False
                for pattern in specific_offer_patterns:
                    if re.search(pattern, mensaje.lower()):
                        is_specific_offer = True
                        break

                if is_question_about_offer:
                    script_lines.append(f"{icono} [{i:02d}]: {mensaje}  📋 [PREGUNTA SOBRE OFERTA]")
                elif is_specific_offer:
                    # Si detecta una oferta específica, verificar indicadores financieros
                    financial_patterns = [
                        r'producto.*\d+',
                        r'saldo.*\$[\d,\.]+',
                        r'cuota.*\$[\d,\.]+',
                        r'tasa.*\d+%',
                        r'plazo.*\d+.*mes',
                        r'pago.*requerido.*\$[\d,\.]+',
                        r'beneficio.*\$[\d,\.]+',
                        r'\[saldo_total\]',
                        r'\[cuota_nueva\]'
                    ]

                    financial_count = 0
                    for pattern in financial_patterns:
                        if re.search(pattern, mensaje.lower()):
                            financial_count += 1

                    if financial_count >= 2:   # Reducido en v2.7
                        script_lines.append(f"{icono} [{i:02d}]: {mensaje}  ⭐ [OFERTA FINANCIERA v2.7]")
                    else:
                        script_lines.append(f"{icono} [{i:02d}]: {mensaje}  💲 [INFORMACIÓN FINANCIERA]")
                elif any(p in mensaje.lower() for p in ['$', '%', 'cuota', 'tasa', 'saldo']):
                    is_false_positive = False
                    for pattern in self.patrones_no_oferta:
                        if re.search(pattern, mensaje.lower()):
                            is_false_positive = True
                            break

                    if is_false_positive:
                        script_lines.append(f"{icono} [{i:02d}]: {mensaje}  ⚠️ [FALSO POSITIVO FILTRADO]")
                    else:
                        script_lines.append(f"{icono} [{i:02d}]: {mensaje}  💲 [INFORMACIÓN FINANCIERA]")
                else:
                    if offer_position is not None and (i - 1) >= offer_position:
                        # Respuestas después de oferta v2.7
                        response_patterns = [
                            'sí, estoy de acuerdo', 'si, estoy de acuerdo', 'acepto', 'aceptar',
                            'me interesa', 'de acuerdo', 'perfecto', 'aplicar oferta', 'confirmo',
                            'ok', 'okay'   # v2.7: Agregar 'ok' como aceptación
                        ]
                        response_numbers = ['24', '36', '48', '60', '72']   # v2.7: Números como aceptación
                        rejection_patterns = ['no', 'después', 'pensarlo', 'tal vez']

                        # v2.7: Detectar respuestas de elección de plazo (ej: "24 meses" o solo "24")
                        is_plazo_response = re.search(r'\b(\d{1,2}\s*meses?)\b', mensaje.lower()) or mensaje.lower() in response_numbers

                        if any(p in mensaje.lower() for p in response_patterns) or is_plazo_response:
                            script_lines.append(f"{icono} [{i:02d}]: {mensaje}  ✅ [RESPUESTA A OFERTA v2.7]")
                        elif any(p in mensaje.lower() for p in rejection_patterns):
                            script_lines.append(f"{icono} [{i:02d}]: {mensaje}  ❌ [RECHAZO A OFERTA v2.7]")
                        else:
                            script_lines.append(f"{icono} [{i:02d}]: {mensaje}")
                    else:
                        # Respuestas antes de la oferta
                        if any(p in mensaje.lower() for p in ['sí', 'acepto']) and offer_position is not None:
                            script_lines.append(f"{icono} [{i:02d}]: {mensaje}  [ACEPTACIÓN PREVIA - NO FINANCIERA]")
                        else:
                            script_lines.append(f"{icono} [{i:02d}]: {mensaje}")

        script_lines.append("")
        script_lines.append("=== 🎯 FIN DE CONVERSACIÓN v2.7 ===")

        return "\n".join(script_lines)

    def process_conversation_contextual(self, conversation_data, conversation_id=None):
        """Procesamiento contextual súper inteligente v2.7"""
        try:
            messages = []
            for _, row in conversation_data.iterrows():
                # Manejo de remitente vacío
                remitente_raw = str(row.iloc[5]).strip() if len(row) > 5 else ''
                if remitente_raw == '' or remitente_raw.lower() == 'nan' or pd.isna(row.iloc[5]):
                    remitente = 'Bot'
                else:
                    remitente = remitente_raw

                messages.append({
                    'fecha_envio': row.iloc[1] if len(row) > 1 else '',
                    'fecha_respuesta': row.iloc[12] if len(row) > 12 else '',
                    'remitente': remitente,
                    'mensaje': str(row.iloc[11]).strip() if len(row) > 11 else ''
                })

            # Capturar campos adicionales incluyendo número de celular
            try:
                proveedor = str(conversation_data.iloc[0, 17]) if len(conversation_data.iloc[0]) > 17 else 'N/A'
            except:
                proveedor = 'N/A'

            try:
                fecha_reporte = str(conversation_data.iloc[0, 18]) if len(conversation_data.iloc[0]) > 18 else 'N/A'
            except:
                fecha_reporte = 'N/A'

            # NUEVO v2.7: Capturar número de celular de la columna 8
            try:
                numero_celular = str(conversation_data.iloc[0, 7]).strip() if len(conversation_data.iloc[0]) > 7 else 'N/A'
                # Limpiar el número si está vacío o es NaN
                if numero_celular.lower() == 'nan' or pd.isna(conversation_data.iloc[0, 7]):
                    numero_celular = 'N/A'
            except:
                numero_celular = 'N/A'

            # Detectar oferta v2.7
            offer_position, offer_type = self.detect_real_offer_position(messages)

            # Filtrar mensajes del cliente
            client_messages = [msg for msg in messages if msg['remitente'] == 'Usuario']

            if not client_messages:
                return {
                    'acepto_oferta': 'SIN RESPUESTA CLIENTE',
                    'confianza': 0,
                    'mensaje_clave': 'No hay mensajes del cliente',
                    'conversacion_completa': self.create_conversation_visual(messages, conversation_id, offer_type, numero_celular),
                    'fecha_inicio': str(messages[0]['fecha_envio']).split()[0] if messages else '',
                    'fecha_ultima_respuesta': '',
                    'total_mensajes': len(messages),
                    'sentimiento_promedio': 0,
                    'razon_decision': 'Sin respuesta del cliente',
                    'oferta_detectada_en_posicion': offer_position if offer_position is not None else 'No detectada',
                    'proveedor': proveedor,
                    'fecha_reporte': fecha_reporte,
                    'numero_celular': numero_celular
                }

            if offer_position is None:
                return {
                    'acepto_oferta': 'SIN OFERTA FINANCIERA',
                    'confianza': 0,
                    'mensaje_clave': 'No se detectó oferta financiera real',
                    'conversacion_completa': self.create_conversation_visual(messages, conversation_id, offer_type, numero_celular),
                    'fecha_inicio': str(messages[0]['fecha_envio']).split()[0] if messages else '',
                    'fecha_ultima_respuesta': str(client_messages[-1]['fecha_respuesta']).split()[0] if client_messages else '',
                    'total_mensajes': len(messages),
                    'sentimiento_promedio': 0,
                    'razon_decision': 'No se encontró oferta financiera real',
                    'oferta_detectada_en_posicion': 'No detectada',
                    'proveedor': proveedor,
                    'fecha_reporte': fecha_reporte,
                    'numero_celular': numero_celular
                }

            # Analizar respuestas después de la oferta v2.7
            best_score, is_acceptance, reason = self.analyze_responses_after_offer(messages, offer_position, offer_type)

            # Calcular sentimiento promedio
            post_offer_sentiments = []
            for i, msg in enumerate(messages):
                if i > offer_position and msg['remitente'] == 'Usuario':
                    try:
                        sentiment_data = self.analyze_sentiment_advanced(msg['mensaje'])
                        if sentiment_data:
                            post_offer_sentiments.extend(sentiment_data.values())
                    except:
                        pass

            avg_sentiment = sum(post_offer_sentiments) / len(post_offer_sentiments) if post_offer_sentiments else 0

            # Determinar decisión final v2.7
            final_decision = "SÍ" if is_acceptance and best_score > 70 else "NO"

            return {
                'acepto_oferta': final_decision,
                'confianza': abs(best_score),
                'mensaje_clave': reason.split(' | Respuesta: ')[-1] if ' | Respuesta: ' in reason else reason,
                'conversacion_completa': self.create_conversation_visual(messages, conversation_id, offer_type, numero_celular),
                'fecha_inicio': str(messages[0]['fecha_envio']).split()[0] if messages else '',
                'fecha_ultima_respuesta': str(client_messages[-1]['fecha_respuesta']).split()[0] if client_messages else '',
                'total_mensajes': len(messages),
                'sentimiento_promedio': round(avg_sentiment, 3),
                'razon_decision': reason,
                'oferta_detectada_en_posicion': offer_position + 1,
                'proveedor': proveedor,
                'fecha_reporte': fecha_reporte,
                'numero_celular': numero_celular
            }

        except Exception as e:
            error_msg = f"Error procesando conversación v2.7: {str(e)}"
            logging.error(error_msg)
            return {
                'acepto_oferta': 'ERROR',
                'confianza': 0,
                'mensaje_clave': error_msg,
                'conversacion_completa': 'Error en procesamiento v2.7',
                'fecha_inicio': '',
                'fecha_ultima_respuesta': '',
                'total_mensajes': 0,
                'sentimiento_promedio': 0,
                'razon_decision': error_msg,
                'oferta_detectada_en_posicion': 'Error',
                'proveedor': 'N/A',
                'fecha_reporte': 'N/A',
                'numero_celular': 'N/A'
            }

    def extraer_campos(self, texto, cedula=None):
        if pd.isna(texto):
            return []

        texto_completo = str(texto)

        # ============= TOMAR SESIÓN CON ACEPTACIÓN (CORREGIDO) =============
        partes_sesion = re.split(
            r'(?i)(?=🤖\s*BOT\s*\[\d+\][^\n]*se han agrupado tus productos en mora)',
            texto_completo
        )

        sesiones_validas = []

        for parte in partes_sesion:
            if re.search(
                r'👤\s*CLIENTE\s*\[\d+\]\s*:\s*(?:si,?\s*estoy\s*de\s*acuerdo|si\s*acepto|acepto).*👤\s*\[RESPUESTA',
                parte,
                re.IGNORECASE
            ):
                sesiones_validas.append(parte)

        if sesiones_validas:
            texto_completo = sesiones_validas[-1]   # 🔑 clave: última sesión con aceptación real
        else:
            texto_completo = partes_sesion[-1]

        # ============= DIVIDIR EN FRAGMENTOS DE BOT Y ASESOR =============
        fragmentos = re.split(r'(?=🤖\s*BOT\s*\[\d+\]|👤\s*CLIENTE\s*\[\d+\])', texto_completo)
        fragmentos = [f.strip() for f in fragmentos if f.strip()]

        if not fragmentos:
            fragmentos = [texto_completo]

        resultados = []
        novacion_pendiente = None
        ofertas_usadas = set()

        for i, fragmento in enumerate(fragmentos):
            t = fragmento.lower()

            # ============= DETECTAR SI ES FRAGMENTO DE ASESOR =============
            # Los asesores usan frases de formalización con datos financieros
            es_asesor = bool(re.search(
                r'para\s+formalizar\s+la\s+gesti[oó]n\s+de\s+recuperaci[oó]n|'
                r'te\s+confirmo\s+que\s+la\s+alternativa\s+a\s+aplicar\s+es|'
                r'solicitud\s+de\s+(?:ampliaci[oó]n|consolidaci[oó]n|novaci[oó]n)\s+(?:de\s+plazo\s+)?para\s+(?:el\s+)?',
                t, re.IGNORECASE
            ))

            # Si es fragmento de CLIENTE pero no de asesor, saltar
            if fragmento.startswith('👤') and not es_asesor:
                continue

            tipo = ""

            # ============= TIPO NEGOCIACION =============
            if "cancelación total de tu cartera" in t or "cancelacion total de tu cartera" in t:
                tipo = "Cancelación total de tu CARTERA"
            elif "consolidación con baja en cuenta de intereses para tu tarjeta de credito" in t:
                tipo = "Consolidación con Baja en Cuenta de Intereses para tu TARJETA DE CREDITO"

            elif "acuerdos de pago" in t:
                tipo = "Acuerdos de pago"

            elif "ampliación de plazo para tu cartera" in t or "ampliacion de plazo para tu cartera" in t:
                tipo = "Ampliación de Plazo para tu CARTERA"
            elif re.search(r'ampliaci[oó]n\s+de\s+plaz[oa]s?', t):
                tipo = "Ampliación de Plazo para tu CARTERA"

            elif "prórroga - campaña especial para tu cartera" in t or "prorroga - campaña especial para tu cartera" in t:
                tipo = "Prorroga - Campaña Especial para tu CARTERA"

            elif "novación para tu tarjeta de credito" in t or "novacion para tu tarjeta de credito" in t:
                tipo = "Novación para tu TARJETA DE CREDITO"

            elif "consolidación y mejora de condiciones para tu cartera" in t or "consolidacion y mejora de condiciones para tu cartera" in t:
                tipo = "Consolidación y Mejora de Condiciones para tu CARTERA"
            elif re.search(r'consolidaci[oó]n\s+(?:de\s+productos|para\s+(?:tus\s+productos|tu))', t):
                tipo = "Consolidación con Baja en Cuenta de Intereses para tu TARJETA DE CREDITO"

            elif re.search(r'pago\s+mora\s+de\s+contado', t):
                tipo = "Pago Mora"
            elif re.search(r'podemos consolidar la deuda de tus productos', t):
                tipo = "Consolidación y Mejora de Condiciones para tu CARTERA"
            elif re.search(r'consolidar.*productos.*reducción.*tasa', t):
                tipo = "Consolidación y Mejora de Condiciones para tu CARTERA"
            elif re.search(r'actualizar.*tarjeta.*de.*cr[eé]dito', t):
                tipo = "Novación para tu TARJETA DE CREDITO"
            elif re.search(r'podrás escoger un nuevo plazo para pagar tu tarjeta', t):
                tipo = "Novación para tu TARJETA DE CREDITO"

            # ============= OBLIGACIONES =============
            # NOTA: regex de esta sección parcialmente ilegibles en el video; aproximadas.
            obligaciones = []

            match_prod = re.search(r'productos[^\(]*\((\([^\)]*\)|[^\)]*)\)', t)
            if match_prod:
                obligaciones.extend(re.findall(r'\d{3,4}', match_prod.group(1)))

            match_cons = re.search(r'consolidaci[óo]n para (?:tus?\s+)?productos?\s+([\d\s\-&y]+)', t)
            if match_cons:
                obligaciones.extend(re.findall(r'\d{3,4}', match_cons.group(1)))

            match_esp = re.search(r'especial\s*:\s*([^\n]*)', t)
            if match_esp:
                obligaciones.extend(re.findall(r'\d{3,4}', match_esp.group(1)))

            # formato asesor: "producto terminado en [3892]" o "crédito terminado en 3892"
            match_terminado = re.search(r'(?:producto|cr[eé]dito|tarjeta)\s+terminado\s+en\s+\[?(\d{3,4})\]?', t)
            if match_terminado:
                obligaciones.append(match_terminado.group(1))

            if not obligaciones:
                match_producto = re.search(r'producto\s*[:\*\[]+\s*(\d{3,4})', t)
                if match_producto:
                    obligaciones.append(match_producto.group(1))

            if not obligaciones:
                match_prod_ast = re.search(r'productos\s*\*?\s*((?:\)?)\s*\d*)', t)
                if match_prod_ast:
                    obligaciones.extend(re.findall(r'\d{3,4}', match_prod_ast.group(1)))

            obligaciones = list(dict.fromkeys(obligaciones))
            if not obligaciones:
                obligaciones = [""]

            # ============= CEDULA =============
            consumidor_id = []

            match_prod = re.search(r'Cédula Ciudadanía[^\(]*\((\([^\)]*\)|[^\)]*)\)', t)
            if match_prod:
                consumidor_id.extend(re.findall(r'\d{3,10}', match_prod.group(1)))

            match_cons = re.search(r'C[eé]dula Ciudadan[ií]a[^\)]*', t)
            if match_cons:
                consumidor_id.extend(re.findall(r'\d{3,10}', match_cons.group(0)))

            match_esp = re.search(r'Número:\s*\*?(\d+)\*?', t)
            if match_esp:
                consumidor_id.extend(re.findall(r'\d{3,10}', match_esp.group(1)))

            # formato asesor: "producto terminado en [3892]" o "crédito terminado en 3892"
            match_terminado = re.search(r'Número:\s*\*?(\d+)\*?', t)
            if match_terminado:
                consumidor_id.append(match_terminado.group(1))

            if not consumidor_id:
                match_producto = re.search(r'Número:\s*\*?(\d+)\*?', t)
                if match_producto:
                    consumidor_id.append(match_producto.group(1))

            if not consumidor_id:
                match_prod_ast = re.search(r'Número:\s*\*?(\d+)\*?', t)
                if match_prod_ast:
                    consumidor_id.extend(re.findall(r'\d{3,4}', match_prod_ast.group(1)))

            consumidor_id = list(dict.fromkeys(consumidor_id))
            if not consumidor_id:
                consumidor_id = [""]

            # ============= TASA =============
            tasa_match = re.search(
                r'tasa\s+(?:actual|nueva|ponderada)\s*[:\*]+\s*\*?\s*(\d+(?:\.\d+)?)\s*%',
                t, re.IGNORECASE
            )
            if not tasa_match:
                tasa_match = re.search(
                    r'tasa\s+del\s+(\d+(?:\.\d+)?)\s*%',
                    t, re.IGNORECASE
                )
            if not tasa_match:
                tasa_match = re.search(
                    r'reducci[oó]n\s+del\s+\*?(\d+(?:\.\d+)?)\s*%\*?',
                    t, re.IGNORECASE
                )
            if not tasa_match:
                tasa_match = re.search(
                    r'tasa\s+de\s+inter[eé]s\s+(?:al\s+|de\s+)?\*?(\d+(?:\.\d+)?)\s*%\*?',
                    t, re.IGNORECASE
                )

            tasa = f"{tasa_match.group(1)}%" if tasa_match else ""

            # ============= PLAZO =============
            # Buscar el ÚLTIMO plazo elegido por el cliente con etiqueta v2.7
            plazo_match = None
            for frag_cercano in fragmentos[:i + 1]:
                m = re.search(
                    r'👤\s*CLIENTE\s*\[\s*(\d+)\s*\]\s*:\s*(\d+)\s*meses?\s*✅\s*\[RESPUESTA\s*A\s*O',
                    frag_cercano, re.IGNORECASE
                )
                if m:
                    plazo_match = m   # sobreescribe siempre → se queda con el último

            # Fallbacks si no se encontró el patrón con etiqueta
            if not plazo_match:
                plazo_match = re.search(
                    r'plazo\s+(?:estimado|nuevo)?\s*:?\s*\*?\s*(\d+)\s*meses?',
                    t, re.IGNORECASE
                )

            plazo = f"{plazo_match.group(1)} meses" if plazo_match else ""

            # ============= FECHA DE PAGO =============
            fecha_match = re.search(
                r'\*?\s*fecha\s*(?:de|del|l[ií]mite)?\s*(?:de\s+)?pago\s*(?:requerid[oa])?\s*\*?\s*:?\s*[^0-9A-Z]*([0-3]?\d[A-Z]{3}\d{4})',
                fragmento, re.IGNORECASE
            )
            if not fecha_match:
                fecha_match = re.search(
                    r'(?:antes\s+del|v[aá]lida)?\s+hasta\s+(?:el\s+)?([0-3]?\d[A-Z]{3}\d{4})',
                    fragmento, re.IGNORECASE
                )
            if not fecha_match:
                fecha_match = re.search(
                    r'\*?\s*fecha\s*(?:de|del|l[ií]mite)?\s*(?:de\s+)?pago\s*(?:requerid[oa])?\s*\*?\s*:?\s*(\d{1,2}-[A-Za-z]{3}-\d{2,4})',
                    fragmento, re.IGNORECASE
                )
            if not fecha_match:
                fecha_match = re.search(
                    r'(?:pago|fecha|plazo|requerid[oa]|l[ií]mite)[^0-9]{0,30}(\d{1,2}-[A-Za-z]{3}-\d{2,4})',
                    fragmento, re.IGNORECASE
                )
            if not fecha_match:
                fecha_match = re.search(
                    r'(?:pago|fecha|plazo|requerid[oa]|l[ií]mite|más\s+tardar)[^0-9]{0,30}\[?(\d{1,2}/\d{2}/\d{4})\]?',
                    fragmento, re.IGNORECASE
                )
            if not fecha_match:
                fecha_match = re.search(
                    r'(?:pago|fecha|plazo|requerid[oa]|l[ií]mite|más\s+tardar)[^0-9]{0,40}(\d{1,2}\s+de\s+[A-Za-zéíóúñ]+(?:\s+de\s+\d{4}))',
                    fragmento, re.IGNORECASE
                )

            fecha_pago = fecha_match.group(1) if fecha_match else ""

            # ============= CUOTA =============
            # NOTA: este bloque quedó con reflejo/borroso en el video; regex aproximadas.
            # corregido: cuota viene SOLO de "Cuota nueva", NO de "Pago Requerido"
            cuota_match = re.search(
                r'cuota\s+nueva\s*[:\*]?\s*\$?\s*([\d\.]+(?:,\d{2,3})?)',
                t, re.IGNORECASE
            )
            if not cuota_match:
                cuota_match = re.search(
                    r'cuota\s+(?:aproximada|mensual|proyectada)\s*(?:ser[áa])?\s*(?:de\s+)?(?:aproximadamente\s+)?\$?\s*([\d\.]+(?:,\d{2,3})?)',
                    t, re.IGNORECASE
                )
            if not cuota_match:
                cuota_match = re.search(
                    r'cuota\s*(?:de\s+)?\$?\s*([\d\.]+(?:,\d{2,3})?)',
                    t, re.IGNORECASE
                )

            cuota = f"${cuota_match.group(1)}" if cuota_match else ""

            # CK: Pago mínimo actual (solo si no se encontró cuota)
            cuota_min_match = re.search(r'cuota\s+m[ií]nima\s+actual.*?\$?\s*([\d\.]+(?:,\d{2,3})?)', t, re.IGNORECASE)
            if not cuota_min_match:
                cuota_min_match = re.search(r'pago\s+m[ií]nimo\s+actual.*?\$?\s*([\d\.]+(?:,\d{2,3})?)', t, re.IGNORECASE)
            # también tenías un bug aquí, faltaba el (1)
            cuota_minima = f"${cuota_min_match.group(1)}" if cuota_min_match else ""

            # ============= ABONO =============
            # corregido: abono viene de "Pago Requerido", separado de cuota
            abono_match = re.search(
                r'pago\s+requerido\s*\*?:?\*?\s*\$?\s*([\d\.]+(?:,\d{2})?)',
                t, re.IGNORECASE
            )
            if not abono_match:
                abono_match = re.search(
                    r'abono\s+(?:inicial\s+)?requerido\s*:?\s*\$?\s*([\d\.]+(?:,\d{2})?)',
                    t, re.IGNORECASE
                )

            abono = abono_match.group(1) if abono_match else ""

            # ============= MENSAJE OFERTA =============
            mensaje_oferta = ""

            # Prioridad 1: fragmento actual (sin cambios)
            if re.search(r'⭐\s*\[RESPUESTA\s*A\s*OFERTA\s*v2\.7\]', fragmento) and (i not in ofertas_usadas):
                mensaje_oferta = fragmento.strip()
                ofertas_usadas.add(i)

            # Prioridad 2: buscar hacia atrás solo fragmentos NO usados
            if not mensaje_oferta:
                for j, frag in enumerate(fragmentos[:i + 1]):
                    if j in ofertas_usadas:
                        continue   # ← esta oferta ya fue tomada por otra negociación
                    if re.search(r'⭐\s*\[RESPUESTA\s*A\s*OFERTA\s*v2\.7\]', frag) and re.search(
                        r'para\s+formalizar|te\s+confirmo|solicitud\s+de\s+(?:ampliaci[oó]n|consolidaci[oó]n|novaci[oó]n)',
                        frag, re.IGNORECASE
                    ):
                        mensaje_oferta = frag.strip()
                        ofertas_usadas.add(j)
                        break

            # Prioridad 3
            if not mensaje_oferta:
                for j, frag in enumerate(fragmentos[:i + 1]):
                    if j in ofertas_usadas:
                        continue
                    if re.search(r'⭐\s*\[OFERTA FINANCIERA v2\.7\]', frag) and re.search(
                        r'pago\s+requerido|cuota\s+nueva|saldo|producto', frag, re.IGNORECASE
                    ):
                        mensaje_oferta = frag.strip()
                        ofertas_usadas.add(j)
                        break

            # Prioridad 4: BOT con 🤖 no usado
            if not mensaje_oferta:
                for j, frag in enumerate(fragmentos[:i + 1]):
                    if j in ofertas_usadas:
                        continue
                    if re.search(r'🤖\s*\[INFORMACIÓN FINANCIERA\]', frag) and re.search(
                        r'pago\s+requerido|cuota\s+nueva|pago\s+m[ií]nimo\s+en\s+mora', frag, re.IGNORECASE
                    ):
                        mensaje_oferta = frag.strip()
                        ofertas_usadas.add(j)
                        break

            # Prioridad 5: cualquier ⭐ no usado (fallback)
            if not mensaje_oferta:
                for j, frag in enumerate(fragmentos[:i + 1]):
                    if j in ofertas_usadas:
                        continue
                    if re.search(r'⭐\s*\[OFERTA FINANCIERA v2\.7\]', frag):
                        mensaje_oferta = frag.strip()
                        ofertas_usadas.add(j)
                        break

            # ============= MENSAJE ACEPTACION =============
            mensaje_aceptacion = ""

            # hacia adelante
            for frag_siguiente in fragmentos[i + 1:]:
                if re.search(
                    r'👤\s*CLIENTE\s*\[\s*\d+\s*\]\s*:\s*(?:s[ií]\s*acepto|acepto|s[ií],?\s*estoy\s*de\s*acuerdo)',
                    frag_siguiente, re.IGNORECASE
                ):
                    mensaje_aceptacion = frag_siguiente.strip()
                    break

            # 🔄 Si no encontró, buscar hacia ATRÁS (aceptación antes de la oferta)
            if not mensaje_aceptacion:
                for frag_anterior in reversed(fragmentos[:i]):
                    if re.search(
                        r'👤\s*CLIENTE\s*\[\s*\d+\s*\]\s*:\s*(?:s[ií]\s*acepto|acepto|me\s+interesa|s[ií],?\s*estoy\s*de\s*acuerdo)',
                        frag_anterior, re.IGNORECASE
                    ):
                        mensaje_aceptacion = frag_anterior.strip()
                        break

            # ============= CASO ESPECIAL: NOVACIÓN =============
            if tipo == "Novación para tu TARJETA DE CREDITO":
                if novacion_pendiente is None:
                    novacion_pendiente = {
                        "tipo_negociacion": tipo,
                        "obligaciones": obligaciones,
                        "tasa": tasa,
                        "fecha_pago": "",
                        "cuota_proyectada": "",
                        "plazo": "",
                        "abono": "",
                        "mensaje_oferta": fragmento.strip(),
                        "mensaje_aceptacion": "",
                        "consumidor_id": consumidor_id,
                    }
                else:
                    if tasa:
                        novacion_pendiente["tasa"] = tasa
                    if obligaciones and obligaciones != [""]:
                        novacion_pendiente["obligaciones"] = obligaciones
                continue

            if novacion_pendiente is not None:
                # Buscar último plazo elegido por el cliente hasta este punto
                plazo_nov = ""
                for frag_cercano in fragmentos[:i + 1]:
                    m = re.search(
                        r'👤\s*CLIENTE\s*\[\s*\d+\s*\]\s*:\s*(\d+)\s*meses?\s*✅\s*\[RESPUESTA\s*A\s*OFERTA',
                        frag_cercano, re.IGNORECASE
                    )
                    if m:
                        plazo_nov = f"{m.group(1)} meses"

                cuota_nov_match = re.search(
                    r'cuota\s+nueva\*?\s*:?\*?\s*\$?\s*([\d\.]+[\.,]\d{2,3})',
                    t, re.IGNORECASE
                )
                if not cuota_nov_match:
                    cuota_nov_match = re.search(
                        r'pago\s+requerido\*?:?\*?\s*\$?\s*([\d\.]+(?:,\d{2})?)',
                        t, re.IGNORECASE
                    )

                fecha_nov_match = re.search(
                    r'(?:fecha|pago|requerid[oa])[^0-9]{0,30}(\d{1,2}-[A-Za-z]{3}-\d{2,4})',
                    fragmento, re.IGNORECASE
                )

                abono_nov_match = re.search(
                    r'pago\s+requerido\*?:?\*?\s*\$?\s*([\d\.]+(?:,\d{2})?)',
                    t, re.IGNORECASE
                )

                # Buscar aceptación desde este fragmento en adelante
                aceptacion_nov = ""
                for frag_sig in fragmentos[i + 1:]:
                    if re.search(
                        r'👤\s*CLIENTE\s*\[\s*\d+\s*\]\s*:\s*(?:Si,?\s*estoy\s*de\s*acuerdo|Acepto)\s*✅\s*\[',
                        frag_sig.strip(), re.IGNORECASE
                    ):
                        aceptacion_nov = frag_sig.strip()
                        break

                if cuota_nov_match:
                    novacion_pendiente["cuota_proyectada"] = cuota_nov_match.group(1)
                if fecha_nov_match:
                    novacion_pendiente["fecha_pago"] = fecha_nov_match.group(1)
                if plazo_nov:
                    novacion_pendiente["plazo"] = plazo_nov
                if abono_nov_match:
                    novacion_pendiente["abono"] = abono_nov_match.group(1)
                if aceptacion_nov:
                    novacion_pendiente["mensaje_aceptacion"] = aceptacion_nov

                # Resolver cuando es el último fragmento útil
                hay_mas_info = any(
                    re.search(r'🤖\s*\[INFORMACIÓN FINANCIERA\]|\[OFERTA FINANCIERA v2\.7\]', fragmentos[j])
                    for j in range(i + 1, len(fragmentos))
                )

                # hay_mas_info = any(
                #     re.search(r'🤖\s*\[INFORMACIÓN FINANCIERA\]', fragmentos[j])
                #     for j in range(i + 1, len(fragmentos))
                # )

                if not hay_mas_info or hay_mas_info:
                    for o in novacion_pendiente["obligaciones"]:
                        resultados.append({
                            "tipo_negociacion": novacion_pendiente["tipo_negociacion"],
                            "obligaciones": o,
                            "tasa": novacion_pendiente["tasa"],
                            "plazo": novacion_pendiente["plazo"],
                            "fecha_pago": novacion_pendiente["fecha_pago"],
                            "cuota_proyectada": novacion_pendiente["cuota_proyectada"],
                            "abono": novacion_pendiente["abono"],
                            "mensaje_oferta": novacion_pendiente["mensaje_oferta"],
                            "mensaje_aceptacion": novacion_pendiente["mensaje_aceptacion"],
                            "consumidor_id": novacion_pendiente["consumidor_id"]
                        })

                    novacion_pendiente = None
                    print(resultados)

                continue

            # ============= FRAGMENTOS SIN TIPO RECONOCIDO =============
            if not tipo:
                continue

            # ============= EXPANSIÓN A FILAS =============
            for o in obligaciones:
                resultados = [
                    r for r in resultados
                    if not (r["obligaciones"] == o)  # and r["tipo_negociacion"] == tipo
                ]

                resultados.append({
                    "tipo_negociacion": tipo,
                    "obligaciones": o,
                    "tasa": tasa,
                    "plazo": plazo,
                    "fecha_pago": fecha_pago,
                    "cuota_proyectada": cuota,
                    "abono": abono,
                    "mensaje_oferta": mensaje_oferta,
                    "mensaje_aceptacion": mensaje_aceptacion,
                    "consumidor_id": consumidor_id
                })

        # Si quedó una Novación pendiente sin resolver al final
        if novacion_pendiente is not None:
            for o in novacion_pendiente["obligaciones"]:
                resultados.append({**novacion_pendiente, "obligaciones": o})

        # ============= FILTRAR ÚLTIMA ACEPTACIÓN POR OBLIGACIÓN =============
        resultados_filtrados = {}

        for r in resultados:
            clave = r["obligaciones"]

            if not clave:
                continue

            if r["mensaje_aceptacion"] and "acepto" in r["mensaje_aceptacion"].lower():
                resultados_filtrados[clave] = r

        # Si hay resultados con aceptación, usar esos
        if resultados_filtrados:
            resultados = list(resultados_filtrados.values())

        return resultados

    def construir_df_extra(self, df):
        # Limpiar espacios en nombres de columnas
        df.columns = df.columns.str.strip()

        filas = []

        for _, row in df.iterrows():
            cedula = row["cedula"]
            texto = row["conversacion_completa"]
            fecha_ultima_respuesta = row["fecha_ultima_respuesta"]
            id_conversacion = row["conversacion_id"]

            campos = self.extraer_campos(texto)

            for c in campos:
                filas.append({
                    "cedula": cedula,
                    "conversacion_id": id_conversacion,
                    "conversacion_completa": texto,
                    "fecha_ultima_respuesta": fecha_ultima_respuesta,
                    **c
                })

        df_extra = pd.DataFrame(filas)

        df_extra = df_extra.replace("", pd.NA)

        df_extra = (df_extra
            #              esto lo puse yo - julian
            # .dropna(
            #     subset=["obligaciones", "tasa", "fecha_pago", "cuota_proyectada"],
            #     how="all"
            # )
        )

        df_extra["tipo_analisis"] = "analisis contextual"
        df_extra = df_extra[df_extra["tipo_negociacion"] != "Acuerdos de pago"]

        return df_extra

    def procesar_archivo_completo(self, filepath="//f-vsasbi02/SASSHARE/Output/BdB/WHT/COB/CONSOLIDADO_FLUJO/consolidado.xlsx"):
        # NOTA: la ruta por defecto exacta quedó parcialmente fuera de pantalla; aproximada.
        """Procesamiento completo v2.7"""
        try:
            print(f"📁 Buscando archivo: {filepath}")
            logging.info(f"Iniciando procesamiento contextual v2.7 de: {filepath}")

            if not os.path.exists(filepath):
                error = f"❌ Error: Archivo no encontrado: {filepath}"
                print(error)
                logging.error(error)
                return None, None

            print("📂 Cargando datos...")
            df = pd.read_excel(filepath)
            print(f"✅ Datos cargados: {len(df):,} registros")

            print("📊 Agrupando por ID de conversación...")
            conversation_groups = df.groupby(df.iloc[:, 9])
            num_conversations = len(conversation_groups)
            print(f"📊 Encontradas {num_conversations:,} conversaciones únicas")

            print("🧠 Iniciando análisis contextual inteligente v2.7...")
            print("🎯 Características: Patrones flujo real + Tasa 0% + Urgencia + 'Pago Mora'")
            results = []

            for i, (conversation_id, conversation_data) in enumerate(conversation_groups):
                if pd.isna(conversation_id):
                    continue

                cedula = conversation_data.iloc[0, 2] if len(conversation_data) > 0 else ''

                result = self.process_conversation_contextual(conversation_data, conversation_id)
                result.update({
                    'conversacion_id': str(conversation_id),
                    'cedula': str(cedula),
                })

                results.append(result)

                if i % 50 == 0:
                    print(f"⏳ Progreso v2.7: {i + 1}/{num_conversations} ({(i + 1) / num_conversations * 100:.1f}%)")

            print(f"✅ Análisis v2.7 completado: {len(results):,} conversaciones procesadas")

            df_results = pd.DataFrame(results)

            return df_results

        except Exception as e:
            error_msg = f"Error en procesamiento v2.7: {str(e)}"
            print(f"❌ {error_msg}")
            logging.error(error_msg)
            raise e

    def save_contextual_analysis_v27(self, df_results):
        """Guardado con análisis contextual v2.7"""
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')   # p.ej., 20260317_142530
        output_file = f"//f-vsasbi02/SASSHARE/.../Users/jdbarriosh/Documents/analisis_contextual_v2.7_{timestamp}.xlsx"
        try:
            print("💾 Generando Excel con análisis contextual v2.7...")
            logging.info(f"Iniciando guardado v2.7 de {len(df_results)} registros")

            with pd.ExcelWriter(output_file, engine='openpyxl') as writer:
                # ACEPTARON
                aceptaciones = df_results[df_results['acepto_oferta'] == 'SÍ'].copy()
                if not aceptaciones.empty:
                    columnas_aceptaron = ['conversacion_id', 'cedula', 'numero_celular', 'conversacion_completa',
                                          'confianza', 'mensaje_clave', 'razon_decision', 'oferta_detectada_en_posicion',
                                          'proveedor', 'fecha_reporte']
                    aceptaciones_output = aceptaciones[columnas_aceptaron].copy()
                    aceptaciones_output.to_excel(writer, sheet_name='ACEPTARON', index=False)
                    print(f"✅ ACEPTARON v2.7: {len(aceptaciones):,} registros")

                # RECHAZARON
                rechazos = df_results[df_results['acepto_oferta'] == 'NO'].copy()
                if not rechazos.empty:
                    columnas_rechazaron = ['conversacion_id', 'cedula', 'numero_celular', 'conversacion_completa',
                                           'confianza', 'mensaje_clave', 'razon_decision', 'oferta_detectada_en_posicion',
                                           'proveedor', 'fecha_reporte']
                    rechazos_output = rechazos[columnas_rechazaron].copy()
                    rechazos_output.to_excel(writer, sheet_name='RECHAZARON', index=False)
                    print(f"❌ RECHAZARON v2.7: {len(rechazos):,} registros")

                # SIN OFERTA FINANCIERA
                sin_oferta = df_results[df_results['acepto_oferta'] == 'SIN OFERTA FINANCIERA'].copy()
                if not sin_oferta.empty:
                    columnas_sin_oferta = ['conversacion_id', 'cedula', 'numero_celular', 'conversacion_completa',
                                           'mensaje_clave', 'razon_decision']
                    sin_oferta_output = sin_oferta[columnas_sin_oferta].copy()
                    sin_oferta_output.to_excel(writer, sheet_name='SIN_OFERTA_FINANCIERA', index=False)
                    print(f"⚠️ SIN_OFERTA_FINANCIERA v2.7: {len(sin_oferta):,} registros")

                # TODOS LOS RESULTADOS
                columnas_todos = ['conversacion_id', 'cedula', 'numero_celular', 'fecha_inicio',
                                  'confianza', 'mensaje_clave', 'total_mensajes',
                                  'sentimiento_promedio', 'razon_decision', 'oferta_detectada_en_posicion', 'mensaje_clave']
                todos_output = df_results[columnas_todos].copy()
                todos_output.to_excel(writer, sheet_name='TODOS_RESULTADOS', index=False)
                print(f"📊 TODOS_RESULTADOS v2.7: {len(df_results):,} registros")

                # ESTADÍSTICAS
                stats = self.generate_contextual_statistics_v27(df_results)
                pd.DataFrame([stats]).to_excel(writer, sheet_name='ESTADISTICAS_V2_7', index=False)
                print(f"📈 ESTADISTICAS v2.7: Métricas del sistema")

                # DETALLE COMPLETO
                df_results.to_excel(writer, sheet_name='DETALLE_COMPLETO', index=False)
                print(f"📋 DETALLE_COMPLETO v2.7: {len(df_results):,} registros")

            print(f"✅ Excel contextual v2.7 generado: {output_file}")
            logging.info(f"Archivo v2.7 guardado exitosamente: {output_file}")

            return output_file

        except Exception as e:
            error_msg = f"Error guardando archivo v2.7: {str(e)}"
            print(f"❌ {error_msg}")
            logging.error(error_msg)

            try:
                backup_file = f"backup_analisis_v2.7_{timestamp}.xlsx"
                df_results.to_excel(backup_file, index=False)
                print(f"💾 Archivo de respaldo v2.7 creado: {backup_file}")
                return backup_file
            except:
                print("❌ No se pudo crear archivo de respaldo v2.7")
                return None

    def generate_contextual_statistics_v27(self, df_results):
        """Estadísticas contextuales v2.7"""
        total = len(df_results)
        aceptaciones = len(df_results[df_results['acepto_oferta'] == 'SÍ'])
        rechazos = len(df_results[df_results['acepto_oferta'] == 'NO'])
        sin_oferta = len(df_results[df_results['acepto_oferta'] == 'SIN OFERTA FINANCIERA'])
        sin_respuesta = len(df_results[df_results['acepto_oferta'] == 'SIN RESPUESTA CLIENTE'])
        errores = len(df_results[df_results['acepto_oferta'] == 'ERROR'])

        conversaciones_con_oferta = total - sin_oferta - sin_respuesta - errores
        tasa_aceptacion = (aceptaciones / conversaciones_con_oferta * 100) if conversaciones_con_oferta > 0 else 0

        confianza_si = df_results[df_results['acepto_oferta'] == 'SÍ']['confianza'].mean()
        confianza_no = df_results[df_results['acepto_oferta'] == 'NO']['confianza'].mean()
        sentimiento_general = df_results['sentimiento_promedio'].mean()

        return {
            "fecha_analisis": datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            "version_sistema": "2.7 - Patrones flujo real + Tasa 0% + Urgencia + Elección plazo",
            "total_conversaciones": total,
            "conversaciones_con_oferta_financiera": conversaciones_con_oferta,
            "aceptaciones": aceptaciones,
            "rechazos": rechazos,
            "sin_oferta": sin_oferta,
            "sin_respuesta": sin_respuesta,
            "errores": errores,
            "tasa_aceptacion_real_pct": round(tasa_aceptacion, 2),
            "confianza_promedio_aceptaciones": round(confianza_si, 2) if not pd.isna(confianza_si) else 0,
            "confianza_promedio_rechazos": round(confianza_no, 2) if not pd.isna(confianza_no) else 0,
            "sentimiento_promedio_general": round(sentimiento_general, 3) if not pd.isna(sentimiento_general) else 0,
            "clientes_unicos": df_results['cedula'].nunique(),
            "ofertas_detectadas": "Tasa 0%, Cancelación, Prórroga, Gran Beneficio, Ayuda Al día, Pago Mora",
            "nuevas_ofertas_v2_7": "OK, 24, 36, 48, 60, 72, Aceptar, Me interesa",
            "frases_motivacionales": "Libérate deudas, Impulsa finanzas, Solución específica",
            "indicadores_urgencia": "24 horas, tiempo limitado, hasta hoy, no dejes pasar",
            "elementos_flujo": "Variables template, emojis 🤖👤, links términos, reportar",
            "umbral_decision": "Score ≥ 5 - Oferta detectada",
            "confirmacion_bot_clave": "En los próximos días aplicaremos tu solicitud",
            "campos_incluidos": "proveedor (columna 18) y fecha_reporte (columna 19)",
            "patron_especial_agregado": "Podrás escoger un nuevo plazo para pagar tu tarjeta"
        }


def main():
    """Función principal con análisis contextual v2.7"""
    try:
        print("\n🔥 INICIANDO ANÁLISIS CONTEXTUAL v2.7 SÚPER INTELIGENTE...")
        print("🎯 Características principales:")
        print("   ✅ Detección específica de ofertas reales del flujo")
        print("   ✅ TASA 0%: Detecta ofertas de cero interés automáticamente")
        print("   ✅ CANCELACIÓN TOTAL: Con baja en cuenta de capital")
        print("   ✅ PRÓRROGA ESPECIAL: Con campaña especial y traslado")
        print("   ✅ SOLUCIÓN AL DÍA: 'tenemos la solución para que estés al día con tu Crédito terminado'")
        print("   ✅ REBAJA INTERESES: 'Rebajamos tus intereses acumulados en tus cuotas vencidas'")
        print("   ✅ BAJA 100% INTERESES: 'Realizaremos una baja en cuenta del 100% de tus intereses'")
        print("   ✅ TASA 0% ESPECÍFICA: 'bajaremos tu tasa de interés al 0% E.A.'")
        print("   ✅ PAGO MORA CONDICIONES: 'un pago mora de contado con estas condiciones'")
        print("   ✅ NO PAGO INMEDIATO: 'No necesitas realizar un pago inmediato'")
        print("   ✅ TOMAR OFERTA HOY: 'Si quieres tomar esta oferta solo por hoy'")
        print("   ✅ DATACRÉDITO: 'Quedaras al día en tu Datacrédito'")
        print("   ✅ GRAN BENEFICIO: 'tenemos un gran Beneficio para ti! Ajustamos el 100%'")
        print("   ✅ AYUDA AL DÍA: 'te ayudamos para que te pongas al día con tu producto'")
        print("   ✅ BAJA TASA: 'Bajamos tu tasa de interés al 13% E.A.'")
        print("   ✅ TRASLADO CAPITAL: 'El capital vencido lo trasladaremos a la última cuota'")
        print("   ✅ ELECCIÓN PLAZO: 'Podrás escoger un nuevo plazo para pagar tu tarjeta'")
        print("   ✅ PAGO MORA CARTERA: 'Pago Mora de Contado para tu CARTERA'")
        print("   ✅ RESPUESTAS NUMÉRICAS: '24', '36', '48', '60', '72' como aceptación")
        print("   ✅ CONFIRMACIÓN BOT: '¡Perfecto! en los próximos días aplicaremos'")
        print("   ✅ NÚMERO CELULAR: Incluido en reportes y guión (columna 8)")
        print("   ✅ FRASES MOTIVACIONALES: 'Libérate de deudas', 'Impulsar finanzas'")
        print("   ✅ URGENCIA TEMPORAL: '24 horas', 'tiempo limitado', 'hasta hoy'")
        print("   ✅ ELEMENTOS DEL FLUJO: Variables template, emojis, links")
        print("   ✅ UMBRAL REDUCIDO: Score ≥5 para máxima sensibilidad")
        print("   ✅ Análisis de sentimientos avanzado v2.7")
        print("   ✅ Confirmación automática del bot")
        print("   ✅ OPTIMIZADO: Para detectar el 95% de ofertas del flujo real")
        print("=" * 70)

        analyzer = WhatsAppContextualAnalyzer()
        results_df, output_file = analyzer.procesar_archivo_completo()

        if results_df is not None:
            stats = analyzer.generate_contextual_statistics_v27(results_df)

            total = stats['total_conversaciones']
            conversaciones_con_oferta = stats['conversaciones_con_oferta_financiera']
            sin_oferta = stats['sin_oferta']
            sin_respuesta = stats['sin_respuesta']
            aceptaciones = stats['aceptaciones']
            rechazos = stats['rechazos']
            tasa_real = stats['tasa_aceptacion_real_pct']

            print(f"\n📊 === ANÁLISIS CONTEXTUAL v2.7 COMPLETADO ===")
            print(f"📊 Total conversaciones: {total:,}")
            print(f"🎯 Con oferta financiera: {conversaciones_con_oferta:,}")
            print(f"⚠️ Sin oferta financiera: {sin_oferta:,}")
            print(f"📭 Sin respuesta cliente: {sin_respuesta:,}")
            print(f"✅ Aceptaciones REALES: {aceptaciones:,}")
            print(f"❌ Rechazos: {rechazos:,}")
            print(f"📈 Tasa de aceptación REAL: {tasa_real:.2f}%")
            print(f"💾 Excel contextual v2.7 generado: {output_file}")
            print(f"🔥 ¡Sistema v2.7 funcionando perfectamente!")
            print(f"⭐ OFERTAS v2.7: Solución AL DÍA, Rebaja Intereses, Baja 100%, Tasa 0%, DataCrédito, Pago Mora")
            print(f"❓ PREGUNTAS: ¿Estás de acuerdo con las nuevas condiciones?")
            print(f"✅ ACEPTACIONES v2.7: ACEPTAR, Aceptar, Aplicar oferta, Me interesa, OK, 24, 36")
            print(f"🤖 CONFIRMACIÓN BOT: ¡Perfecto! en los próximos días aplicaremos tu solicitud")
            print(f"📱 NÚMERO CELULAR: Incluido en todas las hojas y guión de conversación")
            print(f"🔍 OPTIMIZADO v2.7: Flujo real completo + Urgencia + Variables template + Beneficios específicos")
            print("=" * 70)

            logging.info(f"ANÁLISIS CONTEXTUAL v2.7 COMPLETADO - Total: {total}, Ofertas: {conversaciones_con_oferta}, Aceptaciones: {aceptaciones}")

        return results_df, output_file

    except Exception as e:
        error_msg = f"Error en función principal v2.7: {str(e)}"
        print(f"❌ {error_msg}")
        logging.error(error_msg)
        return None, None


if __name__ == "__main__":
    results, output_file = main()


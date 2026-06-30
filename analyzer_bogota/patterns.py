# -*- coding: utf-8 -*-
"""
Tablas de patrones (DATOS, no lógica).

En el script original estas tablas estaban embebidas como enormes cadenas
`if/elif`. Aquí viven como listas de datos que la lógica recorre. Cambiar un
patrón o un score es ahora editar una fila, no tocar el flujo.

Tipos usados:
    ScoredPattern = (regex: str, score: int)
    OfferRule     = (regex: str, score: int, label: str)   # label = mensaje de log

⚠️ Regex aproximadas (reconstruidas desde video).
"""
from __future__ import annotations

from typing import List, Tuple

ScoredPattern = Tuple[str, int]
OfferRule = Tuple[str, int, str]


# ---------------------------------------------------------------------------
# Aceptación / rechazo de un mensaje del cliente
# ---------------------------------------------------------------------------
ACCEPTANCE_PATTERNS: List[ScoredPattern] = [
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
    (r'\b(sí)\b', 95),
    (r'\b(si)\b', 95),
    (r'\b(confirmo)\b', 90),
    (r'\b(confirmamos)\b', 90),
    (r'\b(continuamos)\b', 90),
    (r'\b(ok)\b', 85),
    (r'\b(okay)\b', 85),
    (r'\b(\d{1,2}\s+meses)\b', 95),
    (r'\b(\d{1,2}\s+meses?)\b', 95),
    (r'\b(12\s+meses?|24\s+meses?|48\s+meses?|60\s+meses?|72\s+meses?)\b', 90),
    # Elección de plazos puntuales
    (r'\b(24\s+meses)\b', 90),
    (r'\b(36\s+meses)\b', 90),
    (r'\b(48\s+meses)\b', 90),
    (r'\b(60\s+meses)\b', 90),
    (r'\b(72\s+meses)\b', 90),
    # Botones del flujo
    (r'aceptar', 95),
    (r'información', 70),
]

REJECTION_PATTERNS: List[ScoredPattern] = [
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
    (r'\b(no\s+es\s+para\s+mí)\b', -90),
]


# ---------------------------------------------------------------------------
# Ofertas del bot (cadena principal: la PRIMERA que coincide gana)
# ---------------------------------------------------------------------------
OFFER_RULES: List[OfferRule] = [
    # Tasa 0% especial
    (r'tasa\s*0%.*si,?\s*existe.*cero\s*por\s*ciento', 20, "OFERTA TASA 0% DETECTADA"),
    (r'redferimos\s*el\s*saldo.*tasa.*0%', 20, "OFERTA REDIFERIMIENTO TASA 0% DETECTADA"),
    (r'sin\s*pagar\s*intereses.*ponerte\s*al\s*día', 20, "OFERTA SIN INTERESES DETECTADA"),
    # Cancelación total
    (r'cancelación\s*total.*el\s*día', 18, "OFERTA CANCELACIÓN TOTAL DETECTADA"),
    # Prórroga / campaña especial
    (r'prórroga.*campaña\s*especial', 17, "OFERTA PRÓRROGA CAMPAÑA ESPECIAL DETECTADA"),
    (r'trasladar\s*el\s*capital\s*vencido\s*al\s*final', 17, "OFERTA PRÓRROGA CON TRASLADO DETECTADA"),
    # Elección de plazo
    (r'podrás\s*elegir\s*un\s*nuevo\s*plazo\s*para\s*pagar\s*tu\s*tarjeta', 17, "OFERTA ELECCIÓN PLAZO TARJETA ESPECÍFICA DETECTADA"),
    (r'podrás\s*elegir\s*nuevo\s*plazo\s*para\s*pagar\s*tu\s*tarjeta', 17, "OFERTA ELECCIÓN PLAZO TARJETA SIMPLE DETECTADA"),
    # Actualizar tarjeta
    (r'actualizar\s*tu\s*tarjeta\s*de\s*crédito', 16, "OFERTA ACTUALIZAR TARJETA DETECTADA"),
    (r'reduciendo\s*tus\s*cuotas\s*mensuales\s*con\s*plazos', 16, "OFERTA REDUCIR CUOTAS CON PLAZOS DETECTADA"),
    # Elección de plazos específica
    (r'elegir\s*tu\s*plazo.*24.*36.*48.*60', 16, "OFERTA PLAZOS FORMATO ESPECÍFICO DETECTADA"),
    (r'24\s*36\s*48\s*60\s*meses', 16, "OFERTA PLAZOS FORMATO ESPECÍFICO DETECTADA"),
    (r'ahora,?\s*elige\s*tu\s*plazo', 16, "OFERTA ELIGE PLAZO DETECTADA"),
    # Novación
    (r'novación\s*para\s*tu\s*producto', 15, "OFERTA NOVACIÓN DETECTADA"),
    # Pago mora de contado
    (r'pago\s*mora\s*de\s*contado\s*para\s*tu\s*(cartera|tarjeta)', 15, "OFERTA PAGO MORA DETECTADA"),
    (r'pago\s*mora\s*de\s*contado\s*para\s*tu\s*(cartera|tarjeta)\*', 15, "OFERTA PAGO MORA DE CONTADO DETECTADA"),
    (r'\*?pago\s*mora\*?\s*de\s*contado\s*para\s*tu\s*(cartera|tarjeta)\*?', 15, "OFERTA PAGO MORA DE CONTADO CON ASTERISCOS DETECTADA"),
    # Consolidación / ampliación
    (r'consolidación\s*con\s*(baja)\s*en\s*cuenta|beneficio', 15, "OFERTA CONSOLIDACIÓN CON BENEFICIO DETECTADA"),
    (r'ampliación\s*de\s*plazo', 15, "OFERTA AMPLIACIÓN DE PLAZO DETECTADA"),
    (r'mejora\s*de\s*condiciones', 15, "OFERTA CONSOLIDACIÓN Y MEJORA DETECTADA"),
    # Beneficio específico - ajuste cuotas vencidas
    (r'gran\s*beneficio\s*para\s*ti.*ajustamos\s*al\s*100%.*cuotas\s*vencidas', 18, "OFERTA GRAN BENEFICIO AJUSTE CUOTAS DETECTADA"),
    (r'ajustamos\s*el\s*100%\s*de\s*tus\s*cuotas\s*vencidas.*producto\s*terminado', 18, "OFERTA AJUSTE 100% CUOTAS VENCIDAS DETECTADA"),
    # Ayuda a ponerse al día
    (r'tenemos\s*un\s*gran\s*beneficio\s*para\s*ti.*pongas\s*al\s*día\s*con\s*tu\s*producto\s*financiero', 17, "OFERTA AYUDA PONERSE AL DÍA DETECTADA"),
    (r'ayudamos\s*para\s*que\s*te\s*pongas\s*al\s*día.*producto', 17, "OFERTA AYUDA PONERSE AL DÍA DETECTADA"),
    (r'ayudamos\s*con\s*facilidades\s*de\s*pago\s*para\s*que\s*estés\s*al\s*día', 15, "OFERTA FACILIDADES PAGO AL DÍA DETECTADA"),
    # Tasa de interés específica
    (r'bajamos\s*tu\s*tasa\s*de\s*interés\s*al\s*0%\s*\(?\.?\d?\.?\)?', 16, "OFERTA BAJA TASA ESPECÍFICA DETECTADA"),
    (r'reduciendo\s*la\s*tasa\s*de\s*interés\s*al\s*0%\s*sea', 16, "OFERTA REDUCCIÓN TASA ESPECÍFICA DETECTADA"),
    # Baja en cuenta de cuotas vencidas
    (r'obtienes\s*una\s*baja\s*en\s*cuenta\s*de\s*tus\s*cuotas\s*vencidas', 16, "OFERTA BAJA CUENTA CUOTAS VENCIDAS DETECTADA"),
    (r'ajustamos\s*el\s*100%\s*de\s*los\s*intereses\s*acumulados.*cuotas\s*vencidas', 16, "OFERTA AJUSTE 100% INTERESES DETECTADA"),
    # Traslado capital vencido
    (r'el\s*capital\s*vencido\s*lo\s*trasladaremos\s*a\s*la\s*última\s*cuota', 15, "OFERTA TRASLADO CAPITAL VENCIDO DETECTADA"),
    # Solución para estar al día
    (r'tenemos\s*la\s*solución\s*para\s*que\s*estés\s*al\s*día\s*con\s*tu\s*crédito\s*terminado', 17, "OFERTA SOLUCIÓN ESTAR AL DÍA DETECTADA"),
    # Rebaja intereses acumulados
    (r'rebajamos\s*tus\s*intereses\s*acumulados\s*en\s*tus\s*cuotas\s*vencidas', 16, "OFERTA REBAJA INTERESES ACUMULADOS DETECTADA"),
    # Baja 100% intereses
    (r'realizaremos\s*una\s*baja\s*en\s*cuenta\s*del\s*100%\s*de\s*tus\s*intereses', 17, "OFERTA BAJA 100% INTERESES DETECTADA"),
    # Tasa 0% específica
    (r'bajaremos\s*tu\s*tasa\s*de\s*interés\s*al\s*0%\s*\(?\.?\d?\.?\)?', 18, "OFERTA TASA 0% ESPECÍFICA DETECTADA"),
    # Pago mora contado con condiciones
    (r'un\s*pago\s*mora\s*de\s*contado\s*con\s*estas\s*condiciones', 16, "OFERTA PAGO MORA CONTADO CONDICIONES DETECTADA"),
    # No pago inmediato
    (r'no\s*necesitas\s*realizar\s*un\s*pago\s*inmediato', 15, "OFERTA NO PAGO INMEDIATO DETECTADA"),
    # Tomar oferta solo hoy
    (r'sí\s*quieres\s*tomar\s*esta\s*oferta\s*solo\s*por\s*hoy', 15, "OFERTA TOMAR SOLO HOY DETECTADA"),
    # Mantener cuota y plazo
    (r'mantendremos\s*el\s*valor\s*de\s*la\s*cuota\s*y\s*plazo', 13, "OFERTA MANTENER CUOTA PLAZO DETECTADA"),
    # Quedar al día datacrédito
    (r'quedaras\s*al\s*día\s*en\s*tu\s*datacrédito', 14, "OFERTA QUEDAR AL DÍA DATACRÉDITO DETECTADA"),
]


# Frases motivacionales (solo se evalúan si NO hubo una oferta específica)
MOTIVATIONAL_PATTERNS: List[ScoredPattern] = [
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
    (r'da\s*un\s*paso\s*hacia\s*la\s*tranquilidad\s*financiera', 12),
    (r'te\s*damos\s*una\s*solución\s*pensada\s*en\s*ti', 11),
    (r'no\s*necesitas\s*hacer\s*ningún\s*abono\s*inicial', 10),
    (r'estos\s*beneficios\s*por\s*ti.*central\s*de\s*riesgo', 9),
    (r'reflejando\s*responsabilidad\s*financiera', 8),
    (r'bajamos\s*tus\s*próximas\s*cuotas', 9),
    (r'solo\s*por\s*hoy,?\s*acepta\s*este\s*beneficio', 12),
    (r'queremos\s*ayudarte\s*a\s*ponerte\s*al\s*día\s*con\s*tu\s*crédito', 11),
    (r'para\s*que\s*tus\s*próximas\s*cuotas\s*disminuyan', 10),
    (r'mantendremos\s*el\s*valor\s*de\s*tu\s*crédito', 9),
    (r'puedes\s*hacer\s*tu\s*pago\s*en\s*los\s*siguientes\s*canales', 8),
]

# Indicadores de urgencia (todos los que coincidan suman)
URGENCY_PATTERNS: List[ScoredPattern] = [
    (r'tienes\s*24\s*horas\s*para\s*responder', 6),
    (r'es\s*por\s*tiempo\s*limitado', 5),
    (r'válida\s*solo\s*hasta\s*hoy', 6),
    (r'no\s*la\s*dejes\s*pasar', 4),
    (r'no\s*dejes\s*pasar', 5),
    (r'oportunidad.*válida.*hasta.*hoy', 5),
    (r'esta\s*oportunidad\s*es\s*válida\s*solo\s*hasta\s*hoy', 6),
]

# Elementos del flujo (todos los que coincidan suman)
FLOW_ELEMENTS: List[ScoredPattern] = [
    (r'\d*%.*producto\d?', 4),
    (r'buenas\s*noticias.*no\s*requiere\s*pago\s*inicial', 4),
    (r'aprovecha\s*esta\s*oportunidad', 3),
    (r'selecciona.*aceptar', 3),
    (r'términos\s*y\s*condiciones.*https?://', 2),
    (r'será\s*reportado.*como\s*reestructurada', 2),
    (r'puede\s*afectar\s*tu\s*historial\s*de\s*crédito', 2),
    (r'sí\s*te\s*interesa\s*esta\s*alternativa', 3),
    (r'haz\s*clic\s*en\s*aceptar\s*para\s*aprovechar', 3),
    (r'para\s*saber\s*más\s*selecciona.*información', 3),
    (r'producto\s*terminado\s*financiero\s*terminado.*sí\s*de', 3),
    (r'crédito\s*terminado.*sí\s*de', 3),
    (r'realiza\s*tu\s*próximo\s*pago\s*antes\s*del', 3),
    (r'las\s*condiciones\s*de\s*tus\s*producto\s*continúan\s*igual', 2),
    (r'haz\s*clic\s*en.*aplican\s*oferta', 4),
    (r'términos\s*y\s*condiciones.*https?://bit\.ly', 3),
    (r'oferta\s*válida\s*hasta\s*el\s*día\s*de', 3),
    (r'formato\s*sistema\s*nacional\s*de\s*recaudos.*hoy', 2),
    (r'cuenta\s*000778175.*normalización\s*de\s*cartera', 2),
    (r'referencia\s*1.*número\s*de\s*cédula', 2),
    (r'referencia\s*2.*número\s*de\s*plazo', 2),
    (r'aval\s*pay\s*center.*avalpaycenter\.com', 2),
    (r'pago\s*de\s*l\$.*antes\s*del\s*\d*\s*de', 3),
]

# Variables de plantilla del flujo (se cuentan; >= MIN_FLOW_VARIABLES suma bonus)
FLOW_VARIABLES: List[str] = [
    r'\[saldo_total\]',
    r'\[cuota_nueva\]',
    r'\[tasa_campaña\]',
    r'\[pago_requerido\]',
    r'\[descuento_interes\]',
    r'\[plazo\]',
    r'\[4_ultimos_digitos\]',
    r'\[fecha_pago\]',
]

# Indicadores financieros (validación cuando el score ya es alto)
FINANCIAL_PATTERNS: List[str] = [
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
    r'\[saldo_total\]',
    r'\[cuota_nueva\]',
    r'\[tasa_campaña\]',
    r'producto\s*(terminado|financiero\s*terminado)\s*en\s*\d+',
    r'crédito\s*terminado\s*en\s*\d+',
    r'tasa\s*de\s*interés\s*al\s*0%\s*\(?\.?\d?\.?\)?',
    r'100%\s*cuotas\s*vencidas',
    r'100%\s*intereses\s*acumulados',
    r'no\s*necesitas\s*hacer\s*ningún\s*abono\s*inicial',
    r'pago\s*de\s*l\$\s*de\s*antes\s*del\s*\d+\s*de',
    r'reduciendo\s*la\s*tasa\s*de\s*interés\s*al\s*0%\s*\(?\.?\d?\.?\)?',
    r'bajaremos\s*tu\s*tasa\s*de\s*interés\s*al\s*0%\s*\(?\.?\d?\.?\)?.*tus\s*intereses',
    r'intereses\s*acumulados\s*en\s*tus\s*cuotas\s*vencidas',
    r'capital\s*vencido\s*lo\s*trasladaremos\s*a\s*la\s*última\s*cuota',
    r'valor\s*de\s*la\s*cuota\s*y\s*plazo',
    r'cuenta\s*000778175',
    r'sistema\s*nacional\s*de\s*recaudos',
    r'datacrédito',
]

# Falsos positivos (avisos legales / menús que NO son ofertas)
FALSE_POSITIVE_PATTERNS: List[str] = [
    r'tratamiento.*datos.*personales',
    r'política.*tratamiento.*datos',
    r'autorización.*datos',
    r'términos.*condiciones.*generales',
    r'tipo.*documento',
    r'número.*identificación',
    r'información.*correcta',
    r'tipo.*asesoría',
    r'selecciona.*opción',
    r'menú.*anterior',
]


# ---------------------------------------------------------------------------
# Clasificación del tipo de negociación (extracción de campos)
# La PRIMERA regla que coincide define el tipo.
# Cada regla puede ser (substring, tipo) o (regex, tipo, "regex").
# ---------------------------------------------------------------------------
NEGOTIATION_TYPE_RULES = [
    ("cancelación total de tu cartera", "Cancelación total de tu CARTERA"),
    ("cancelacion total de tu cartera", "Cancelación total de tu CARTERA"),
    ("consolidación con baja en cuenta de intereses para tu tarjeta de credito",
     "Consolidación con Baja en Cuenta de Intereses para tu TARJETA DE CREDITO"),
    ("acuerdos de pago", "Acuerdos de pago"),
    ("ampliación de plazo para tu cartera", "Ampliación de Plazo para tu CARTERA"),
    ("ampliacion de plazo para tu cartera", "Ampliación de Plazo para tu CARTERA"),
    (r'ampliaci[oó]n\s+de\s+plaz[oa]s?', "Ampliación de Plazo para tu CARTERA", "regex"),
    ("prórroga - campaña especial para tu cartera", "Prorroga - Campaña Especial para tu CARTERA"),
    ("prorroga - campaña especial para tu cartera", "Prorroga - Campaña Especial para tu CARTERA"),
    ("novación para tu tarjeta de credito", "Novación para tu TARJETA DE CREDITO"),
    ("novacion para tu tarjeta de credito", "Novación para tu TARJETA DE CREDITO"),
    ("consolidación y mejora de condiciones para tu cartera", "Consolidación y Mejora de Condiciones para tu CARTERA"),
    ("consolidacion y mejora de condiciones para tu cartera", "Consolidación y Mejora de Condiciones para tu CARTERA"),
    (r'consolidaci[oó]n\s+(?:de\s+productos|para\s+(?:tus\s+productos|tu))',
     "Consolidación con Baja en Cuenta de Intereses para tu TARJETA DE CREDITO", "regex"),
    (r'pago\s+mora\s+de\s+contado', "Pago Mora", "regex"),
    (r'podemos consolidar la deuda de tus productos', "Consolidación y Mejora de Condiciones para tu CARTERA", "regex"),
    (r'consolidar.*productos.*reducción.*tasa', "Consolidación y Mejora de Condiciones para tu CARTERA", "regex"),
    (r'actualizar.*tarjeta.*de.*cr[eé]dito', "Novación para tu TARJETA DE CREDITO", "regex"),
    (r'podrás escoger un nuevo plazo para pagar tu tarjeta', "Novación para tu TARJETA DE CREDITO", "regex"),
]

TIPO_NOVACION = "Novación para tu TARJETA DE CREDITO"

# Ofertas específicas usadas por la visualización (cuando no fue la posición principal)
SPECIFIC_OFFER_PATTERNS: List[str] = [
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
    r'tenemos\s*un\s*gran\s*beneficio\s*para\s*ti.*ajustamos.*cuotas\s*vencidas',
    r'ajustamos\s*el\s*100%\s*de\s*tus\s*cuotas\s*vencidas',
    r'te\s*ayudamos\s*para\s*que\s*te\s*pongas\s*al\s*día.*producto\s*financiero',
    r'te\s*ayudamos\s*con\s*facilidades\s*de\s*pago.*estés\s*al\s*día',
    r'bajamos\s*tu\s*tasa\s*de\s*interés\s*al\s*0%',
    r'obtienes\s*una\s*baja\s*en\s*cuenta\s*de\s*tus\s*cuotas\s*vencidas',
    r'el\s*capital\s*vencido\s*lo\s*trasladaremos\s*a\s*la\s*última\s*cuota',
    r'tenemos\s*la\s*solución\s*para\s*que\s*estés\s*al\s*día.*crédito.*terminado',
    r'rebajamos\s*tus\s*intereses\s*acumulados.*cuotas\s*vencidas',
    r'realizaremos\s*una\s*baja\s*en\s*cuenta\s*del\s*100%.*intereses',
    r'bajaremos\s*tu\s*tasa\s*de\s*interés\s*al\s*0%\s*\(?\.?\d?\.?\)?',
    r'un\s*pago\s*mora\s*de\s*contado\s*con\s*estas\s*condiciones',
    r'no\s*necesitas\s*realizar\s*un\s*pago\s*inmediato',
    r'si\s*quieres\s*tomar\s*esta\s*oferta\s*solo\s*por\s*hoy',
    r'mantendremos\s*el\s*valor\s*de\s*la\s*cuota\s*y\s*plazo',
    r'quedaras\s*al\s*día\s*en\s*tu\s*datacrédito',
]

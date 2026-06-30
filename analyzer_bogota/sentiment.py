# -*- coding: utf-8 -*-
"""
Análisis de sentimiento.

Encapsula los backends opcionales (TextBlob, BERT) detrás de una sola función.
Si una librería no está instalada, simplemente se omite ese backend; el léxico
básico (palabras positivas/negativas) siempre funciona.
"""
from __future__ import annotations

import logging
from typing import Dict

logger = logging.getLogger(__name__)

PALABRAS_POSITIVAS = ['bueno', 'excelente', 'perfecto', 'genial', 'bien',
                      'acepto', 'me gusta', 'interesa']
PALABRAS_NEGATIVAS = ['no', 'malo', 'terrible', 'rechazo', 'no me gusta',
                      'no interesa', 'después', 'pero']

# --- Carga perezosa/opcional de backends -----------------------------------
try:
    from textblob import TextBlob
    _TEXTBLOB = True
except Exception:                       # pragma: no cover
    _TEXTBLOB = False

_bert_pipeline = None
try:                                    # pragma: no cover
    import ssl
    import urllib3
    from transformers import pipeline

    ssl._create_default_https_context = ssl._create_unverified_context
    urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
    _bert_pipeline = pipeline(
        "sentiment-analysis",
        model="nlptown/bert-base-multilingual-uncased-sentiment",
        return_all_scores=True,
    )
    _BERT = True
except Exception:
    _BERT = False

_BERT_STAR_MAP = {'1 star': -1, '2 stars': -0.5, '3 stars': 0,
                  '4 stars': 0.5, '5 stars': 1}


def available_backends() -> Dict[str, bool]:
    """Estado de los backends, útil para imprimir al inicio."""
    return {"textblob": _TEXTBLOB, "bert": _BERT}


def analyze(text: str) -> Dict[str, float]:
    """Devuelve un dict de scores de sentimiento por backend disponible."""
    sentiments: Dict[str, float] = {}
    text_lower = text.lower()

    # 1) Léxico básico (siempre disponible)
    score_pos = sum(2 for w in PALABRAS_POSITIVAS if w in text_lower)
    score_neg = sum(2 for w in PALABRAS_NEGATIVAS if w in text_lower)
    if score_pos > score_neg:
        sentiments['basic'] = min(0.8, score_pos * 0.15)
    elif score_neg > score_pos:
        sentiments['basic'] = max(-0.8, -score_neg * 0.15)
    else:
        sentiments['basic'] = 0.0

    # 2) TextBlob (opcional)
    if _TEXTBLOB:
        try:
            sentiments['textblob'] = TextBlob(text).sentiment.polarity
        except Exception:
            sentiments['textblob'] = 0.0

    # 3) BERT (opcional)
    if _BERT and _bert_pipeline is not None:
        try:
            result = _bert_pipeline(text[:512])
            total = 0.0
            for item in result:
                total += _BERT_STAR_MAP.get(item['label'], 0) * item['score']
            sentiments['bert'] = total
        except Exception:
            sentiments['bert'] = 0.0

    return sentiments


def average(text: str) -> float:
    """Sentimiento promedio (media de todos los backends)."""
    scores = analyze(text)
    return sum(scores.values()) / len(scores) if scores else 0.0

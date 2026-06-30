# -*- coding: utf-8 -*-
"""
Detección de ofertas y decisión del cliente.

Tres responsabilidades:
  * find_offer_position(messages)      -> ¿en qué mensaje del bot está la oferta?
  * classify_client_message(message)   -> ¿este mensaje acepta o rechaza?
  * evaluate_client_response(...)       -> decisión final + confianza tras la oferta

Toda la antigua cadena `if/elif` vive ahora en patterns.py como datos; aquí solo
está el algoritmo de scoring, que recorre esas tablas.
"""
from __future__ import annotations

import logging
import re
from functools import lru_cache
from typing import Dict, List, Optional, Tuple

import pandas as pd

from . import patterns as P
from . import sentiment
from .config import (ACCEPTANCE_CONFIDENCE, FINANCIAL_VALIDATION_FROM,
                     MIN_FINANCIAL_INDICATORS, MIN_FLOW_VARIABLES,
                     OFFER_SCORE_THRESHOLD, REMITENTE_BOT, REMITENTE_CLIENTE)

logger = logging.getLogger(__name__)

Message = Dict[str, object]


# --- Compilación cacheada de regex -----------------------------------------
@lru_cache(maxsize=2048)
def _rx(pattern: str) -> re.Pattern:
    return re.compile(pattern, re.IGNORECASE)


def _first_match_score(text: str, rules) -> Tuple[int, Optional[str]]:
    """Primera regla que coincide gana. Devuelve (score, label|None)."""
    for rule in rules:
        pattern, score = rule[0], rule[1]
        if _rx(pattern).search(text):
            label = rule[2] if len(rule) > 2 else None
            return score, label
    return 0, None


def _sum_all_matches(text: str, rules) -> int:
    """Suma el score de TODAS las reglas que coinciden."""
    return sum(score for pattern, score in rules if _rx(pattern).search(text))


def _count_matches(text: str, patterns: List[str]) -> int:
    return sum(1 for pat in patterns if _rx(pat).search(text))


def _score_bot_message(text: str) -> int:
    """Calcula el score de oferta de un único mensaje del bot."""
    # PASO 1: oferta específica (primera que coincide). Si no, frase motivacional.
    score, label = _first_match_score(text, P.OFFER_RULES)
    if label:
        logger.info(label)
    else:
        mot_score, _ = _first_match_score(text, P.MOTIVATIONAL_PATTERNS)
        score += mot_score

    # PASO 2/3: urgencia y elementos del flujo (todos los que coincidan suman)
    score += _sum_all_matches(text, P.URGENCY_PATTERNS)
    score += _sum_all_matches(text, P.FLOW_ELEMENTS)

    # PASO 4: variables de plantilla
    var_count = _count_matches(text, P.FLOW_VARIABLES)
    if var_count >= MIN_FLOW_VARIABLES:
        score += var_count * 2
        logger.info("VARIABLES DEL FLUJO: %d", var_count)

    # PASO 5: validación financiera (solo si el score ya es alto)
    if score >= FINANCIAL_VALIDATION_FROM:
        fin_count = _count_matches(text, P.FINANCIAL_PATTERNS)
        if fin_count >= MIN_FINANCIAL_INDICATORS:
            score += fin_count * 2
            logger.info("Oferta confirmada con %d indicadores financieros", fin_count)
        else:
            score = max(3, score // 2)
            logger.info("Score reducido por pocos indicadores financieros")

    return score


def _is_false_positive(text: str) -> bool:
    return any(_rx(pat).search(text) for pat in P.FALSE_POSITIVE_PATTERNS)


def find_offer_position(messages: List[Message]) -> Tuple[Optional[int], Optional[str]]:
    """
    Recorre los mensajes del bot y devuelve (índice_de_la_mejor_oferta, "oferta")
    o (None, None) si no se detectó ninguna.
    """
    candidates = []
    for i, msg in enumerate(messages):
        if msg.get('remitente') != REMITENTE_BOT:
            continue

        text = str(msg.get('mensaje', '')).lower()
        score = _score_bot_message(text)

        if _is_false_positive(text):
            logger.info("Mensaje filtrado como falso positivo")
            continue

        if score >= OFFER_SCORE_THRESHOLD:
            candidates.append((i, score))
            logger.info("OFERTA CONFIRMADA v2.7: posición %d, score %d", i, score)

    if not candidates:
        logger.warning("No se detectó ninguna oferta financiera v2.7")
        return None, None

    best_pos, best_score = max(candidates, key=lambda c: c[1])
    logger.info("MEJOR OFERTA v2.7: score %d en posición %d", best_score, best_pos)
    return best_pos, "oferta"


def classify_client_message(message) -> Tuple[int, bool, str]:
    """
    Clasifica un mensaje del cliente como aceptación/rechazo.
    Devuelve (score, es_aceptacion, motivo).
    """
    if pd.isna(message) or str(message).strip() == '':
        return 0, False, "Mensaje vacío"

    text = str(message).lower().strip()
    score, is_acceptance, reason = 0, False, ""

    # Aceptación: nos quedamos con la confianza más alta
    best_acc = 0
    for pattern, confidence in P.ACCEPTANCE_PATTERNS:
        if confidence > best_acc and _rx(pattern).search(text):
            best_acc = confidence
            score, is_acceptance = confidence, True
            reason = f"Aceptación v2.7: '{pattern}' (confianza: {confidence})"

    # Rechazo: nos quedamos con el rechazo más fuerte
    best_rej = 0
    for pattern, confidence in P.REJECTION_PATTERNS:
        if abs(confidence) > best_rej and _rx(pattern).search(text):
            best_rej = abs(confidence)
            score, is_acceptance = confidence, False
            reason = f"Rechazo v2.7: '{pattern}' (confianza: {abs(confidence)})"

    # Empujón por sentimiento
    try:
        avg = sentiment.average(text)
        boost = int(avg * 15)
        if boost:
            score += boost
            reason += f" | Sentimiento: {avg:.2f} (boost: {boost})"
    except Exception:
        pass

    return score, is_acceptance, reason


def _bot_confirmation_after(messages: List[Message], offer_position: int
                            ) -> Optional[Tuple[int, bool, str]]:
    """Detecta la confirmación automática del bot tras la oferta."""
    confirms = [
        (r'en\s*los\s*próximos\s*días\s*aplicaremos\s*tu\s*solicitud', 100,
         "Confirmación automática: Bot confirmó aplicación de oferta"),
        (r'perfecto.*aplicaremos', 98,
         "Confirmación automática: Bot confirmó con Perfecto"),
        (r'¡perfecto!.*en\s*los\s*próximos\s*días', 100,
         "Confirmación automática: ¡Perfecto! en los próximos días"),
    ]
    for i, msg in enumerate(messages):
        if i <= offer_position or msg.get('remitente') != REMITENTE_BOT:
            continue
        bot_text = str(msg.get('mensaje', '')).lower()
        for pattern, score, reason in confirms:
            if _rx(pattern).search(bot_text):
                logger.info("CONFIRMACIÓN DEL BOT DETECTADA v2.7")
                return score, True, reason
    return None


def evaluate_client_response(messages: List[Message], offer_position: Optional[int],
                             offer_type: Optional[str] = None) -> Tuple[int, bool, str]:
    """Decisión final del cliente tras la oferta: (score, aceptó, motivo)."""
    if offer_position is None:
        return 0, False, "No se detectó oferta financiera real"

    confirmation = _bot_confirmation_after(messages, offer_position)
    if confirmation:
        return confirmation

    client_after = [m for i, m in enumerate(messages)
                    if i > offer_position and m.get('remitente') == REMITENTE_CLIENTE]
    if not client_after:
        return 0, False, "Cliente no respondió después de la oferta"

    best_score, final_reason, accepted = 0, "", False
    for msg in client_after:
        score, is_acc, reason = classify_client_message(msg['mensaje'])
        if abs(score) > abs(best_score):
            best_score = score
            final_reason = reason
            accepted = is_acc and score > ACCEPTANCE_CONFIDENCE

    return best_score, accepted, final_reason

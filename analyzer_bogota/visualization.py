# -*- coding: utf-8 -*-
"""Render de la conversación como 'guión' legible con etiquetas."""
from __future__ import annotations

import re
from functools import lru_cache
from typing import Dict, List, Optional

from . import patterns as P
from .offer_detection import find_offer_position

Message = Dict[str, object]

_FIN_PATTERNS = [
    r'producto.*\d+', r'saldo.*\$[\d,\.]+', r'cuota.*\$[\d,\.]+', r'tasa.*\d+%',
    r'plazo.*\d+.*mes', r'pago.*requerido.*\$[\d,\.]+', r'beneficio.*\$[\d,\.]+',
    r'\[saldo_total\]', r'\[cuota_nueva\]',
]
_QUESTION = r'¿estás.*de.*acuerdo.*con.*las.*nuevas.*condiciones.*de.*tu.*producto'
_RESP_OK = ['sí, estoy de acuerdo', 'si, estoy de acuerdo', 'acepto', 'aceptar',
            'me interesa', 'de acuerdo', 'perfecto', 'aplicar oferta', 'confirmo', 'ok', 'okay']
_RESP_NUM = ['24', '36', '48', '60', '72']
_RESP_NO = ['no', 'después', 'pensarlo', 'tal vez']


@lru_cache(maxsize=1024)
def _rx(pattern: str) -> re.Pattern:
    return re.compile(pattern, re.IGNORECASE)


def _classify_line(mensaje: str, low: str, i: int, icono: str,
                   offer_position: Optional[int]) -> str:
    """Devuelve la línea ya etiquetada según lo que sea el mensaje."""
    is_question = bool(_rx(_QUESTION).search(low))
    is_specific = any(_rx(p).search(low) for p in P.SPECIFIC_OFFER_PATTERNS)

    if is_question:
        return f"{icono} [{i:02d}]: {mensaje}  📋 [PREGUNTA SOBRE OFERTA]"

    if is_specific:
        fin = sum(1 for p in _FIN_PATTERNS if _rx(p).search(low))
        tag = "⭐ [OFERTA FINANCIERA v2.7]" if fin >= 2 else "💲 [INFORMACIÓN FINANCIERA]"
        return f"{icono} [{i:02d}]: {mensaje}  {tag}"

    if any(s in low for s in ['$', '%', 'cuota', 'tasa', 'saldo']):
        if any(_rx(p).search(low) for p in P.FALSE_POSITIVE_PATTERNS):
            return f"{icono} [{i:02d}]: {mensaje}  ⚠️ [FALSO POSITIVO FILTRADO]"
        return f"{icono} [{i:02d}]: {mensaje}  💲 [INFORMACIÓN FINANCIERA]"

    # Respuesta del cliente, relativa a la oferta
    if offer_position is not None and (i - 1) >= offer_position:
        is_plazo = bool(_rx(r'\b(\d{1,2}\s*meses?)\b').search(low)) or low in _RESP_NUM
        if any(p in low for p in _RESP_OK) or is_plazo:
            return f"{icono} [{i:02d}]: {mensaje}  ✅ [RESPUESTA A OFERTA v2.7]"
        if any(p in low for p in _RESP_NO):
            return f"{icono} [{i:02d}]: {mensaje}  ❌ [RECHAZO A OFERTA v2.7]"
        return f"{icono} [{i:02d}]: {mensaje}"

    if any(p in low for p in ['sí', 'acepto']) and offer_position is not None:
        return f"{icono} [{i:02d}]: {mensaje}  [ACEPTACIÓN PREVIA - NO FINANCIERA]"
    return f"{icono} [{i:02d}]: {mensaje}"


def build_conversation_script(messages: List[Message], conversation_id=None,
                              offer_type=None, numero_celular=None) -> str:
    """Construye el guión teatral de la conversación."""
    lines = ["=== 💬 CONVERSACIÓN COMPLETA v2.7 ==="]
    lines.append(f"📊 Inicio: {messages[0]['fecha_envio'] if messages else 'N/A'}")
    lines.append(f"📊 Total mensajes: {len(messages)}")
    if conversation_id:
        lines.append(f"🆔 ID Conversación: {conversation_id}")
    lines.append("")
    if numero_celular:
        lines.append(f"📱 Número Celular: {numero_celular}")
    lines.append("")
    lines.append("=== 🎬 DESARROLLO DE LA CONVERSACIÓN ===")

    offer_position, _ = find_offer_position(messages)

    for i, msg in enumerate(messages):
        is_bot = msg.get('remitente') == 'Bot'
        icono = "🤖" if is_bot else "👤"
        mensaje = str(msg.get('mensaje', ''))[:800]
        low = mensaje.lower()

        if offer_position is not None and (i - 1) == offer_position:
            etiqueta = "🤖 BOT" if is_bot else "👤 CLIENTE"
            lines.append(f"{icono} {etiqueta}: {mensaje}  ⭐ [OFERTA FINANCIERA v2.7]")
        else:
            lines.append(_classify_line(mensaje, low, i, icono, offer_position))

    lines.append("")
    lines.append("=== 🎯 FIN DE CONVERSACIÓN v2.7 ===")
    return "\n".join(lines)

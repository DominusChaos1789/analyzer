# -*- coding: utf-8 -*-
"""
Extracción de campos del acuerdo a partir del texto de la conversación.

`extract_fields(texto)` divide la conversación en fragmentos (BOT / CLIENTE),
detecta el tipo de negociación y extrae, por obligación: cédula, tasa, plazo,
fecha de pago, cuota, abono y los mensajes de oferta/aceptación.

⚠️ Muchas regex aquí son aproximadas (reconstruidas desde video). Las secciones
CUOTA/ABONO/CÉDULA/OBLIGACIONES son las menos legibles del original.
"""
from __future__ import annotations

import re
from functools import lru_cache
from typing import Dict, List, Optional

import pandas as pd

from . import patterns as P

ICON_CLIENTE = "👤"
ICON_BOT = "🤖"


@lru_cache(maxsize=2048)
def _rx(pattern: str, ignorecase: bool = True) -> re.Pattern:
    return re.compile(pattern, re.IGNORECASE if ignorecase else 0)


# ---------------------------------------------------------------------------
# División en fragmentos
# ---------------------------------------------------------------------------
def _split_into_fragments(texto: str) -> List[str]:
    """Toma la última sesión con aceptación y la parte en fragmentos BOT/CLIENTE."""
    texto_completo = str(texto)

    sesiones = re.split(
        r'(?i)(?=🤖\s*BOT\s*\[\d+\][^\n]*se han agrupado tus productos en mora)',
        texto_completo,
    )
    validas = [
        s for s in sesiones
        if _rx(r'👤\s*CLIENTE\s*\[\d+\]\s*:\s*(?:si,?\s*estoy\s*de\s*acuerdo|si\s*acepto|acepto).*👤\s*\[RESPUESTA').search(s)
    ]
    texto_completo = validas[-1] if validas else sesiones[-1]

    fragmentos = re.split(r'(?=🤖\s*BOT\s*\[\d+\]|👤\s*CLIENTE\s*\[\d+\])', texto_completo)
    fragmentos = [f.strip() for f in fragmentos if f.strip()]
    return fragmentos or [texto_completo]


def _is_asesor_fragment(t: str) -> bool:
    """¿El fragmento es del asesor (frases de formalización)?"""
    return bool(_rx(
        r'para\s+formalizar\s+la\s+gesti[oó]n\s+de\s+recuperaci[oó]n|'
        r'te\s+confirmo\s+que\s+la\s+alternativa\s+a\s+aplicar\s+es|'
        r'solicitud\s+de\s+(?:ampliaci[oó]n|consolidaci[oó]n|novaci[oó]n)\s+(?:de\s+plazo\s+)?para\s+(?:el\s+)?'
    ).search(t))


# ---------------------------------------------------------------------------
# Detección del tipo de negociación
# ---------------------------------------------------------------------------
def _detect_negotiation_type(t: str) -> str:
    for rule in P.NEGOTIATION_TYPE_RULES:
        if len(rule) == 3 and rule[2] == "regex":
            if _rx(rule[0]).search(t):
                return rule[1]
        else:
            needle, tipo = rule[0], rule[1]
            if needle in t:
                return tipo
    return ""


# ---------------------------------------------------------------------------
# Extractores de campos individuales
# ---------------------------------------------------------------------------
def _extract_obligaciones(t: str) -> List[str]:
    obligaciones: List[str] = []

    def add_from(pattern, group=1, group0=False):
        m = _rx(pattern).search(t)
        if m:
            obligaciones.extend(re.findall(r'\d{3,4}', m.group(0 if group0 else group)))

    add_from(r'productos[^\(]*\((\([^\)]*\)|[^\)]*)\)')
    add_from(r'consolidaci[óo]n para (?:tus?\s+)?productos?\s+([\d\s\-&y]+)')
    add_from(r'especial\s*:\s*([^\n]*)')

    m = _rx(r'(?:producto|cr[eé]dito|tarjeta)\s+terminado\s+en\s+\[?(\d{3,4})\]?').search(t)
    if m:
        obligaciones.append(m.group(1))

    if not obligaciones:
        m = _rx(r'producto\s*[:\*\[]+\s*(\d{3,4})').search(t)
        if m:
            obligaciones.append(m.group(1))

    obligaciones = list(dict.fromkeys(obligaciones))
    return obligaciones or [""]


def _extract_cedula(t: str) -> List[str]:
    cedula: List[str] = []
    m = _rx(r'Número:\s*\*?(\d+)\*?').search(t)
    if m:
        cedula.append(m.group(1))
    cedula = list(dict.fromkeys(cedula))
    return cedula or [""]


def _extract_tasa(t: str) -> str:
    for pattern in (
        r'tasa\s+(?:actual|nueva|ponderada)\s*[:\*]+\s*\*?\s*(\d+(?:\.\d+)?)\s*%',
        r'tasa\s+del\s+(\d+(?:\.\d+)?)\s*%',
        r'reducci[oó]n\s+del\s+\*?(\d+(?:\.\d+)?)\s*%\*?',
        r'tasa\s+de\s+inter[eé]s\s+(?:al\s+|de\s+)?\*?(\d+(?:\.\d+)?)\s*%\*?',
    ):
        m = _rx(pattern).search(t)
        if m:
            return f"{m.group(1)}%"
    return ""


def _extract_plazo(t: str, fragmentos: List[str], i: int) -> str:
    # Último plazo elegido por el cliente con etiqueta (gana el último)
    plazo_match = None
    for frag in fragmentos[:i + 1]:
        m = _rx(r'👤\s*CLIENTE\s*\[\s*(\d+)\s*\]\s*:\s*(\d+)\s*meses?\s*✅\s*\[RESPUESTA\s*A\s*O').search(frag)
        if m:
            plazo_match = m
    if plazo_match:
        return f"{plazo_match.group(1)} meses"

    m = _rx(r'plazo\s+(?:estimado|nuevo)?\s*:?\s*\*?\s*(\d+)\s*meses?').search(t)
    return f"{m.group(1)} meses" if m else ""


def _extract_fecha_pago(fragmento: str) -> str:
    for pattern in (
        r'\*?\s*fecha\s*(?:de|del|l[ií]mite)?\s*(?:de\s+)?pago\s*(?:requerid[oa])?\s*\*?\s*:?\s*[^0-9A-Z]*([0-3]?\d[A-Z]{3}\d{4})',
        r'(?:antes\s+del|v[aá]lida)?\s+hasta\s+(?:el\s+)?([0-3]?\d[A-Z]{3}\d{4})',
        r'\*?\s*fecha\s*(?:de|del|l[ií]mite)?\s*(?:de\s+)?pago\s*(?:requerid[oa])?\s*\*?\s*:?\s*(\d{1,2}-[A-Za-z]{3}-\d{2,4})',
        r'(?:pago|fecha|plazo|requerid[oa]|l[ií]mite)[^0-9]{0,30}(\d{1,2}-[A-Za-z]{3}-\d{2,4})',
        r'(?:pago|fecha|plazo|requerid[oa]|l[ií]mite|más\s+tardar)[^0-9]{0,30}\[?(\d{1,2}/\d{2}/\d{4})\]?',
        r'(?:pago|fecha|plazo|requerid[oa]|l[ií]mite|más\s+tardar)[^0-9]{0,40}(\d{1,2}\s+de\s+[A-Za-zéíóúñ]+(?:\s+de\s+\d{4}))',
    ):
        m = _rx(pattern).search(fragmento)
        if m:
            return m.group(1)
    return ""


def _extract_cuota(t: str) -> str:
    for pattern in (
        r'cuota\s+nueva\s*[:\*]?\s*\$?\s*([\d\.]+(?:,\d{2,3})?)',
        r'cuota\s+(?:aproximada|mensual|proyectada)\s*(?:ser[áa])?\s*(?:de\s+)?(?:aproximadamente\s+)?\$?\s*([\d\.]+(?:,\d{2,3})?)',
        r'cuota\s*(?:de\s+)?\$?\s*([\d\.]+(?:,\d{2,3})?)',
    ):
        m = _rx(pattern).search(t)
        if m:
            return f"${m.group(1)}"
    return ""


def _extract_abono(t: str) -> str:
    for pattern in (
        r'pago\s+requerido\s*\*?:?\*?\s*\$?\s*([\d\.]+(?:,\d{2})?)',
        r'abono\s+(?:inicial\s+)?requerido\s*:?\s*\$?\s*([\d\.]+(?:,\d{2})?)',
    ):
        m = _rx(pattern).search(t)
        if m:
            return m.group(1)
    return ""


# ---------------------------------------------------------------------------
# Selección del mensaje de oferta / aceptación
# ---------------------------------------------------------------------------
def _select_offer_message(fragmento: str, fragmentos: List[str], i: int,
                          usadas: set) -> str:
    """Elige el mejor mensaje de oferta sin reutilizar fragmentos (5 prioridades)."""
    tag_resp = r'⭐\s*\[RESPUESTA\s*A\s*OFERTA\s*v2\.7\]'
    tag_oferta = r'⭐\s*\[OFERTA FINANCIERA v2\.7\]'
    tag_info = r'🤖\s*\[INFORMACIÓN FINANCIERA\]'
    asesor = r'para\s+formalizar|te\s+confirmo|solicitud\s+de\s+(?:ampliaci[oó]n|consolidaci[oó]n|novaci[oó]n)'

    # Prioridad 1: el fragmento actual
    if _rx(tag_resp).search(fragmento) and i not in usadas:
        usadas.add(i)
        return fragmento.strip()

    # Prioridades 2-5: buscar hacia atrás, sin reutilizar
    searches = [
        (tag_resp, asesor),
        (tag_oferta, r'pago\s+requerido|cuota\s+nueva|saldo|producto'),
        (tag_info, r'pago\s+requerido|cuota\s+nueva|pago\s+m[ií]nimo\s+en\s+mora'),
        (tag_oferta, None),
    ]
    for tag, extra in searches:
        for j, frag in enumerate(fragmentos[:i + 1]):
            if j in usadas:
                continue
            if _rx(tag).search(frag) and (extra is None or _rx(extra).search(frag)):
                usadas.add(j)
                return frag.strip()
    return ""


def _select_acceptance_message(fragmentos: List[str], i: int) -> str:
    """Aceptación del cliente: primero hacia adelante, luego hacia atrás."""
    acc = r'👤\s*CLIENTE\s*\[\s*\d+\s*\]\s*:\s*(?:s[ií]\s*acepto|acepto|me\s+interesa|s[ií],?\s*estoy\s*de\s*acuerdo)'
    for frag in fragmentos[i + 1:]:
        if _rx(acc).search(frag):
            return frag.strip()
    for frag in reversed(fragmentos[:i]):
        if _rx(acc).search(frag):
            return frag.strip()
    return ""


def _new_row(tipo, obligacion, tasa, plazo, fecha, cuota, abono,
             mensaje_oferta, mensaje_aceptacion, cedula) -> Dict:
    return {
        "tipo_negociacion": tipo,
        "obligaciones": obligacion,
        "tasa": tasa,
        "plazo": plazo,
        "fecha_pago": fecha,
        "cuota_proyectada": cuota,
        "abono": abono,
        "mensaje_oferta": mensaje_oferta,
        "mensaje_aceptacion": mensaje_aceptacion,
        "consumidor_id": cedula,
    }


# ---------------------------------------------------------------------------
# Punto de entrada
# ---------------------------------------------------------------------------
def extract_fields(texto) -> List[Dict]:
    """Extrae una fila por obligación negociada en la conversación."""
    if pd.isna(texto):
        return []

    fragmentos = _split_into_fragments(texto)
    resultados: List[Dict] = []
    novacion: Optional[Dict] = None
    usadas: set = set()

    for i, fragmento in enumerate(fragmentos):
        t = fragmento.lower()

        if fragmento.startswith(ICON_CLIENTE) and not _is_asesor_fragment(t):
            continue

        tipo = _detect_negotiation_type(t)

        obligaciones = _extract_obligaciones(t)
        cedula = _extract_cedula(t)
        tasa = _extract_tasa(t)
        plazo = _extract_plazo(t, fragmentos, i)
        fecha_pago = _extract_fecha_pago(fragmento)
        cuota = _extract_cuota(t)
        abono = _extract_abono(t)
        mensaje_oferta = _select_offer_message(fragmento, fragmentos, i, usadas)
        mensaje_aceptacion = _select_acceptance_message(fragmentos, i)

        # Caso especial: Novación (se acumula y se resuelve al final del bloque)
        if tipo == P.TIPO_NOVACION:
            if novacion is None:
                novacion = _new_row(tipo, obligaciones, tasa, "", "", "", "",
                                    fragmento.strip(), "", cedula)
            else:
                if tasa:
                    novacion["tasa"] = tasa
                if obligaciones and obligaciones != [""]:
                    novacion["obligaciones"] = obligaciones
            continue

        if novacion is not None:
            for o in novacion["obligaciones"]:
                resultados.append({**novacion, "obligaciones": o})
            novacion = None

        if not tipo:
            continue

        # Expansión a filas: una por obligación (reemplaza filas previas de la misma)
        for o in obligaciones:
            resultados = [r for r in resultados if r["obligaciones"] != o]
            resultados.append(_new_row(tipo, o, tasa, plazo, fecha_pago, cuota,
                                       abono, mensaje_oferta, mensaje_aceptacion, cedula))

    # Novación pendiente sin resolver
    if novacion is not None:
        for o in novacion["obligaciones"]:
            resultados.append({**novacion, "obligaciones": o})

    return _keep_last_acceptance(resultados)


def _keep_last_acceptance(resultados: List[Dict]) -> List[Dict]:
    """Si hay filas con aceptación explícita, conserva la última por obligación."""
    filtrados: Dict[str, Dict] = {}
    for r in resultados:
        clave = r["obligaciones"]
        if not clave:
            continue
        if r["mensaje_aceptacion"] and "acepto" in r["mensaje_aceptacion"].lower():
            filtrados[clave] = r
    return list(filtrados.values()) if filtrados else resultados

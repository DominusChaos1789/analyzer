# -*- coding: utf-8 -*-
"""Punto de entrada: `python -m analyzer_bogota`."""
from __future__ import annotations

import logging

from . import sentiment
from .analyzer import ContextualAnalyzer


def _configure_logging() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(levelname)s - %(message)s',
        handlers=[
            logging.FileHandler('analyzer.log', encoding='utf-8'),
            logging.StreamHandler(),
        ],
    )


def main():
    _configure_logging()
    print("🔥 === SISTEMA DE ANÁLISIS CONTEXTUAL v2.7 (refactor modular) ===")
    backends = sentiment.available_backends()
    print(f"🔧 Backends NLP: TextBlob={backends['textblob']} BERT={backends['bert']}")
    print("=" * 70)

    analyzer = ContextualAnalyzer()
    try:
        return analyzer.run()
    except Exception as e:
        logging.error("Error en función principal v2.7: %s", e)
        print(f"❌ Error en función principal v2.7: {e}")
        return None, None


if __name__ == "__main__":
    main()

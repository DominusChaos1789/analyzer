# analyzer_bogota

Refactor modular y legible de `Analyzer_Banco_Bogota.py` (el script reconstruido
desde el video). **Mismo comportamiento, estructura más limpia.**

Analiza conversaciones de WhatsApp de cobranza del Banco de Bogotá: detecta la
oferta financiera, decide si el cliente la aceptó, extrae los campos del acuerdo
y genera un reporte en Excel.

## Estructura

| Módulo | Responsabilidad |
|---|---|
| `config.py` | Umbrales, índices de columnas del Excel, rutas |
| `patterns.py` | **Todas** las tablas de regex/scores como datos (antes eran `if/elif`) |
| `sentiment.py` | Sentimiento (léxico + TextBlob/BERT opcionales) |
| `offer_detection.py` | Scoring de ofertas, clasificación aceptación/rechazo, confirmación del bot |
| `field_extraction.py` | Cédula, tasa, plazo, fecha, cuota, abono, tipo de negociación |
| `visualization.py` | "Guión" legible de la conversación con etiquetas |
| `reporting.py` | Estadísticas + exportación a Excel multi‑hoja |
| `analyzer.py` | `ContextualAnalyzer`: orquesta todo |
| `__main__.py` | Punto de entrada |

## Uso

```bash
python -m analyzer_bogota                 # usa la ruta por defecto de config.py
```

```python
from analyzer_bogota import ContextualAnalyzer

analyzer = ContextualAnalyzer()
df, output_file = analyzer.run("ruta/al/archivo.xlsx")
```

## Qué cambió respecto al original (optimización)

- **Data‑driven**: la cadena gigante `if/elif` de detección de ofertas (~50 ramas)
  es ahora una tabla `OFFER_RULES = [(regex, score, label), ...]`. Cambiar una
  oferta = editar una fila.
- **Regex compiladas y cacheadas** (`functools.lru_cache`) en vez de recompilar
  en cada mensaje.
- **Funciones cortas con una sola responsabilidad** (`_extract_tasa`,
  `_extract_plazo`, `_select_offer_message`, …) en lugar de un método de ~500 líneas.
- **Constantes con nombre** (umbrales, columnas) en `config.py`, sin números mágicos.
- **Sin duplicación**: la construcción de filas/dicts y la escritura de hojas Excel
  están factorizadas en helpers.

## ⚠️ Advertencia

Las expresiones regulares provienen de una **reconstrucción aproximada desde un
video**. La lógica es fiel, pero los patrones exactos (sobre todo en
`field_extraction.py`: cuota/abono/cédula/obligaciones) deben verificarse contra
el original antes de usar en producción.

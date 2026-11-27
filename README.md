# Presupuestos REA – Catálogo comparativo de válvulas

Extrae las válvulas de plomería de **Cemaco** (VTEX) y **EPA** (Magento) en Guatemala
y genera `catalogo_valvulas_comparativo.xlsx` con las pestañas `Consolidado`, `Cemaco` y `EPA`.

## Estructura
```
main.py              # orquestador / CLI
processing.py        # limpieza, filtrado, duplicados y exportación Excel
scrapers/base.py     # utilidades (User-Agent, pausas 2-4 s, parseo de precios)
scrapers/cemaco.py   # API VTEX -> intercepción de red -> DOM
scrapers/epa.py      # GraphQL Magento -> DOM
requirements.txt
```

## Instalación y ejecución
```bash
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
playwright install chromium
python main.py                 # ambos proveedores
python main.py --only epa      # solo uno
python main.py --headed        # ver el navegador
```

## Notas
- Pausas aleatorias de 2–4 s entre páginas y User-Agent de Chrome.
- Cada producto/página va en `try/except`; los fallos se registran con `logging`.
- Los endpoints (VTEX `search` y Magento `/graphql`) y los selectores CSS pueden
  cambiar; si un sitio devuelve 0 resultados ajusta `SEARCH_TERMS`/selectores en `scrapers/`.
- Úsalo con moderación y respetando los términos de uso de cada sitio.

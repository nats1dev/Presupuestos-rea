"""Punto de entrada: scrapea Cemaco y EPA y genera el Excel comparativo."""
import argparse
import logging
import sys

from playwright.sync_api import sync_playwright

from processing import build_dataframe, export_excel
from scrapers import cemaco, epa
from scrapers.base import new_context

OUTPUT = "catalogo_valvulas_comparativo.xlsx"


def main() -> int:
    ap = argparse.ArgumentParser(description="Catálogo comparativo de válvulas (Cemaco vs EPA)")
    ap.add_argument("--only", choices=["cemaco", "epa"], help="Ejecutar solo un proveedor")
    ap.add_argument("--headed", action="store_true", help="Mostrar el navegador")
    ap.add_argument("--output", default=OUTPUT, help="Archivo Excel de salida")
    args = ap.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
    scrapers = {"cemaco": cemaco.scrape, "epa": epa.scrape}
    if args.only:
        scrapers = {args.only: scrapers[args.only]}

    rows = []
    with sync_playwright() as pw:
        browser, context = new_context(pw, headless=not args.headed)
        try:
            for name, fn in scrapers.items():
                logging.info("=== Iniciando %s ===", name.upper())
                rows.extend(fn(context))
        finally:
            browser.close()

    df = build_dataframe(rows)
    if df.empty:
        logging.error("No se obtuvo ningún producto; no se genera el Excel.")
        return 1
    export_excel(df, args.output)
    return 0


if __name__ == "__main__":
    sys.exit(main())

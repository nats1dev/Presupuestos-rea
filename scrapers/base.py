"""Utilidades compartidas por los scrapers."""
import logging
import random
import re
import time
from typing import Optional

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
)

COLUMNS = [
    "Proveedor", "SKU", "Nombre", "Marca", "Precio Regular",
    "Precio Oferta", "Disponibilidad", "URL",
]

log = logging.getLogger("scraper")


def pause(lo: float = 2.0, hi: float = 4.0) -> None:
    """Pausa aleatoria entre páginas (respeto al servidor)."""
    time.sleep(random.uniform(lo, hi))


def parse_price(value) -> Optional[float]:
    """Convierte 'Q1,234.50', 1234.5 o '1.234,50' a float. None si no es válido."""
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return float(value) if value > 0 else None
    txt = re.sub(r"[^\d.,]", "", str(value))
    if not txt:
        return None
    if "," in txt and "." in txt:
        # El último separador es el decimal.
        if txt.rfind(",") > txt.rfind("."):
            txt = txt.replace(".", "").replace(",", ".")
        else:
            txt = txt.replace(",", "")
    elif "," in txt:
        # '1,234' (miles) vs '12,50' (decimal)
        txt = txt.replace(",", "" if re.fullmatch(r"\d{1,3}(,\d{3})+", txt) else ".")
    try:
        v = float(txt)
    except ValueError:
        return None
    return v if v > 0 else None


def new_context(playwright, headless: bool = True):
    """Crea navegador y contexto con User-Agent realista y locale guatemalteco."""
    browser = playwright.chromium.launch(headless=headless)
    context = browser.new_context(
        user_agent=USER_AGENT, locale="es-GT", viewport={"width": 1366, "height": 900}
    )
    return browser, context

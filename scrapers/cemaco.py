"""Scraper de Cemaco (VTEX).

Estrategia (de más a menos robusta):
1. API pública de búsqueda de VTEX ejecutada desde el propio navegador
   (`/api/catalog_system/pub/products/search`), que devuelve JSON limpio.
2. Intercepción de respuestas JSON de red mientras se navega la categoría.
3. Selectores CSS sobre las tarjetas de producto (último recurso).
"""
from urllib.parse import quote

from .base import COLUMNS, log, parse_price, pause

BASE = "https://www.cemaco.com"
SEARCH_TERMS = ["valvula", "llave de paso", "valvula check", "valvula de esfera"]
PAGE_SIZE = 50          # VTEX permite hasta 50 por petición
MAX_ITEMS = 2400        # VTEX limita _to a 2500 por consulta
LISTING_URLS = [        # Listados HTML usados por los métodos de respaldo
    f"{BASE}/valvula?map=ft",
    f"{BASE}/valvulas?map=ft",
]

_FETCH_JS = """async (url) => {
    const r = await fetch(url, {headers: {'Accept': 'application/json'}});
    if (!r.ok && r.status !== 206) return {status: r.status, data: []};
    return {status: r.status, data: await r.json()};
}"""


def _from_vtex_product(p: dict) -> dict:
    """Convierte un producto del JSON de VTEX a nuestro esquema."""
    item = (p.get("items") or [{}])[0]
    seller = next((s for s in item.get("sellers", []) if s.get("sellerDefault")),
                  (item.get("sellers") or [{}])[0])
    offer = seller.get("commertialOffer", {})
    price, list_price = parse_price(offer.get("Price")), parse_price(offer.get("ListPrice"))
    regular = list_price or price
    sale = price if (price and regular and price < regular) else None
    link = p.get("link") or f"{BASE}/{p.get('linkText', '')}/p"
    if link.startswith("/"):
        link = BASE + link
    stock = offer.get("AvailableQuantity", 0) or 0
    return {
        "Proveedor": "CEMACO",
        "SKU": p.get("productReference") or item.get("itemId") or p.get("productId"),
        "Nombre": p.get("productName"),
        "Marca": p.get("brand"),
        "Precio Regular": regular,
        "Precio Oferta": sale,
        "Disponibilidad": "En stock" if stock > 0 else "Agotado",
        "URL": link.split("?")[0],
    }


def _via_api(page) -> list:
    rows = []
    for term in SEARCH_TERMS:
        start = 0
        while start < MAX_ITEMS:
            url = (f"/api/catalog_system/pub/products/search?ft={quote(term)}"
                   f"&_from={start}&_to={start + PAGE_SIZE - 1}")
            try:
                res = page.evaluate(_FETCH_JS, url)
            except Exception as exc:  # noqa: BLE001
                log.warning("CEMACO API falló (%s, offset %s): %s", term, start, exc)
                break
            data = res.get("data") or []
            if not data:
                break
            for p in data:
                try:
                    rows.append(_from_vtex_product(p))
                except Exception as exc:  # noqa: BLE001
                    log.warning("CEMACO producto omitido: %s", exc)
            log.info("CEMACO API '%s' offset %s -> %s productos", term, start, len(data))
            if len(data) < PAGE_SIZE:
                break
            start += PAGE_SIZE
            pause()
        pause()
    return rows


def _via_network_and_dom(page) -> list:
    """Respaldo: intercepta JSON de red y, si no hay, lee las tarjetas del DOM."""
    captured = []

    def on_response(resp):
        try:
            if "json" in (resp.headers.get("content-type") or "") and resp.status == 200:
                body = resp.json()
                if isinstance(body, list) and body and isinstance(body[0], dict) \
                        and "productName" in body[0]:
                    captured.extend(body)
        except Exception:  # noqa: BLE001
            pass

    page.on("response", on_response)
    rows = []
    for url in LISTING_URLS:
        for n in range(1, 60):
            try:
                page.goto(f"{url}&page={n}", wait_until="networkidle", timeout=60000)
                page.wait_for_timeout(1500)
                cards = page.query_selector_all(
                    "section.vtex-product-summary-2-x-container, [class*='productSummary']")
                before = len(rows)
                for c in cards:
                    try:
                        a = c.query_selector("a[href]")
                        name = c.query_selector("[class*='productBrand'], [class*='productName']")
                        price = c.query_selector("[class*='sellingPrice'], [class*='currencyContainer']")
                        if not (a and name):
                            continue
                        href = a.get_attribute("href")
                        rows.append({
                            "Proveedor": "CEMACO", "SKU": None,
                            "Nombre": name.inner_text().strip(), "Marca": None,
                            "Precio Regular": parse_price(price.inner_text()) if price else None,
                            "Precio Oferta": None, "Disponibilidad": "En stock",
                            "URL": (BASE + href if href.startswith("/") else href).split("?")[0],
                        })
                    except Exception as exc:  # noqa: BLE001
                        log.warning("CEMACO tarjeta omitida: %s", exc)
                if len(rows) == before:
                    break
                pause()
            except Exception as exc:  # noqa: BLE001
                log.warning("CEMACO página %s falló: %s", n, exc)
                break
    for p in captured:
        try:
            rows.append(_from_vtex_product(p))
        except Exception as exc:  # noqa: BLE001
            log.warning("CEMACO JSON interceptado omitido: %s", exc)
    return rows


def scrape(context) -> list:
    page = context.new_page()
    try:
        page.goto(BASE, wait_until="domcontentloaded", timeout=60000)
        page.wait_for_timeout(2000)
        rows = _via_api(page)
        if not rows:
            log.warning("CEMACO: la API no devolvió datos, usando respaldo de red/DOM")
            rows = _via_network_and_dom(page)
        log.info("CEMACO: %s registros crudos", len(rows))
        return rows
    except Exception as exc:  # noqa: BLE001
        log.error("CEMACO: error general: %s", exc)
        return []
    finally:
        page.close()


__all__ = ["scrape", "COLUMNS"]

"""Scraper de EPA (Magento / Adobe Commerce).

Estrategia:
1. GraphQL de Magento (`/graphql`) ejecutado desde el navegador: JSON limpio y
   paginación por `currentPage` hasta `total_pages`.
2. Respaldo: páginas de búsqueda HTML (`catalogsearch/result/?q=...&p=N`) con
   selectores CSS estándar de Magento.
"""
from .base import log, parse_price, pause

BASE = "https://gt.epaenlinea.com"
SEARCH_TERMS = ["valvula", "llave de paso"]
PAGE_SIZE = 48

_GQL = """
query ($q: String!, $page: Int!, $size: Int!) {
  products(search: $q, pageSize: $size, currentPage: $page) {
    page_info { total_pages }
    items {
      sku name url_key stock_status
      price_range { minimum_price {
        regular_price { value } final_price { value } } }
    }
  }
}"""

_FETCH_JS = """async ([query, variables]) => {
    const r = await fetch('/graphql', {method: 'POST',
        headers: {'Content-Type': 'application/json', 'Accept': 'application/json'},
        body: JSON.stringify({query, variables})});
    if (!r.ok) return {status: r.status};
    return {status: r.status, body: await r.json()};
}"""


def _from_gql(item: dict, suffix: str) -> dict:
    mp = (item.get("price_range") or {}).get("minimum_price") or {}
    regular = parse_price((mp.get("regular_price") or {}).get("value"))
    final = parse_price((mp.get("final_price") or {}).get("value"))
    regular = regular or final
    sale = final if (final and regular and final < regular) else None
    return {
        "Proveedor": "EPA",
        "SKU": item.get("sku"),
        "Nombre": item.get("name"),
        "Marca": None,  # Magento no expone la marca en este query por defecto
        "Precio Regular": regular,
        "Precio Oferta": sale,
        "Disponibilidad": "En stock" if item.get("stock_status") == "IN_STOCK" else "Agotado",
        "URL": f"{BASE}/{item.get('url_key')}{suffix}",
    }


def _via_graphql(page) -> list:
    rows = []
    for term in SEARCH_TERMS:
        current, total = 1, 1
        while current <= total:
            try:
                res = page.evaluate(
                    _FETCH_JS, [_GQL, {"q": term, "page": current, "size": PAGE_SIZE}])
                data = ((res.get("body") or {}).get("data") or {}).get("products")
                if not data:
                    log.warning("EPA GraphQL sin datos (%s p.%s, status %s)",
                                term, current, res.get("status"))
                    break
                total = data["page_info"]["total_pages"]
                for it in data["items"]:
                    try:
                        rows.append(_from_gql(it, ".html"))
                    except Exception as exc:  # noqa: BLE001
                        log.warning("EPA producto omitido: %s", exc)
                log.info("EPA GraphQL '%s' página %s/%s", term, current, total)
            except Exception as exc:  # noqa: BLE001
                log.warning("EPA GraphQL página %s falló: %s", current, exc)
                break
            current += 1
            pause()
        pause()
    return rows


def _via_dom(page) -> list:
    rows = []
    for term in SEARCH_TERMS:
        for n in range(1, 100):
            try:
                page.goto(f"{BASE}/catalogsearch/result/?q={term.replace(' ', '+')}&p={n}",
                          wait_until="domcontentloaded", timeout=60000)
                page.wait_for_timeout(1500)
                cards = page.query_selector_all("li.product-item, .product-item")
                if not cards:
                    break
                for c in cards:
                    try:
                        a = c.query_selector("a.product-item-link")
                        if not a:
                            continue
                        old = c.query_selector("[data-price-type='oldPrice'] .price")
                        final = c.query_selector("[data-price-type='finalPrice'] .price, .price")
                        regular = parse_price((old or final).inner_text()) if (old or final) else None
                        sale = parse_price(final.inner_text()) if (old and final) else None
                        brand = c.query_selector(".product-item-brand, .brand")
                        rows.append({
                            "Proveedor": "EPA",
                            "SKU": c.query_selector("[data-product-sku]") and
                                   c.query_selector("[data-product-sku]").get_attribute("data-product-sku"),
                            "Nombre": a.inner_text().strip(),
                            "Marca": brand.inner_text().strip() if brand else None,
                            "Precio Regular": regular, "Precio Oferta": sale,
                            "Disponibilidad": "Agotado" if c.query_selector(".out-of-stock, .unavailable")
                                              else "En stock",
                            "URL": a.get_attribute("href").split("?")[0],
                        })
                    except Exception as exc:  # noqa: BLE001
                        log.warning("EPA tarjeta omitida: %s", exc)
                if not page.query_selector("li.pages-item-next, a.action.next"):
                    break
                pause()
            except Exception as exc:  # noqa: BLE001
                log.warning("EPA página %s falló: %s", n, exc)
                break
    return rows


def scrape(context) -> list:
    page = context.new_page()
    try:
        page.goto(BASE, wait_until="domcontentloaded", timeout=60000)
        page.wait_for_timeout(2000)
        rows = _via_graphql(page)
        if not rows:
            log.warning("EPA: GraphQL sin datos, usando respaldo DOM")
            rows = _via_dom(page)
        log.info("EPA: %s registros crudos", len(rows))
        return rows
    except Exception as exc:  # noqa: BLE001
        log.error("EPA: error general: %s", exc)
        return []
    finally:
        page.close()

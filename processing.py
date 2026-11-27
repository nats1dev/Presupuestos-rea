"""Limpieza, filtrado y exportación a Excel."""
import re

import pandas as pd

from scrapers.base import COLUMNS, log

# Debe parecer una válvula / llave de paso...
RELEVANT = re.compile(r"v[aá]lvula|valvula|llave\s+de\s+(paso|chorro|compuerta)|\bcheck\b", re.I)
# ...y no ser claramente otra cosa (accesorios no relacionados).
EXCLUDE = re.compile(r"v[aá]lvulas?\s+(de\s+)?(neum[aá]tic|autom[oó]vil|motor)|"
                     r"banner|gift\s*card|tarjeta de regalo", re.I)


def build_dataframe(rows: list) -> pd.DataFrame:
    df = pd.DataFrame(rows, columns=COLUMNS)
    if df.empty:
        return df
    n0 = len(df)
    df = df[df["Nombre"].fillna("").str.strip() != ""]
    mask = df["Nombre"].str.contains(RELEVANT) & ~df["Nombre"].str.contains(EXCLUDE)
    df = df[mask]
    # Duplicados: primero por URL y luego por (Proveedor, SKU) cuando hay SKU.
    df = df.drop_duplicates(subset=["URL"])
    with_sku = df["SKU"].notna()
    df = pd.concat([df[with_sku].drop_duplicates(subset=["Proveedor", "SKU"]), df[~with_sku]])
    df["Precio Regular"] = pd.to_numeric(df["Precio Regular"], errors="coerce")
    df["Precio Oferta"] = pd.to_numeric(df["Precio Oferta"], errors="coerce")
    log.info("Limpieza: %s -> %s registros", n0, len(df))
    return df


def export_excel(df: pd.DataFrame, path: str) -> None:
    # Precio efectivo = oferta si existe, de lo contrario regular (para ordenar).
    efectivo = df["Precio Oferta"].fillna(df["Precio Regular"])
    ordered = df.assign(_p=efectivo).sort_values("_p", na_position="last").drop(columns="_p")
    with pd.ExcelWriter(path, engine="openpyxl") as xw:
        sheets = {
            "Consolidado": ordered,
            "Cemaco": ordered[ordered["Proveedor"] == "CEMACO"],
            "EPA": ordered[ordered["Proveedor"] == "EPA"],
        }
        for name, sheet in sheets.items():
            sheet.to_excel(xw, sheet_name=name, index=False)
            ws = xw.sheets[name]
            ws.freeze_panes = "A2"
            ws.auto_filter.ref = ws.dimensions
            for col, width in zip("ABCDEFGH", (11, 16, 60, 18, 15, 14, 15, 70)):
                ws.column_dimensions[col].width = width
            for col in ("E", "F"):
                for cell in ws[col][1:]:
                    cell.number_format = '"Q"#,##0.00'
    log.info("Excel generado: %s", path)

"""
Loading and cleaning of the INEGI RAIAVL tables used in the dashboard.

Tables (one CSV per year, January 2016 to October 2026, downloaded November 2026):
  - Retail sales of light vehicles        -> data/raw/raiavl_venta_mensual_tr_cifra_YYYY.csv
  - Sales of hybrid and electric vehicles -> data/raw/raiavl_hibrido_mensual_tr_cifra_YYYY.csv

Source: https://www.inegi.org.mx/datosprimarios/iavl/

Usage:
    python limpieza.py          # cleans, validates and saves to data/processed/
The app (app.py) imports these same functions, so there is a single cleaning pipeline.
Category labels are kept in INEGI's Spanish here; app.py translates them for display.
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd

BASE = Path(__file__).resolve().parent
RAW = BASE / "data" / "raw"
PROCESSED = BASE / "data" / "processed"

# ----------------------------------------------------------------------------
# Catalogs
# ----------------------------------------------------------------------------
TECNOLOGIAS = {
    "VEH_ELECTR": "Eléctrico (BEV)",
    "VEH_HIBRIDAS_PLUGIN": "Híbrido conectable (PHEV)",
    "VEH_HIBRIDAS": "Híbrido (HEV)",
}

ENTIDADES = {
    "01": ("Aguascalientes", "AGS"), "02": ("Baja California", "BC"), "03": ("Baja California Sur", "BCS"),
    "04": ("Campeche", "CAMP"), "05": ("Coahuila", "COAH"), "06": ("Colima", "COL"), "07": ("Chiapas", "CHIS"),
    "08": ("Chihuahua", "CHIH"), "09": ("Ciudad de México", "CDMX"), "10": ("Durango", "DGO"),
    "11": ("Guanajuato", "GTO"), "12": ("Guerrero", "GRO"), "13": ("Hidalgo", "HGO"), "14": ("Jalisco", "JAL"),
    "15": ("Estado de México", "MEX"), "16": ("Michoacán", "MICH"), "17": ("Morelos", "MOR"),
    "18": ("Nayarit", "NAY"), "19": ("Nuevo León", "NL"), "20": ("Oaxaca", "OAX"), "21": ("Puebla", "PUE"),
    "22": ("Querétaro", "QRO"), "23": ("Quintana Roo", "QROO"), "24": ("San Luis Potosí", "SLP"),
    "25": ("Sinaloa", "SIN"), "26": ("Sonora", "SON"), "27": ("Tabasco", "TAB"), "28": ("Tamaulipas", "TAMS"),
    "29": ("Tlaxcala", "TLAX"), "30": ("Veracruz", "VER"), "31": ("Yucatán", "YUC"), "32": ("Zacatecas", "ZAC"),
    "99": ("No especificado", "N/E"),
}

# Brand harmonization: the same brand appears under a different name in different years.
MARCA_ARMONIZADA = {
    "JETOUR": "Jetour",            # 2023–2025
    "Jetour Soueast": "Jetour",    # 2025–2026
}

# Automotive group (to compare years even if the way brands report changes)
GRUPO = {
    "Chrysler": "Stellantis", "Fiat": "Stellantis", "Peugeot": "Stellantis", "Alfa Romeo": "Stellantis",
    "Volkswagen": "Grupo VW", "Audi": "Grupo VW", "SEAT": "Grupo VW", "Porsche": "Grupo VW", "Bentley": "Grupo VW",
    "BMW": "BMW Group", "Mini": "BMW Group",
    "Toyota": "Toyota", "Lexus": "Toyota",
    "Honda": "Honda", "Acura": "Honda",
    "Nissan": "Nissan", "Infiniti": "Nissan",
    "Hyundai": "Hyundai-KIA", "KIA": "Hyundai-KIA",
    "Ford Motor": "Ford", "Lincoln": "Ford",
    "Jaguar": "JLR (Tata)", "Land Rover": "JLR (Tata)",
    "Mercedes Benz": "Mercedes-Benz", "Smart": "Mercedes-Benz",
    "Chirey": "Chery", "Omoda": "Chery", "Jetour": "Chery",
    "Geely": "Geely", "Zeekr": "Geely", "Lynk&Co": "Geely", "Volvo": "Geely",
    "MG Motor": "SAIC", "General Motors": "General Motors",
}

# Brand origin (headquarters)
ORIGEN_MARCA = {
    **{m: "China" for m in ["Changan", "Chirey", "Omoda", "Foton", "GAC", "Geely", "Great Wall Motor", "JAC",
                             "Jetour", "Leapmotor", "Lynk&Co", "MG Motor", "MOTORNATION", "Zeekr"]},
    **{m: "Japón" for m in ["Acura", "Honda", "Infiniti", "Isuzu", "Lexus", "Mazda", "Mitsubishi", "Nissan",
                             "Subaru", "Suzuki", "Toyota"]},
    **{m: "EE. UU." for m in ["Ford Motor", "General Motors", "Lincoln", "Chrysler"]},
    **{m: "Corea" for m in ["Hyundai", "KIA"]},
    **{m: "Europa" for m in ["Alfa Romeo", "Audi", "Bentley", "BMW", "Fiat", "Jaguar", "Land Rover",
                              "Mercedes Benz", "Mini", "Peugeot", "Porsche", "Renault", "SEAT", "Smart",
                              "Volkswagen", "Volvo"]},
    "Auteco": "Otro",
}

# Country-of-origin code (ID_PAIS_ORIGEN). The download has no catalog; codes were identified
# by the brands and models imported under each one (e.g. 43: MG, Geely, Chirey -> China).
# Codes that could not be confirmed are left out and treated as "Otros" (others).
PAIS_ORIGEN = {
    "1": "México", "4": "Alemania", "12": "Argentina", "17": "Austria", "23": "Bélgica", "31": "Brasil",
    "40": "Canadá", "43": "China", "46": "Colombia", "48": "Corea del Sur", "62": "Eslovaquia",
    "64": "España", "66": "Estados Unidos", "74": "Francia", "94": "Hungría", "95": "India",
    "96": "Indonesia", "124": "Italia", "126": "Japón", "177": "Portugal", "181": "Reino Unido",
    "184": "República Checa", "200": "Serbia", "209": "Suecia", "214": "Tailandia", "227": "Turquía",
    "999": "No especificado",
}

# Events that explain the data (annotated on the charts)
EVENTOS = [
    {"tipo": "periodo", "inicio": "2020-03-01", "fin": "2020-06-01", "corto": "Pandemia",
     "etiqueta": "Pandemia de COVID-19: cierre de agencias y plantas (mar–jun 2020)"},
    {"tipo": "periodo", "inicio": "2021-01-01", "fin": "2022-12-01", "corto": "Escasez de chips",
     "etiqueta": "Escasez global de semiconductores (2021–2022)"},
    {"tipo": "punto", "inicio": "2026-01-01", "fin": None, "corto": "Aranceles ene 2026",
     "etiqueta": "Arancel de hasta 50 % a autos de países sin tratado comercial, como China (ene 2026)"},
]


# ----------------------------------------------------------------------------
# Loading
# ----------------------------------------------------------------------------
def _leer(tabla: str) -> pd.DataFrame:
    archivos = sorted(RAW.glob(f"raiavl_{tabla}_mensual_tr_cifra_*.csv"))
    if not archivos:
        raise FileNotFoundError(f"No '{tabla}' files found in {RAW}")
    partes = []
    for f in archivos:
        df = pd.read_csv(f, dtype=str, encoding="utf-8")
        df["ARCHIVO"] = f.name
        partes.append(df)
    df = pd.concat(partes, ignore_index=True)
    df.columns = [c.strip() for c in df.columns]
    for c in df.columns:
        df[c] = df[c].str.strip()
    df["ANIO"] = df["ANIO"].astype(int)
    df["MES"] = df["ID_MES"].astype(int)
    df["fecha"] = pd.to_datetime(dict(year=df["ANIO"], month=df["MES"], day=1))
    return df


def cargar_ventas() -> pd.DataFrame:
    """Retail sales by brand, model, segment and origin (one row per combination and month)."""
    v = _leer("venta")
    v["unidades"] = pd.to_numeric(v["UNI_VEH"], errors="coerce").fillna(0).astype(int)
    v["marca_original"] = v["MARCA"]
    v["marca"] = v["MARCA"].replace(MARCA_ARMONIZADA)
    v["grupo"] = v["marca"].map(GRUPO).fillna(v["marca"])
    v["origen_marca"] = v["marca"].map(ORIGEN_MARCA).fillna("Otro")
    v["MODELO"] = v["MODELO"].str.rstrip("- ").str.strip()          # "Aveo-" -> "Aveo"
    v["segmento"] = v["SEGMENTO"].replace({"SUV's": "SUV"})
    v["tipo"] = v["TIPO"]
    v["origen"] = v["ORIGEN"].str.capitalize()                     # Nacional (domestic) / Importado (imported)
    v["pais_origen"] = v["ID_PAIS_ORIGEN"].map(PAIS_ORIGEN).fillna("Otros")
    v["estatus"] = v["ESTATUS"]
    cols = ["fecha", "ANIO", "MES", "marca", "marca_original", "grupo", "origen_marca", "MODELO", "tipo",
            "segmento", "origen", "pais_origen", "ID_PAIS_ORIGEN", "unidades", "estatus"]
    return v[cols].rename(columns={"ANIO": "anio", "MES": "mes", "MODELO": "modelo",
                                   "ID_PAIS_ORIGEN": "id_pais_origen"})


def cargar_electrificados() -> pd.DataFrame:
    """BEV, PHEV and HEV sales by state and month, in long format.

    INEGI omits state-month combinations with no sales (mostly in 2016-2017);
    they are filled with 0 so every state has every month.
    """
    h = _leer("hibrido")
    h["ID_ENTIDAD"] = h["ID_ENTIDAD"].str.zfill(2)
    for c in TECNOLOGIAS:
        h[c] = pd.to_numeric(h[c], errors="coerce").fillna(0).astype(int)

    estatus_mes = h.groupby("fecha")["ESTATUS"].agg(lambda s: s.mode().iat[0])
    malla = pd.MultiIndex.from_product([sorted(h["fecha"].unique()), list(ENTIDADES)],
                                       names=["fecha", "ID_ENTIDAD"])
    h = h.set_index(["fecha", "ID_ENTIDAD"])[list(TECNOLOGIAS) + ["ESTATUS"]]
    h = h[~h.index.duplicated()].reindex(malla).reset_index()
    h["filas_rellenadas"] = h["ESTATUS"].isna()
    h[list(TECNOLOGIAS)] = h[list(TECNOLOGIAS)].fillna(0).astype(int)
    h["ESTATUS"] = h["ESTATUS"].fillna(h["fecha"].map(estatus_mes))

    largo = h.melt(id_vars=["fecha", "ID_ENTIDAD", "ESTATUS", "filas_rellenadas"],
                   value_vars=list(TECNOLOGIAS), var_name="col", value_name="unidades")
    largo["tecnologia"] = largo["col"].map(TECNOLOGIAS)
    largo["entidad"] = largo["ID_ENTIDAD"].map(lambda k: ENTIDADES[k][0])
    largo["abrev"] = largo["ID_ENTIDAD"].map(lambda k: ENTIDADES[k][1])
    largo["anio"] = largo["fecha"].dt.year
    largo["mes"] = largo["fecha"].dt.month
    return largo.rename(columns={"ESTATUS": "estatus", "ID_ENTIDAD": "id_entidad"})[
        ["fecha", "anio", "mes", "id_entidad", "entidad", "abrev", "tecnologia", "unidades", "estatus",
         "filas_rellenadas"]]


def cobertura_marcas(ventas: pd.DataFrame) -> pd.DataFrame:
    """First and last month with reported sales for each (harmonized) brand."""
    ultimo = ventas["fecha"].max()
    c = (ventas[ventas["unidades"] > 0].groupby(["marca", "origen_marca"])["fecha"]
         .agg(primer_mes="min", ultimo_mes="max").reset_index())
    inicio = ventas["fecha"].min()
    c["entra_al_registro"] = c["primer_mes"] > inicio
    c["dejo_de_reportar"] = c["ultimo_mes"] < ultimo
    return c.sort_values("primer_mes")


def eventos() -> pd.DataFrame:
    e = pd.DataFrame(EVENTOS)
    e["inicio"] = pd.to_datetime(e["inicio"])
    e["fin"] = pd.to_datetime(e["fin"])
    return e


# ----------------------------------------------------------------------------
# Validation and saving
# ----------------------------------------------------------------------------
def validar(ventas: pd.DataFrame, elec: pd.DataFrame) -> list[str]:
    msgs = []
    meses_v = ventas["fecha"].drop_duplicates().sort_values()
    esperado = pd.date_range(meses_v.min(), meses_v.max(), freq="MS")
    assert len(meses_v) == len(esperado), "Months are missing from the sales table"
    # Some model-month rows are negative: returns or corrections reported by the companies.
    # They are kept as published (INEGI does not treat them), but no brand may end up
    # negative in any month.
    neg = ventas[ventas["unidades"] < 0]
    assert (ventas.groupby(["fecha", "marca"])["unidades"].sum() >= 0).all(), "Negative brand-month"
    assert (elec["unidades"] >= 0).all(), "Negative units in the electrified table"
    msgs.append(f"{len(neg)} negative model-month rows (corrections, {neg['unidades'].sum():,} units); "
                "kept, and no brand-month ends up negative")
    tot = ventas.groupby("fecha")["unidades"].sum()
    el = elec.groupby("fecha")["unidades"].sum()
    assert (el <= tot.reindex(el.index)).all(), "Electrified > total market in some month"
    msgs.append(f"Sales: {len(ventas):,} rows, {meses_v.min():%Y-%m} to {meses_v.max():%Y-%m}")
    msgs.append(f"Electrified: {elec['fecha'].nunique()} months x {elec['id_entidad'].nunique()} states; "
                f"{int(elec.drop_duplicates(['fecha', 'id_entidad'])['filas_rellenadas'].sum())} "
                "state-month combinations filled with 0")
    sin_pais = ventas.loc[ventas["pais_origen"] == "Otros", "unidades"].sum()
    msgs.append(f"Units with an unidentified country code: {sin_pais:,} "
                f"({sin_pais / ventas['unidades'].sum():.3%} of the total)")
    return msgs


def main() -> None:
    ventas = cargar_ventas()
    elec = cargar_electrificados()
    for m in validar(ventas, elec):
        print("OK ·", m)
    PROCESSED.mkdir(parents=True, exist_ok=True)
    ventas.to_csv(PROCESSED / "ventas.csv.gz", index=False)
    elec.to_csv(PROCESSED / "electrificados.csv.gz", index=False)
    cobertura_marcas(ventas).to_csv(PROCESSED / "cobertura_marcas.csv", index=False)
    print("\nFigure status by year (sales):")
    print(ventas.groupby(["anio", "estatus"]).size().unstack(fill_value=0))
    print("\nBrands entering or leaving the registry:")
    c = cobertura_marcas(ventas)
    print(c[c["entra_al_registro"] | c["dejo_de_reportar"]].to_string(index=False))
    print(f"\nFiles saved to {PROCESSED}")


if __name__ == "__main__":
    main()

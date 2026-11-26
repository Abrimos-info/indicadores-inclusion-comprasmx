"""Cruce de los proveedores de ComprasMX con el catálogo OSSE de Fundación Novagob México (versión del 2026-10-16).

Entradas (carpeta del catálogo, argumento --osse):
  base_osse.csv            34,323 registros de RAN, FOCOOP, SIPRES (CONDUSEF) y AGROASEMEX
  reglas_razon_social.csv  22 expresiones regulares por razón social, en orden de prioridad
  tipologia_osse.csv       22 tipos del catálogo de OSSE
Base: base_consolidada.csv (proveedor, rfc, tipo_persona, universo, año y monto).
Fuera del proyecto: python 09b_osse.py --osse <carpeta del catálogo> --base base_consolidada.csv --salida-base . --salida .

Criterio escalonado (fijado el 2026-10-18):
  OSSE         = coincidencia con el catálogo (RFC, nombre normalizado, o ejido/comunidad por nombre sin el prefijo)
                 o regla de confianza alta que no exige condición sobre los integrantes
  posible OSSE = cualquier otra regla (confianza media, o SPR, SOFOM ENR, uniones de crédito y SOFINCO, que solo
                 son OSSE si los integran ejidatarios o comuneros, cosa que la razón social no dice)
Las reglas se aplican solo a personas morales y extranjeras: en una persona física, "SPR" o "COOP" no es una forma societaria.

Salidas:
  osse_por_proveedor.csv   una fila por par (rfc, proveedor) con su clasificación.
  osse_nivel1.csv        OSSE-01 por año, clase y tipo: contratos, monto, proveedores y porcentajes
  osse_pareos_revision.csv  todos los proveedores clasificados, para revisión a mano
"""
import argparse, os, re, unicodedata
import pandas as pd
try:  # dentro del proyecto de Abrimos
    from comun import PROY, BASE, SALIDAS
    OS = os.path.join(PROY, "Datos", ".osse")
except ImportError:  # copia suelta: todo en la carpeta actual salvo que se indique otra cosa
    BASE = SALIDAS = OS = "."

ap = argparse.ArgumentParser(description="Cruce de proveedores de ComprasMX con el catálogo OSSE")
ap.add_argument("--osse", default=OS, help="carpeta con base_osse.csv, reglas_razon_social.csv y tipologia_osse.csv")
ap.add_argument("--base", default=os.path.join(BASE, "base_consolidada.csv"), help="base_consolidada.csv")
ap.add_argument("--salida-base", default=BASE, help="carpeta donde se escribe osse_por_proveedor.csv")
ap.add_argument("--salida", default=SALIDAS, help="carpeta donde se escriben osse_nivel1.csv y osse_pareos_revision.csv")
a = ap.parse_args()
OS, BASE, SALIDAS = a.osse, a.salida_base, a.salida


def norm(s):
    """La misma normalización que documenta el diccionario de base_osse.csv."""
    if not isinstance(s, str):
        return ""
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().upper()
    s = re.sub(r"[.\"'´`]", "", s)
    s = re.sub(r"[^A-Z0-9 ]", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def raiz_agraria(s):
    """'EJIDO SAN BLAS' -> 'SAN BLAS'. El RAN publica el nombre del núcleo sin la palabra ejido o comunidad."""
    s = re.sub(r"^(COMISARIADO EJIDAL (DEL |DE )?(EJIDO )?|COMISARIADO DE BIENES COMUNALES (DE |DEL )?(LA )?(COMUNIDAD )?"
               r"|BIENES COMUNALES (DE |DEL )?|EJIDO |COMUNIDAD (AGRARIA |INDIGENA )?(DE )?)", "", s)
    return re.sub(r"\s+(SPR DE R[LI]( DE CV)?|SPR|AC|A C)$", "", s).strip()


cat = pd.read_csv(os.path.join(OS, "base_osse.csv"), dtype=str, keep_default_na=False)
reg = pd.read_csv(os.path.join(OS, "reglas_razon_social.csv"), dtype=str, keep_default_na=False)
tip = pd.read_csv(os.path.join(OS, "tipologia_osse.csv"), dtype=str, keep_default_na=False).set_index("id_tipo").descripcion
NECESARIAS = {"id_sujeto", "nombre_normalizado", "nombre_alterno", "rfc", "rfc_grupo", "id_tipo", "tipo_descripcion", "nom_ent", "fuente"}
assert NECESARIAS <= set(cat.columns), f"faltan columnas en base_osse.csv: {NECESARIAS - set(cat.columns)}"
assert cat.id_sujeto.is_unique, "id_sujeto repetido en base_osse.csv"
assert {"regla", "id_tipo", "figura", "confianza", "condicion_integrantes", "patron"} <= set(reg.columns), "faltan columnas en las reglas"
print(f"catálogo: {len(cat):,} registros | reglas: {len(reg)}")

# índices del catálogo: valor -> lista de id_sujeto
def indice(serie_clave):
    d = cat.assign(k=serie_clave).query("k != ''").groupby("k").id_sujeto.agg(list)
    return d.to_dict()

rfc_cat = indice(cat.rfc.str.upper().str.replace(r"[^A-Z0-9&Ñ]", "", regex=True))
for k, v in indice(cat.rfc_grupo.str.upper().str.replace(r"[^A-Z0-9&Ñ]", "", regex=True)).items():
    rfc_cat.setdefault(k, v)
no_ran = cat.fuente.str.startswith("RAN") == False
nom_cat = indice(cat.nombre_normalizado.where(no_ran, ""))
for k, v in indice(cat.nombre_alterno.where(no_ran, "")).items():
    nom_cat.setdefault(k, v)
ran_cat = indice(cat.nombre_normalizado.where(~no_ran, ""))
tipo_de = cat.set_index("id_sujeto")[["id_tipo", "tipo_descripcion", "nom_ent"]]

b = pd.read_csv(a.base, low_memory=False,
                usecols=["anio_archivo", "en_universo", "monto_drc", "rfc", "proveedor", "tipo_persona"])
b["rfc"] = b.rfc.fillna("").astype(str)
b["proveedor"] = b.proveedor.fillna("").astype(str)
prov = b.drop_duplicates(["rfc", "proveedor"])[["rfc", "proveedor", "tipo_persona"]].copy()
prov["nombre_norm"] = prov.proveedor.map(norm)

patrones = [(r.regla, r.id_tipo, r.figura, r.confianza, r.condicion_integrantes == "TRUE", re.compile(r.patron)) for r in reg.itertuples()]


def clasificar(p):
    fila = dict(osse_clase="no", osse_via="", osse_id_tipo="", osse_tipo="", osse_regla="", osse_confianza="",
                osse_condicion_integrantes="", osse_id_sujeto="", osse_candidatos=0)

    def desde_catalogo(ids, via):
        t = tipo_de.loc[ids[0]]
        fila.update(osse_clase="OSSE", osse_via=via, osse_id_tipo=t.id_tipo, osse_tipo=t.tipo_descripcion,
                    osse_id_sujeto=ids[0] if len(ids) == 1 else "", osse_candidatos=len(ids), osse_confianza="catalogo")
        return fila

    rfc = p.rfc if p.tipo_persona in ("fisica", "moral") else ""
    if rfc and rfc in rfc_cat:
        return desde_catalogo(rfc_cat[rfc], "catalogo_rfc")
    if p.tipo_persona != "fisica" and p.nombre_norm in nom_cat:
        return desde_catalogo(nom_cat[p.nombre_norm], "catalogo_nombre")
    if p.tipo_persona == "fisica":
        return fila
    for regla, id_tipo, figura, conf, cond, rx in patrones:
        if rx.search(p.nombre_norm):
            if regla in ("ejido", "comunidad"):
                ids = ran_cat.get(raiz_agraria(p.nombre_norm), [])
                if ids:  # el núcleo existe en el RAN; si hay homónimos en otros estados, osse_candidatos > 1
                    fila.update(osse_regla=regla)
                    return desde_catalogo(ids, "catalogo_agrario")
            alta = conf == "alta" and not cond
            fila.update(osse_clase="OSSE" if alta else "posible OSSE", osse_via="regla", osse_regla=regla, osse_confianza=conf,
                        osse_condicion_integrantes=str(cond), osse_id_tipo="" if id_tipo == "NA" else id_tipo,
                        osse_tipo=figura if id_tipo == "NA" else tip.get(id_tipo, figura))
            return fila
    return fila


res = pd.DataFrame([clasificar(p) for p in prov.itertuples()], index=prov.index)
prov = pd.concat([prov, res], axis=1)
prov["es_osse"] = prov.osse_clase.eq("OSSE")
prov["es_osse_amplio"] = prov.osse_clase.isin(["OSSE", "posible OSSE"])
prov.drop(columns=["tipo_persona"]).to_csv(os.path.join(BASE, "osse_por_proveedor.csv"), index=False, encoding="utf-8")

# ---------- OSSE-01 ----------
u = b[b.en_universo.astype(str).str.upper().isin(["TRUE", "VERDADERO", "1"])].merge(prov[["rfc", "proveedor", "osse_clase", "osse_tipo", "osse_via"]],
                                                   on=["rfc", "proveedor"], how="left", validate="many_to_one")
filas = []
for anio, g in u.groupby("anio_archivo"):
    nc, nm = len(g), g.monto_drc.sum()
    def fila(dim, cat_, s):
        filas.append(dict(indicador="OSSE-01", anio=anio, dimension=dim, categoria=cat_, contratos=len(s),
                          pct_contratos=round(len(s) / nc * 100, 4), monto=round(s.monto_drc.sum(), 2),
                          pct_monto=round(s.monto_drc.sum() / nm * 100, 4), proveedores=s.rfc.nunique(),
                          contratos_universo=nc, monto_universo=round(nm, 2)))
    fila("clase", "OSSE", g[g.osse_clase == "OSSE"])
    fila("clase", "OSSE o posible OSSE", g[g.osse_clase.isin(["OSSE", "posible OSSE"])])
    fila("clase", "posible OSSE", g[g.osse_clase == "posible OSSE"])
    for (cl, t_), s in g[g.osse_clase != "no"].groupby(["osse_clase", "osse_tipo"]):
        fila(f"tipo ({cl})", t_, s)
    for v, s in g[g.osse_clase != "no"].groupby("osse_via"):
        fila("via", v, s)
pd.DataFrame(filas).to_csv(os.path.join(SALIDAS, "osse_nivel1.csv"), index=False, encoding="utf-8")

# ---------- revisión a mano ----------
uso = u[u.osse_clase != "no"].groupby(["rfc", "proveedor"]).agg(contratos=("monto_drc", "size"), monto=("monto_drc", "sum")).reset_index()
rev = prov[prov.osse_clase != "no"].merge(uso, on=["rfc", "proveedor"], how="left").fillna({"contratos": 0, "monto": 0})
rev["revision"] = ""  # ok / falso_positivo / dudoso
rev.sort_values(["osse_clase", "osse_via", "contratos"], ascending=[True, True, False]) \
   .drop(columns=["tipo_persona", "es_osse", "es_osse_amplio"]) \
   .to_csv(os.path.join(SALIDAS, "osse_pareos_revision.csv"), index=False, encoding="utf-8")

print(f"proveedores (rfc, nombre): {len(prov):,}")
print(prov.groupby(["osse_clase", "osse_via"]).size().to_string())
print(pd.DataFrame(filas).query("dimension == 'clase'")[["anio", "categoria", "contratos", "pct_contratos", "monto", "pct_monto", "proveedores"]].to_string(index=False))

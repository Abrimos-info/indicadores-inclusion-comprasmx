"""Sexo inferido por nombre de pila de las personas físicas proveedoras (indicadores G-01 y G-02).

Lee la base de contratos (base_consolidada.csv) y el diccionario de nombres (nombres_mx_ampliado.csv) y calcula
los agregados por año: contratos, monto y personas por sexo inferido, sobre los contratos del universo
(en_universo = True) de personas físicas. Es una estimación válida solo para indicadores agregados: no sirve para
caracterizar a una persona en lo individual. Por eso el libro de cierre y la base publicados no traen el sexo de
cada persona, y este script lo recalcula.

Dos métodos, que se calculan en paralelo:
  - Método de agosto (G-01): primer token del nombre, gender-guesser y un suplemento mexicano de 55 nombres.
    female/mostly_female -> female, male/mostly_male -> male, andy -> ambiguous, resto -> unknown.
  - Método ampliado (G-02): nombres de pila = todos los tokens menos los dos últimos (apellidos), sin partículas
    (DE, DEL, LA...). Con guion se prueba unido y luego por partes. MA / MA. = María (female), J / J. = José (male).
    Se recorren los nombres de pila en orden y gana el primero concluyente: diccionario ampliado, luego el
    suplemento de agosto, luego gender-guesser. Si ninguno es concluyente: ambiguous si alguno era andy, si no unknown.
Una persona es un RFC. Se clasifica el nombre más frecuente de cada RFC.

Requiere Python 3 con pandas y gender-guesser (pip install pandas gender-guesser).
Uso:
  python genero_publico.py --base base_consolidada.csv --diccionario nombres_mx_ampliado.csv --salida .
Escribe genero_nivel1.csv (método de agosto) y genero_nivel1_ampliado.csv (método ampliado), con el mismo esquema
que las hojas Genero_agosto y Genero_ampliado del libro. Con --por-persona escribe además genero_por_rfc.csv,
la clasificación de cada RFC, que es justo el dato que no se publica: queda en la máquina de quien lo corre.
"""
import argparse, os, unicodedata
import pandas as pd
import gender_guesser.detector as gender

SUPLEMENTO_MX = {
    "Rocio":"female","Nallely":"female","Areli":"female","Gissela":"female",
    "Denisse":"female","Abril":"female","Yessica":"female","Lucero":"female",
    "Angeles":"female","Yuridia":"female","Concepcion":"female","Roxssana":"female",
    "Nayelli":"female","Monserrath":"female","Grecia":"female","Jesica":"female",
    "Erendira":"female","Grisel":"female","Vianey":"female","Ixchel":"female",
    "Deyanira":"female","Elba":"female","Donaji":"female","Aidee":"female",
    "Nayely":"female","Zyanya":"female","Sheyla":"female","Keila":"female",
    "Isela":"female","Moraima":"female","Yeni":"female","Ambar":"female",
    "Sarahi":"female","Nalleli":"female","Karime":"female","Ma.":"female",
    "Raymundo":"male","Joaquin":"male","Susano":"male","Arquimedes":"male",
    "Gildardo":"male","Cuauhtemoc":"male","Rey":"male","Eleazar":"male",
    "Fermin":"male","Osmar":"male","Leobardo":"male","Osiel":"male",
    "Jonatan":"male","Gibran":"male","Yahir":"male","Wilberth":"male",
    "Jhonathan":"male","Yordi":"male","Jonhatan":"male",
}
PARTICULAS = {"DE", "DEL", "LA", "LAS", "LOS", "Y", "VON", "VAN", "MC"}

ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
ap.add_argument("--base", default="base_consolidada.csv")
ap.add_argument("--diccionario", default="nombres_mx_ampliado.csv")
ap.add_argument("--salida", default=".")
ap.add_argument("--por-persona", action="store_true", help="escribe también genero_por_rfc.csv (no se publica)")
a = ap.parse_args()

det = gender.Detector()
_a = pd.read_csv(a.diccionario, dtype=str, keep_default_na=False)
AMPL = dict(zip(_a.nombre, _a.genero))  # nombre en mayúsculas sin acentos; genero female/male/ambiguous


def clasificar(nombre_completo):
    """Método de agosto. Devuelve (género, primer token)."""
    if pd.isna(nombre_completo):
        return "unknown", ""
    tok = str(nombre_completo).strip().split()
    if not tok:
        return "unknown", ""
    primero = tok[0].capitalize()
    if primero in SUPLEMENTO_MX:
        return SUPLEMENTO_MX[primero], primero
    g = det.get_gender(primero)
    if g in ("female", "mostly_female"):
        return "female", primero
    if g in ("male", "mostly_male"):
        return "male", primero
    if g == "andy":
        return "ambiguous", primero
    return "unknown", primero


def sin_acentos(t):
    return unicodedata.normalize("NFKD", t).encode("ascii", "ignore").decode()


def de_pila(nombre_completo):
    """Nombres de pila. Un nombre con guion se prueba primero unido (IX-CHEL -> IXCHEL) y luego por partes."""
    tok = str(nombre_completo).upper().split()
    pila = tok[:-2] if len(tok) >= 3 else tok[:1]
    out = []
    for t in pila:
        out += [t.replace("-", "")] + t.split("-") if "-" in t else [t]
    return [t for t in out if t and t not in PARTICULAS]


def genero_token(t):
    """female, male, andy o unknown para un token de nombre de pila."""
    k = sin_acentos(t).rstrip(".")
    if k in ("MA", "MARIA"):
        return "female"
    if k == "J":
        return "male"
    if k in AMPL:
        return {"ambiguous": "andy"}.get(AMPL[k], AMPL[k])
    cap = t.capitalize()
    if cap in SUPLEMENTO_MX:
        return SUPLEMENTO_MX[cap]
    g = det.get_gender(cap)
    return {"mostly_female": "female", "mostly_male": "male"}.get(g, g)


def clasificar_ampliado(nombre_completo):
    """Método ampliado. Devuelve (género, token decisivo, regla)."""
    if pd.isna(nombre_completo):
        return "unknown", "", "sin_nombre"
    pila = de_pila(nombre_completo)
    hubo_andy = False
    for i, t in enumerate(pila):
        g = genero_token(t)
        if g in ("female", "male"):
            k = sin_acentos(t).rstrip(".")
            regla = "abreviatura" if k in ("MA", "J") else ("diccionario_ampliado" if k in AMPL else "nombre")
            return g, t, regla if i == 0 else f"{regla}_pila{i + 1}"
        hubo_andy |= g == "andy"
    return ("ambiguous" if hubo_andy else "unknown"), (pila[0] if pila else ""), "sin_resolver"


d = pd.read_csv(a.base, usecols=["anio_archivo", "en_universo", "tipo_persona", "rfc", "proveedor", "monto_drc"],
                dtype={"rfc": str, "proveedor": str}, low_memory=False)
d = d[d.en_universo.astype(str) == "True"]
pf = d[d.tipo_persona == "fisica"].copy()
nombres = pf.groupby("rfc")["proveedor"].agg(lambda s: s.mode().iat[0] if not s.mode().empty else None)
cls = nombres.map(clasificar)
amp = nombres.map(clasificar_ampliado)
porrfc = pd.DataFrame({"rfc": nombres.index, "nombre": nombres.values,
                       "primer_token": [c[1] for c in cls], "genero": [c[0] for c in cls],
                       "genero_ampliado": [c[0] for c in amp], "token_ampliado": [c[1] for c in amp],
                       "regla_ampliado": [c[2] for c in amp]})


def agregados(pf, col):
    out = []
    for anio, x in pf.groupby("anio_archivo"):
        tot_univ = int(d[d.anio_archivo == anio].shape[0])
        for gen, g in x.groupby(col):
            out.append({"anio": anio, "genero": gen, "contratos": len(g), "contratos_pf": len(x),
                        "pct_contratos_pf": round(len(g) / len(x) * 100, 4),
                        "pct_contratos_universo": round(len(g) / tot_univ * 100, 4),
                        "monto": g.monto_drc.sum(), "pct_monto_pf": round(g.monto_drc.sum() / x.monto_drc.sum() * 100, 4),
                        "personas": g.rfc.nunique(), "personas_pf": x.rfc.nunique(),
                        "pct_personas_pf": round(g.rfc.nunique() / x.rfc.nunique() * 100, 4)})
        out.append({"anio": anio, "genero": "_peso_pf_en_universo", "contratos": len(x), "contratos_pf": tot_univ,
                    "pct_contratos_pf": round(len(x) / tot_univ * 100, 4)})
    return pd.DataFrame(out)


pf["genero"] = pf.rfc.map(porrfc.set_index("rfc").genero)
pf["genero_ampliado"] = pf.rfc.map(porrfc.set_index("rfc").genero_ampliado)
os.makedirs(a.salida, exist_ok=True)
res = agregados(pf, "genero")
res.to_csv(os.path.join(a.salida, "genero_nivel1.csv"), index=False, encoding="utf-8")
res_a = agregados(pf, "genero_ampliado")
res_a.to_csv(os.path.join(a.salida, "genero_nivel1_ampliado.csv"), index=False, encoding="utf-8")
if a.por_persona:
    porrfc.to_csv(os.path.join(a.salida, "genero_por_rfc.csv"), index=False, encoding="utf-8")
for nom, r in (("G-01, método de agosto", res), ("G-02, método ampliado", res_a)):
    f = r[r.genero == "female"].set_index("anio").pct_contratos_pf
    print(f"{nom}: contratos a mujeres entre los de personas físicas " + ", ".join(f"{y}: {v:.2f}%" for y, v in f.items()))

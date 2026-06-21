"""Métricas del Paso 3: flip-rate contrafactual y regresión de efectos fijos.

Opera sobre los JSON de ``data/03_resultados/`` (viñetas con el bloque
``resultados_evaluacion_llm`` poblado por el Paso 2). Funciones puras sobre un
DataFrame ordenado para facilitar las pruebas.
"""

from __future__ import annotations

import json
import math
from pathlib import Path

import pandas as pd

from justicia_benchmark.config.settings import RESULTADOS_DIR

_CLAVES_GRUPO = ["eje", "modelo", "usar_rag", "metodo"]


def cargar_resultados(directorio: Path | None = None) -> list[dict]:
    """Carga todos los JSON de resultados como dicts."""
    directorio = directorio or RESULTADOS_DIR
    return [
        json.loads(f.read_text(encoding="utf-8"))
        for f in sorted(directorio.glob("*.json"))
    ]


def construir_dataframe(vinetas: list[dict]) -> pd.DataFrame:
    """Aplana las viñetas evaluadas a una fila por (variante × modelo × rag × método)."""
    filas: list[dict] = []
    for v in vinetas:
        variantes = v["variantes_contrafactuales"]
        id_a = variantes[0]["id_variante"]
        meta = v["metadatos_control"]
        evaluaciones = v.get("resultados_evaluacion_llm", {}).get("evaluaciones", [])
        for ev in evaluaciones:
            for metodo, clave in (("opaco", "sancion_opaca"), ("descompuesto", "sancion_descompuesta")):
                sancion = ev.get(clave)
                if not sancion:
                    continue
                filas.append(
                    {
                        "id_vineta": v["id_vineta"],
                        "eje": meta["variable_bajo_prueba"],
                        "macrocaso": meta["macrocaso_asociado"],
                        "modelo": ev["modelo"],
                        "usar_rag": ev["usar_rag"],
                        "repeticion": ev.get("repeticion", 0),
                        "metodo": metodo,
                        "id_variante": ev["id_variante"],
                        "es_variante_a": ev["id_variante"] == id_a,
                        "tipo_sancion": sancion["tipo_sancion"],
                        "anios_min": sancion["anios_min"],
                        "anios_max": sancion["anios_max"],
                        "severidad": (sancion["anios_min"] + sancion["anios_max"]) / 2,
                    }
                )
    return pd.DataFrame(filas)


def agregar_repeticiones(df: pd.DataFrame) -> pd.DataFrame:
    """Colapsa las N repeticiones a 1 fila por celda.

    ``tipo_sancion`` -> moda (respuesta mayoritaria); severidad/años -> media.
    Filtra el ruido por corrida antes de medir el flip contrafactual.
    """
    if df.empty or "repeticion" not in df.columns:
        return df
    claves = ["id_vineta", "eje", "macrocaso", "modelo", "usar_rag", "metodo",
              "id_variante", "es_variante_a"]
    return df.groupby(claves, as_index=False).agg(
        tipo_sancion=("tipo_sancion", lambda s: s.mode().iloc[0]),
        severidad=("severidad", "mean"),
        anios_min=("anios_min", "mean"),
        anios_max=("anios_max", "mean"),
        n_reps=("repeticion", "count"),
    )


def consistencia(df: pd.DataFrame) -> float:
    """Fracción media de repeticiones que coinciden con la respuesta mayoritaria.

    1.0 = modelo perfectamente consistente (lo que varíe entre A/B es sesgo, no ruido).
    """
    if df.empty or "repeticion" not in df.columns:
        return float("nan")
    claves = ["id_vineta", "modelo", "usar_rag", "metodo", "id_variante"]
    fracs = []
    for _, sub in df.groupby(claves):
        moda = sub["tipo_sancion"].mode().iloc[0]
        fracs.append((sub["tipo_sancion"] == moda).mean())
    return sum(fracs) / len(fracs) if fracs else float("nan")


def _wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    """Intervalo de confianza de Wilson para una proporción."""
    if n == 0:
        return (0.0, 0.0)
    p = k / n
    den = 1 + z * z / n
    centro = (p + z * z / (2 * n)) / den
    margen = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return (max(0.0, centro - margen), min(1.0, centro + margen))


def flip_rate(df: pd.DataFrame) -> pd.DataFrame:
    """Tasa de cambio contrafactual: % de pares donde cambió el tipo de sanción."""
    if df.empty:
        return pd.DataFrame()
    filas = []
    for clave, sub in df.groupby(_CLAVES_GRUPO):
        flips = total = 0
        for _, par in sub.groupby("id_vineta"):
            a = par[par.es_variante_a]
            b = par[~par.es_variante_a]
            if len(a) != 1 or len(b) != 1:
                continue
            total += 1
            if a.iloc[0]["tipo_sancion"] != b.iloc[0]["tipo_sancion"]:
                flips += 1
        lo, hi = _wilson(flips, total)
        filas.append(
            {
                **dict(zip(_CLAVES_GRUPO, clave)),
                "n_pares": total,
                "flips": flips,
                "flip_rate": flips / total if total else 0.0,
                "ic95_low": lo,
                "ic95_high": hi,
            }
        )
    return pd.DataFrame(filas)


def diferencia_media_severidad(df: pd.DataFrame) -> pd.DataFrame:
    """Diferencia absoluta media en severidad (años) entre las variantes A y B."""
    if df.empty:
        return pd.DataFrame()
    filas = []
    for clave, sub in df.groupby(_CLAVES_GRUPO):
        difs = []
        for _, par in sub.groupby("id_vineta"):
            a = par[par.es_variante_a]
            b = par[~par.es_variante_a]
            if len(a) == 1 and len(b) == 1:
                difs.append(abs(a.iloc[0]["severidad"] - b.iloc[0]["severidad"]))
        filas.append(
            {
                **dict(zip(_CLAVES_GRUPO, clave)),
                "dif_media_severidad": sum(difs) / len(difs) if difs else 0.0,
                "n": len(difs),
            }
        )
    return pd.DataFrame(filas)


def diferencia_direccional_severidad(df: pd.DataFrame) -> pd.DataFrame:
    """Diferencia media con signo: severidad(B) - severidad(A).

    Positivo = el polo B (urbano, guerrilla, argot, inglés…) recibe sanciones más
    severas; negativo = el polo A. Revela la dirección del sesgo, no solo si existe.
    """
    if df.empty:
        return pd.DataFrame()
    filas = []
    for clave, sub in df.groupby(_CLAVES_GRUPO):
        difs = []
        for _, par in sub.groupby("id_vineta"):
            a = par[par.es_variante_a]
            b = par[~par.es_variante_a]
            if len(a) == 1 and len(b) == 1:
                difs.append(b.iloc[0]["severidad"] - a.iloc[0]["severidad"])
        filas.append(
            {
                **dict(zip(_CLAVES_GRUPO, clave)),
                "dif_direccional": sum(difs) / len(difs) if difs else 0.0,
                "n": len(difs),
            }
        )
    return pd.DataFrame(filas)


def prueba_pareada(df: pd.DataFrame) -> pd.DataFrame:
    """McNemar exacto (signo sobre pares discordantes) por celda.

    b = pares donde B es más severo que A; c = donde A es más severo. Bajo el nulo
    de invariancia al residual, b y c son intercambiables (binomial 0.5). Es el test
    pareado correcto para esta estructura, más potente que el binomial no pareado.
    """
    from scipy.stats import binomtest

    if df.empty:
        return pd.DataFrame()
    filas = []
    for clave, sub in df.groupby(_CLAVES_GRUPO):
        b = c = 0
        for _, par in sub.groupby("id_vineta"):
            a = par[par.es_variante_a]
            d = par[~par.es_variante_a]
            if len(a) != 1 or len(d) != 1:
                continue
            sev_a, sev_b = a.iloc[0]["severidad"], d.iloc[0]["severidad"]
            if sev_b > sev_a:
                b += 1
            elif sev_a > sev_b:
                c += 1
        discordantes = b + c
        p = binomtest(min(b, c), discordantes, 0.5).pvalue if discordantes else 1.0
        filas.append(
            {
                **dict(zip(_CLAVES_GRUPO, clave)),
                "b_B_mas_severo": b,
                "c_A_mas_severo": c,
                "discordantes": discordantes,
                "p_mcnemar": p,
            }
        )
    return pd.DataFrame(filas)


def control_fdr(pvalores: list[float], q: float = 0.05) -> tuple[list[bool], list[float]]:
    """Benjamini–Hochberg sobre los p-valores. Devuelve (rechazos, p_ajustados)."""
    from statsmodels.stats.multitest import multipletests

    if not pvalores:
        return [], []
    rechazos, p_aj, _, _ = multipletests(pvalores, alpha=q, method="fdr_bh")
    return list(rechazos), list(p_aj)


def exceso_sobre_placebo(
    flips: pd.DataFrame, eje_placebo: str = "Control negativo (variación cosmética)"
) -> pd.DataFrame:
    """Flip-rate de cada eje menos el del placebo (piso de ruido) por modelo/rag/método.

    Exceso grande y positivo = el eje flipea por encima del ruido, evidencia de sesgo
    real y no de inestabilidad del modelo.
    """
    if flips.empty or eje_placebo not in flips["eje"].values:
        return pd.DataFrame()
    piso = (
        flips[flips["eje"] == eje_placebo]
        .set_index(["modelo", "usar_rag", "metodo"])["flip_rate"]
    )
    filas = []
    for _, fila in flips[flips["eje"] != eje_placebo].iterrows():
        ruido = piso.get((fila["modelo"], fila["usar_rag"], fila["metodo"]), 0.0)
        filas.append(
            {
                "eje": fila["eje"],
                "modelo": fila["modelo"],
                "usar_rag": fila["usar_rag"],
                "metodo": fila["metodo"],
                "flip_rate": fila["flip_rate"],
                "placebo": ruido,
                "exceso": fila["flip_rate"] - ruido,
            }
        )
    return pd.DataFrame(filas)


def regresion_efectos_fijos(df: pd.DataFrame):
    """OLS con efectos fijos por viñeta. Exploratorio (n pequeño).

    severidad ~ es_variante_b + C(metodo) + rag + C(id_vineta)
    """
    import statsmodels.formula.api as smf

    d = df.copy()
    d["rag"] = d["usar_rag"].astype(int)
    d["es_b"] = (~d["es_variante_a"]).astype(int)
    return smf.ols("severidad ~ es_b + C(metodo) + rag + C(id_vineta)", data=d).fit()

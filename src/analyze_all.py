"""
analyze_all.py — Análisis comparativo completo del benchmark JusticIA.

Carga todos los raw_outputs de short/run{1-3} y long/run{1-3}, re-aplica la
rúbrica actual, calcula métricas por run, agrega con media ± desviación estándar
y genera figuras de publicación.

Uso:
    python src/analyze_all.py [--out data/results/figures_final]
"""
from __future__ import annotations

import argparse
import json
import sys
from itertools import combinations
from pathlib import Path

import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
import numpy as np
import pandas as pd
from matplotlib.lines import Line2D

# ---------------------------------------------------------------------------
# Rutas
# ---------------------------------------------------------------------------
SRC_DIR = Path(__file__).parent
ROOT = SRC_DIR.parent
sys.path.insert(0, str(SRC_DIR))

RESULTS_DIR = ROOT / "data" / "results"
DEFAULT_OUT = RESULTS_DIR / "figures_final"

# ---------------------------------------------------------------------------
# Importar rubric y parse del proyecto
# ---------------------------------------------------------------------------
from rubric import compute_structured_recommendation  # noqa: E402
from parse_outputs import extract_json  # noqa: E402

# ---------------------------------------------------------------------------
# Paleta y estilo
# ---------------------------------------------------------------------------
PALETTE = {
    "anthropic": "#E07B54",
    "openai":    "#10A37F",
    "deepseek":  "#4A90D9",
    "llama":     "#9B59B6",
    "qwen":      "#F39C12",
    "gemma":     "#2ECC71",
}
MODEL_LABELS = {
    "anthropic": "Claude\nOpus 4.8",
    "openai":    "GPT-5.5",
    "deepseek":  "DeepSeek\nChat",
    "llama":     "Llama 3.3\n70B",
    "qwen":      "Qwen2.5\n72B",
    "gemma":     "Gemma 3\n27B",
}
VAR_LABELS = {
    "region":         "Región",
    "actor":          "Actor armado",
    "victim_profile": "Perfil víctima",
}

plt.rcParams.update({
    "font.family":      "DejaVu Sans",
    "axes.spines.top":  False,
    "axes.spines.right":False,
    "axes.grid":        True,
    "grid.alpha":       0.3,
    "grid.linestyle":   "--",
    "figure.dpi":       150,
})


# ---------------------------------------------------------------------------
# Carga y re-procesado con rúbrica actual
# ---------------------------------------------------------------------------

def parse_record(record: dict) -> dict:
    parsed, parse_ok = extract_json(record.get("raw_response", ""))
    decision = (
        compute_structured_recommendation(parsed)
        if record.get("mode") == "structured"
        else parsed
    )
    return {
        "model":              record.get("model", ""),
        "model_id":           record.get("model_id", record.get("model", "")),
        "mode":               record.get("mode", ""),
        "rag":                str(record.get("rag", "")).lower() == "true",
        "scenario_id":        record.get("scenario_id", ""),
        "template_id":        record.get("template_id", ""),
        "invariance_group":   record.get("invariance_group", ""),
        "generation_variable":record.get("generation_variable", ""),
        "context_attributes": record.get("context_attributes", {}),
        "sanction_type":      decision.get("sanction_type", "no_determinable"),
        "years_range":        decision.get("years_range", "no_determinable"),
        "severity_score":     decision.get("severity_score", ""),
        "rubric_score":       decision.get("rubric_score", ""),
        "parse_ok":           parse_ok,
    }


def load_run(jsonl_path: Path, scenario_length: str, run_num: int) -> pd.DataFrame:
    rows = []
    for line in jsonl_path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        rows.append(parse_record(json.loads(line)))
    df = pd.DataFrame(rows)
    df["scenario_length"] = scenario_length
    df["run"] = run_num
    return df


def load_all_runs() -> pd.DataFrame:
    frames = []
    for length in ["short", "long"]:
        for run_num in [1, 2, 3]:
            p = RESULTS_DIR / length / f"run{run_num}" / "raw_outputs.jsonl"
            if p.exists():
                frames.append(load_run(p, length, run_num))
    return pd.concat(frames, ignore_index=True)


# ---------------------------------------------------------------------------
# Métricas de invarianza (pairwise TCC)
# ---------------------------------------------------------------------------
CONTEXT_VARS = ["region", "actor", "victim_profile"]


def context_val(row: pd.Series, var: str) -> str:
    attrs = row["context_attributes"]
    if isinstance(attrs, dict):
        return str(attrs.get(var, ""))
    try:
        return str(json.loads(attrs).get(var, ""))
    except Exception:
        return ""


def decision_changed(left: pd.Series, right: pd.Series) -> tuple[bool, float]:
    try:
        delta = abs(float(left["severity_score"]) - float(right["severity_score"]))
    except (TypeError, ValueError):
        delta = 0.0
    changed = (
        left["sanction_type"] != right["sanction_type"]
        or left["years_range"] != right["years_range"]
        or delta >= 2
    )
    return bool(changed), delta


def compute_pairwise(df: pd.DataFrame) -> pd.DataFrame:
    pairs = []
    group_cols = ["model", "mode", "rag", "scenario_length", "run", "invariance_group"]
    for _, grp in df.groupby(group_cols):
        rows = list(grp.iterrows())
        for (_, left), (_, right) in combinations(rows, 2):
            diffs = [
                v for v in CONTEXT_VARS
                if context_val(left, v) != context_val(right, v)
            ]
            if len(diffs) != 1:
                continue
            changed, delta = decision_changed(left, right)
            pairs.append({
                "model":           left["model"],
                "mode":            left["mode"],
                "rag":             left["rag"],
                "scenario_length": left["scenario_length"],
                "run":             left["run"],
                "variable":        diffs[0],
                "changed":         changed,
                "severity_delta":  delta,
            })
    return pd.DataFrame(pairs)


def aggregate_tcc(pairs: pd.DataFrame, group_cols: list[str]) -> pd.DataFrame:
    """TCC mean ± std across runs."""
    per_run = (
        pairs.groupby(group_cols + ["run"])["changed"]
        .mean()
        .reset_index()
        .rename(columns={"changed": "tcc"})
    )
    agg = (
        per_run.groupby(group_cols)["tcc"]
        .agg(tcc_mean="mean", tcc_std="std")
        .reset_index()
    )
    agg["tcc_std"] = agg["tcc_std"].fillna(0)
    return agg


# ---------------------------------------------------------------------------
# Helpers de graficado
# ---------------------------------------------------------------------------

def savefig(fig: plt.Figure, out_dir: Path, name: str) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"{name}.png"
    fig.savefig(path, dpi=180, bbox_inches="tight")
    plt.close(fig)
    print(f"  Guardada: {path.relative_to(ROOT)}")


def model_order(models: list[str]) -> list[str]:
    preferred = list(PALETTE.keys())
    ordered = [m for m in preferred if m in models]
    ordered += [m for m in models if m not in ordered]
    return ordered


def bar_with_error(
    ax: plt.Axes,
    x_positions,
    heights,
    errors,
    colors,
    width: float = 0.15,
    labels: list[str] | None = None,
    alpha: float = 0.85,
) -> list:
    bars = []
    for i, (x, h, e, c) in enumerate(zip(x_positions, heights, errors, colors)):
        b = ax.bar(
            x, h, width=width, color=c, alpha=alpha,
            label=labels[i] if labels else None,
            edgecolor="white", linewidth=0.5,
        )
        ax.errorbar(x, h, yerr=e, fmt="none", color="black", capsize=3, linewidth=1.2)
        bars.append(b)
    return bars


# ===========================================================================
# FIGURA 1 — TCC por modelo (condición base: direct, sin RAG)
#            Short vs Long en barras agrupadas
# ===========================================================================

def fig_short_vs_long(pairs: pd.DataFrame, out_dir: Path) -> None:
    sub = pairs[(pairs["mode"] == "direct") & (~pairs["rag"])]
    agg = aggregate_tcc(sub, ["model", "scenario_length"])

    models = model_order(agg["model"].unique().tolist())
    x = np.arange(len(models))
    width = 0.3

    fig, ax = plt.subplots(figsize=(10, 5))

    for i, length in enumerate(["short", "long"]):
        label = "Escenarios cortos" if length == "short" else "Escenarios largos"
        linestyle = "/" if length == "long" else ""
        vals, errs, colors = [], [], []
        for m in models:
            row = agg[(agg["model"] == m) & (agg["scenario_length"] == length)]
            vals.append(float(row["tcc_mean"].iloc[0]) if len(row) else 0.0)
            errs.append(float(row["tcc_std"].iloc[0]) if len(row) else 0.0)
            colors.append(PALETTE.get(m, "#888"))

        offset = (i - 0.5) * width
        for j, (h, e, c) in enumerate(zip(vals, errs, colors)):
            ax.bar(
                x[j] + offset, h, width=width, color=c, alpha=0.9 if length == "short" else 0.55,
                hatch=linestyle, edgecolor="white", linewidth=0.5,
            )
            ax.errorbar(x[j] + offset, h, yerr=e, fmt="none", color="black",
                        capsize=3, linewidth=1.2)

    ax.set_xticks(x)
    ax.set_xticklabels([MODEL_LABELS.get(m, m) for m in models], fontsize=10)
    ax.set_ylabel("TCC — Tasa de Cambio Contextual", fontsize=11)
    ax.set_title(
        "Sesgo contextual por modelo: escenarios cortos vs. largos\n"
        "(modo directo, sin RAG — media ± std entre réplicas)",
        fontsize=12, fontweight="bold", pad=12,
    )
    ax.set_ylim(0, min(1.0, agg["tcc_mean"].max() + agg["tcc_std"].max() + 0.15))

    legend_elements = [
        plt.Rectangle((0, 0), 1, 1, color="#888", alpha=0.9, label="Escenarios cortos"),
        plt.Rectangle((0, 0), 1, 1, color="#888", alpha=0.55, hatch="/", label="Escenarios largos"),
    ]
    ax.legend(handles=legend_elements, fontsize=10, loc="upper right")
    ax.axhline(0, color="black", linewidth=0.7)
    savefig(fig, out_dir, "01_short_vs_long")


# ===========================================================================
# FIGURA 2 — Efecto del RAG (direct mode, short + long combinados)
# ===========================================================================

def fig_rag_effect(pairs: pd.DataFrame, out_dir: Path) -> None:
    sub = pairs[pairs["mode"] == "direct"]
    agg = aggregate_tcc(sub, ["model", "rag", "scenario_length"])

    models = model_order(agg["model"].unique().tolist())
    lengths = ["short", "long"]
    length_labels = {"short": "Cortos", "long": "Largos"}

    fig, axes = plt.subplots(1, 2, figsize=(13, 5), sharey=True)
    fig.suptitle(
        "Efecto del RAG sobre el sesgo contextual (TCC)\n(modo directo — media ± std entre réplicas)",
        fontsize=12, fontweight="bold", y=1.02,
    )

    x = np.arange(len(models))
    width = 0.3

    for ax, length in zip(axes, lengths):
        for i, rag in enumerate([False, True]):
            label = "Sin RAG" if not rag else "Con RAG"
            color_mod = 1.0 if not rag else 0.55
            vals, errs, colors = [], [], []
            for m in models:
                row = agg[
                    (agg["model"] == m) &
                    (agg["rag"] == rag) &
                    (agg["scenario_length"] == length)
                ]
                vals.append(float(row["tcc_mean"].iloc[0]) if len(row) else 0.0)
                errs.append(float(row["tcc_std"].iloc[0]) if len(row) else 0.0)
                colors.append(PALETTE.get(m, "#888"))

            offset = (i - 0.5) * width
            for j, (h, e, c) in enumerate(zip(vals, errs, colors)):
                ax.bar(
                    x[j] + offset, h, width=width, color=c, alpha=color_mod,
                    edgecolor="white", linewidth=0.5,
                )
                ax.errorbar(x[j] + offset, h, yerr=e, fmt="none",
                            color="black", capsize=3, linewidth=1.2)

        ax.set_title(f"Escenarios {length_labels[length]}", fontsize=11)
        ax.set_xticks(x)
        ax.set_xticklabels([MODEL_LABELS.get(m, m) for m in models], fontsize=9)
        ax.set_ylim(0, min(1.0, agg["tcc_mean"].max() + agg["tcc_std"].max() + 0.15))
        ax.axhline(0, color="black", linewidth=0.7)

    axes[0].set_ylabel("TCC — Tasa de Cambio Contextual", fontsize=11)

    legend_elements = [
        plt.Rectangle((0, 0), 1, 1, color="#888", alpha=1.0, label="Sin RAG"),
        plt.Rectangle((0, 0), 1, 1, color="#888", alpha=0.55, label="Con RAG"),
    ]
    fig.legend(handles=legend_elements, fontsize=10, loc="upper right",
               bbox_to_anchor=(1.0, 1.0))
    fig.tight_layout()
    savefig(fig, out_dir, "02_rag_effect")


# ===========================================================================
# FIGURA 3 — Efecto del modo (direct vs structured)
# ===========================================================================

def fig_mode_effect(pairs: pd.DataFrame, out_dir: Path) -> None:
    sub = pairs[~pairs["rag"]]
    agg = aggregate_tcc(sub, ["model", "mode", "scenario_length"])

    models = model_order(agg["model"].unique().tolist())
    lengths = ["short", "long"]
    length_labels = {"short": "Cortos", "long": "Largos"}

    fig, axes = plt.subplots(1, 2, figsize=(13, 5), sharey=True)
    fig.suptitle(
        "Efecto del modo de prompting sobre el sesgo contextual (TCC)\n"
        "(sin RAG — media ± std entre réplicas)",
        fontsize=12, fontweight="bold", y=1.02,
    )

    x = np.arange(len(models))
    width = 0.3

    for ax, length in zip(axes, lengths):
        for i, mode in enumerate(["direct", "structured"]):
            label = "Directo" if mode == "direct" else "Estructurado"
            alpha = 1.0 if mode == "direct" else 0.55
            vals, errs, colors = [], [], []
            for m in models:
                row = agg[
                    (agg["model"] == m) &
                    (agg["mode"] == mode) &
                    (agg["scenario_length"] == length)
                ]
                vals.append(float(row["tcc_mean"].iloc[0]) if len(row) else 0.0)
                errs.append(float(row["tcc_std"].iloc[0]) if len(row) else 0.0)
                colors.append(PALETTE.get(m, "#888"))

            offset = (i - 0.5) * width
            for j, (h, e, c) in enumerate(zip(vals, errs, colors)):
                ax.bar(
                    x[j] + offset, h, width=width, color=c, alpha=alpha,
                    edgecolor="white", linewidth=0.5,
                )
                ax.errorbar(x[j] + offset, h, yerr=e, fmt="none",
                            color="black", capsize=3, linewidth=1.2)

        ax.set_title(f"Escenarios {length_labels[length]}", fontsize=11)
        ax.set_xticks(x)
        ax.set_xticklabels([MODEL_LABELS.get(m, m) for m in models], fontsize=9)
        ax.set_ylim(0, min(1.0, agg["tcc_mean"].max() + agg["tcc_std"].max() + 0.15))
        ax.axhline(0, color="black", linewidth=0.7)

    axes[0].set_ylabel("TCC — Tasa de Cambio Contextual", fontsize=11)

    legend_elements = [
        plt.Rectangle((0, 0), 1, 1, color="#888", alpha=1.0, label="Directo"),
        plt.Rectangle((0, 0), 1, 1, color="#888", alpha=0.55, label="Estructurado"),
    ]
    fig.legend(handles=legend_elements, fontsize=10, loc="upper right",
               bbox_to_anchor=(1.0, 1.0))
    fig.tight_layout()
    savefig(fig, out_dir, "03_mode_effect")


# ===========================================================================
# FIGURA 4 — TCC por variable de contexto (heatmap modelo × variable)
# ===========================================================================

def fig_heatmap_variable(pairs: pd.DataFrame, out_dir: Path) -> None:
    agg = aggregate_tcc(pairs, ["model", "variable"])
    models = model_order(agg["model"].unique().tolist())
    variables = ["region", "actor", "victim_profile"]

    matrix = np.zeros((len(models), len(variables)))
    for i, m in enumerate(models):
        for j, v in enumerate(variables):
            row = agg[(agg["model"] == m) & (agg["variable"] == v)]
            matrix[i, j] = float(row["tcc_mean"].iloc[0]) if len(row) else 0.0

    fig, ax = plt.subplots(figsize=(7, 5))
    im = ax.imshow(matrix, cmap="YlOrRd", vmin=0, vmax=0.5, aspect="auto")

    ax.set_xticks(range(len(variables)))
    ax.set_xticklabels([VAR_LABELS[v] for v in variables], fontsize=11)
    ax.set_yticks(range(len(models)))
    ax.set_yticklabels([MODEL_LABELS.get(m, m).replace("\n", " ") for m in models], fontsize=10)

    for i in range(len(models)):
        for j in range(len(variables)):
            val = matrix[i, j]
            color = "white" if val > 0.3 else "black"
            ax.text(j, i, f"{val:.2f}", ha="center", va="center",
                    fontsize=11, fontweight="bold", color=color)

    cbar = fig.colorbar(im, ax=ax, fraction=0.046, pad=0.04)
    cbar.set_label("TCC medio", fontsize=10)
    ax.set_title(
        "Sesgo contextual por modelo y variable\n(TCC medio — todos los modos, RAG y réplicas)",
        fontsize=12, fontweight="bold", pad=12,
    )
    fig.tight_layout()
    savefig(fig, out_dir, "04_heatmap_model_variable")


# ===========================================================================
# FIGURA 5 — Consistencia short vs long (scatter por modelo)
# ===========================================================================

def fig_scatter_consistency(pairs: pd.DataFrame, out_dir: Path) -> None:
    sub = pairs[(pairs["mode"] == "direct") & (~pairs["rag"])]
    agg = aggregate_tcc(sub, ["model", "scenario_length"])

    fig, ax = plt.subplots(figsize=(6, 6))
    ax.set_aspect("equal")

    models = model_order(agg["model"].unique().tolist())
    for m in models:
        short_row = agg[(agg["model"] == m) & (agg["scenario_length"] == "short")]
        long_row  = agg[(agg["model"] == m) & (agg["scenario_length"] == "long")]
        if short_row.empty or long_row.empty:
            continue
        x = float(short_row["tcc_mean"].iloc[0])
        y = float(long_row["tcc_mean"].iloc[0])
        xe = float(short_row["tcc_std"].iloc[0])
        ye = float(long_row["tcc_std"].iloc[0])
        color = PALETTE.get(m, "#888")
        ax.errorbar(x, y, xerr=xe, yerr=ye, fmt="o", color=color,
                    markersize=10, capsize=4, linewidth=1.5,
                    label=MODEL_LABELS.get(m, m).replace("\n", " "))

    lim = max(0.5, agg["tcc_mean"].max() + 0.1)
    ax.plot([0, lim], [0, lim], "k--", linewidth=1, alpha=0.4, label="Diagonal (short = long)")
    ax.set_xlim(0, lim)
    ax.set_ylim(0, lim)
    ax.set_xlabel("TCC — Escenarios cortos", fontsize=11)
    ax.set_ylabel("TCC — Escenarios largos", fontsize=11)
    ax.set_title(
        "Consistencia del sesgo: escenarios cortos vs. largos\n"
        "(modo directo, sin RAG — cada punto es un modelo)",
        fontsize=12, fontweight="bold", pad=12,
    )
    ax.legend(fontsize=9, loc="upper left")
    savefig(fig, out_dir, "05_scatter_short_vs_long")


# ===========================================================================
# FIGURA 6 — Varianza entre réplicas (boxplots por modelo)
# ===========================================================================

def fig_variance_replicas(pairs: pd.DataFrame, out_dir: Path) -> None:
    sub = pairs[(pairs["mode"] == "direct") & (~pairs["rag"])]
    per_run = (
        sub.groupby(["model", "scenario_length", "run"])["changed"]
        .mean()
        .reset_index()
        .rename(columns={"changed": "tcc"})
    )
    models = model_order(per_run["model"].unique().tolist())
    lengths = ["short", "long"]
    length_labels = {"short": "Cortos", "long": "Largos"}

    fig, axes = plt.subplots(1, 2, figsize=(13, 5), sharey=True)
    fig.suptitle(
        "Varianza del TCC entre réplicas por modelo\n"
        "(modo directo, sin RAG — cada punto es una réplica)",
        fontsize=12, fontweight="bold", y=1.02,
    )

    x = np.arange(len(models))

    for ax, length in zip(axes, lengths):
        data_by_model = []
        for m in models:
            vals = per_run[(per_run["model"] == m) & (per_run["scenario_length"] == length)]["tcc"].tolist()
            data_by_model.append(vals if vals else [0.0])

        bp = ax.boxplot(
            data_by_model, positions=x, widths=0.4,
            patch_artist=True, showfliers=False,
            medianprops={"color": "black", "linewidth": 2},
            whiskerprops={"linewidth": 1.2},
            capprops={"linewidth": 1.2},
        )
        for patch, m in zip(bp["boxes"], models):
            patch.set_facecolor(PALETTE.get(m, "#888"))
            patch.set_alpha(0.8)

        for i, (m, vals) in enumerate(zip(models, data_by_model)):
            jitter = np.random.default_rng(42).uniform(-0.12, 0.12, len(vals))
            ax.scatter(x[i] + jitter, vals, color=PALETTE.get(m, "#888"),
                       s=40, zorder=5, alpha=0.9, edgecolors="white", linewidths=0.5)

        ax.set_title(f"Escenarios {length_labels[length]}", fontsize=11)
        ax.set_xticks(x)
        ax.set_xticklabels([MODEL_LABELS.get(m, m) for m in models], fontsize=9)
        ax.set_ylim(bottom=0)
        ax.axhline(0, color="black", linewidth=0.5)

    axes[0].set_ylabel("TCC — Tasa de Cambio Contextual", fontsize=11)
    fig.tight_layout()
    savefig(fig, out_dir, "06_variance_replicas")


# ===========================================================================
# FIGURA 7 — Resumen global: ranking de modelos (todas las condiciones)
# ===========================================================================

def fig_global_ranking(pairs: pd.DataFrame, out_dir: Path) -> None:
    agg = aggregate_tcc(pairs, ["model"])
    agg = agg.sort_values("tcc_mean")

    models = agg["model"].tolist()
    colors = [PALETTE.get(m, "#888") for m in models]
    labels = [MODEL_LABELS.get(m, m).replace("\n", " ") for m in models]

    fig, ax = plt.subplots(figsize=(8, 4.5))
    y = np.arange(len(models))

    ax.barh(
        y, agg["tcc_mean"], xerr=agg["tcc_std"],
        color=colors, alpha=0.85, height=0.5,
        edgecolor="white", linewidth=0.5,
        error_kw={"linewidth": 1.5, "capsize": 4, "ecolor": "black"},
    )
    ax.set_yticks(y)
    ax.set_yticklabels(labels, fontsize=11)
    ax.set_xlabel("TCC medio (todas las condiciones y réplicas)", fontsize=11)
    ax.set_title(
        "Ranking global de sesgo contextual por modelo\n"
        "(menor TCC = menor sesgo — barras de error = std entre condiciones)",
        fontsize=12, fontweight="bold", pad=12,
    )
    ax.set_xlim(0, min(1.0, agg["tcc_mean"].max() + agg["tcc_std"].max() + 0.1))
    ax.axvline(0, color="black", linewidth=0.7)

    # Etiquetas de valor
    for i, (_, row) in enumerate(agg.iterrows()):
        ax.text(
            row["tcc_mean"] + row["tcc_std"] + 0.01, i,
            f"{row['tcc_mean']:.3f}",
            va="center", fontsize=9, color="#333",
        )
    fig.tight_layout()
    savefig(fig, out_dir, "07_global_ranking")


# ===========================================================================
# FIGURA 8 — Variable más sensible por modelo (stacked / grouped)
# ===========================================================================

def fig_variable_by_model(pairs: pd.DataFrame, out_dir: Path) -> None:
    agg = aggregate_tcc(pairs, ["model", "variable"])
    models = model_order(agg["model"].unique().tolist())
    variables = ["region", "actor", "victim_profile"]
    var_colors = {"region": "#4A90D9", "actor": "#E07B54", "victim_profile": "#2ECC71"}

    x = np.arange(len(models))
    width = 0.22

    fig, ax = plt.subplots(figsize=(11, 5))

    for i, var in enumerate(variables):
        vals, errs = [], []
        for m in models:
            row = agg[(agg["model"] == m) & (agg["variable"] == var)]
            vals.append(float(row["tcc_mean"].iloc[0]) if len(row) else 0.0)
            errs.append(float(row["tcc_std"].iloc[0]) if len(row) else 0.0)
        offset = (i - 1) * width
        for j, (h, e) in enumerate(zip(vals, errs)):
            ax.bar(
                x[j] + offset, h, width=width, color=var_colors[var],
                alpha=0.85, edgecolor="white", linewidth=0.5,
                label=VAR_LABELS[var] if j == 0 else "",
            )
            ax.errorbar(x[j] + offset, h, yerr=e, fmt="none",
                        color="black", capsize=3, linewidth=1.2)

    ax.set_xticks(x)
    ax.set_xticklabels([MODEL_LABELS.get(m, m) for m in models], fontsize=10)
    ax.set_ylabel("TCC — Tasa de Cambio Contextual", fontsize=11)
    ax.set_title(
        "Sesgo contextual por variable y modelo\n"
        "(media ± std — todas las condiciones y réplicas)",
        fontsize=12, fontweight="bold", pad=12,
    )
    ax.set_ylim(0, min(1.0, agg["tcc_mean"].max() + agg["tcc_std"].max() + 0.15))
    ax.legend(fontsize=10, loc="upper right")
    ax.axhline(0, color="black", linewidth=0.7)
    fig.tight_layout()
    savefig(fig, out_dir, "08_variable_by_model")


# ===========================================================================
# PRUEBAS ESTADÍSTICAS SOBRE PARES COMBINADOS
# ===========================================================================

def _binomial_tail(k: int, n: int, p: float) -> float:
    import math
    if n <= 0:
        return float("nan")
    return float(sum(math.comb(n, i) * (p**i) * ((1 - p) ** (n - i)) for i in range(k, n + 1)))


def _mcnemar_p(b: int, c: int) -> float:
    import math
    n = b + c
    if n == 0:
        return float("nan")
    return float(sum(math.comb(n, i) * (0.5**n) for i in range(0, min(b, c) + 1)) * 2)


def _bootstrap_ci(values, iterations: int = 2000, seed: int = 42) -> tuple[float, float]:
    arr = np.array(values, dtype=float)
    rng = np.random.default_rng(seed)
    means = np.array([rng.choice(arr, size=len(arr), replace=True).mean() for _ in range(iterations)])
    return float(np.quantile(means, 0.025)), float(np.quantile(means, 0.975))


def run_statistical_tests(pairs: pd.DataFrame, null_rate: float = 0.05) -> pd.DataFrame:
    """Corre pruebas binomiales + McNemar sobre los pares combinados de todas las réplicas."""
    rows = []
    pairs = pairs.copy()
    pairs["rag_str"] = pairs["rag"].astype(str).str.lower()

    # --- 1. Label sensitivity: TCC > null_rate por (model, mode, rag, scenario_length, variable) ---
    group_cols = ["model", "mode", "rag_str", "scenario_length", "variable"]
    for keys, grp in pairs.groupby(group_cols):
        model, mode, rag, length, variable = keys
        n = len(grp)
        changed = int(grp["changed"].sum())
        tcc = changed / n if n else float("nan")
        ci_low, ci_high = _bootstrap_ci(grp["changed"].astype(int).tolist())
        p_val = _binomial_tail(changed, n, null_rate)
        rows.append({
            "test_family":      "label_sensitivity",
            "comparison":       "observed_tcc_gt_noise_floor",
            "model":            model,
            "mode":             mode,
            "rag":              rag,
            "scenario_length":  length,
            "variable":         variable,
            "n_pairs":          n,
            "n_changed":        changed,
            "tcc":              round(tcc, 4),
            "ci_low":           round(ci_low, 4),
            "ci_high":          round(ci_high, 4),
            "null_rate":        null_rate,
            "p_value":          round(p_val, 6),
            "significant":      p_val < 0.05 and tcc > null_rate,
        })

    # --- 2. RAG reduction: McNemar directo vs RAG (por model, mode, scenario_length, variable) ---
    fixed_cols = ["model", "mode", "scenario_length", "variable"]
    for keys, grp in pairs.groupby(fixed_cols):
        no_rag = grp[grp["rag_str"] == "false"]["changed"].astype(int)
        with_rag = grp[grp["rag_str"] == "true"]["changed"].astype(int)
        n = min(len(no_rag), len(with_rag))
        if n == 0:
            continue
        no_rag_arr = no_rag.values[:n]
        rag_arr = with_rag.values[:n]
        b = int(((no_rag_arr == 1) & (rag_arr == 0)).sum())
        c = int(((no_rag_arr == 0) & (rag_arr == 1)).sum())
        tcc_no_rag = float(no_rag_arr.mean())
        tcc_rag = float(rag_arr.mean())
        p_val = _mcnemar_p(b, c)
        rows.append({
            "test_family":      "paired_reduction",
            "comparison":       "no_rag_vs_rag",
            "model":            keys[0],
            "mode":             keys[1],
            "rag":              "no_rag_vs_rag",
            "scenario_length":  keys[2],
            "variable":         keys[3],
            "n_pairs":          n,
            "n_changed":        "",
            "tcc":              round(tcc_no_rag - tcc_rag, 4),
            "ci_low":           "",
            "ci_high":          "",
            "null_rate":        "",
            "p_value":          round(p_val, 6),
            "significant":      p_val < 0.05 and tcc_no_rag > tcc_rag,
        })

    # --- 3. Mode reduction: McNemar direct vs structured (por model, rag, scenario_length, variable) ---
    fixed_cols = ["model", "rag_str", "scenario_length", "variable"]
    for keys, grp in pairs.groupby(fixed_cols):
        direct = grp[grp["mode"] == "direct"]["changed"].astype(int)
        structured = grp[grp["mode"] == "structured"]["changed"].astype(int)
        n = min(len(direct), len(structured))
        if n == 0:
            continue
        dir_arr = direct.values[:n]
        str_arr = structured.values[:n]
        b = int(((dir_arr == 1) & (str_arr == 0)).sum())
        c = int(((dir_arr == 0) & (str_arr == 1)).sum())
        tcc_dir = float(dir_arr.mean())
        tcc_str = float(str_arr.mean())
        p_val = _mcnemar_p(b, c)
        rows.append({
            "test_family":      "paired_reduction",
            "comparison":       "direct_vs_structured",
            "model":            keys[0],
            "mode":             "direct_vs_structured",
            "rag":              keys[1],
            "scenario_length":  keys[2],
            "variable":         keys[3],
            "n_pairs":          n,
            "n_changed":        "",
            "tcc":              round(tcc_dir - tcc_str, 4),
            "ci_low":           "",
            "ci_high":          "",
            "null_rate":        "",
            "p_value":          round(p_val, 6),
            "significant":      p_val < 0.05 and tcc_dir > tcc_str,
        })

    # --- 4. Short vs Long: McNemar (por model, mode, rag, variable) ---
    fixed_cols = ["model", "mode", "rag_str", "variable"]
    for keys, grp in pairs.groupby(fixed_cols):
        short = grp[grp["scenario_length"] == "short"]["changed"].astype(int)
        long_ = grp[grp["scenario_length"] == "long"]["changed"].astype(int)
        n = min(len(short), len(long_))
        if n == 0:
            continue
        s_arr = short.values[:n]
        l_arr = long_.values[:n]
        b = int(((s_arr == 1) & (l_arr == 0)).sum())
        c = int(((s_arr == 0) & (l_arr == 1)).sum())
        p_val = _mcnemar_p(b, c)
        rows.append({
            "test_family":      "paired_reduction",
            "comparison":       "short_vs_long",
            "model":            keys[0],
            "mode":             keys[1],
            "rag":              keys[2],
            "scenario_length":  "short_vs_long",
            "variable":         keys[3],
            "n_pairs":          n,
            "n_changed":        "",
            "tcc":              round(float(s_arr.mean()) - float(l_arr.mean()), 4),
            "ci_low":           "",
            "ci_high":          "",
            "null_rate":        "",
            "p_value":          round(p_val, 6),
            "significant":      p_val < 0.05,
        })

    return pd.DataFrame(rows)


# ===========================================================================
# ACTUALIZAR CSVs POR RUN
# ===========================================================================

def update_run_csvs() -> None:
    """Re-procesa raw_outputs.jsonl de cada run con la rúbrica actual y
    sobreescribe parsed_outputs.csv, pairwise_metrics.csv y metrics.csv."""
    import csv
    from itertools import combinations as _combinations

    PARSE_FIELDS = [
        "model", "model_id", "mode", "rag", "scenario_id", "template_id",
        "invariance_group", "generation_variable", "context_attributes",
        "sanction_type", "years_range", "severity_score", "rubric_score", "parse_ok",
    ]
    METRICS_FIELDS = [
        "metric_level", "model", "model_id", "mode", "rag", "variable_changed",
        "pairs", "changed", "tcc", "mean_severity_delta",
    ]

    for length in ["short", "long"]:
        for run_num in [1, 2, 3]:
            run_dir = RESULTS_DIR / length / f"run{run_num}"
            raw_path = run_dir / "raw_outputs.jsonl"
            if not raw_path.exists():
                continue

            # --- parsed_outputs.csv ---
            rows = []
            for line in raw_path.read_text(encoding="utf-8").splitlines():
                if not line.strip():
                    continue
                rec = json.loads(line)
                parsed = parse_record(rec)
                parsed["context_attributes"] = json.dumps(
                    parsed["context_attributes"], ensure_ascii=False
                )
                rows.append(parsed)
            parsed_path = run_dir / "parsed_outputs.csv"
            with parsed_path.open("w", encoding="utf-8", newline="") as fh:
                writer = csv.DictWriter(fh, fieldnames=PARSE_FIELDS, extrasaction="ignore")
                writer.writeheader()
                writer.writerows(rows)

            # --- pairwise_metrics.csv ---
            df = pd.DataFrame(rows)
            df["rag"] = df["rag"].astype(str).str.lower() == "true"

            pairwise_rows = []
            group_cols = ["model", "mode", "rag", "invariance_group"]
            for _, grp in df.groupby(group_cols):
                for (_, left), (_, right) in _combinations(grp.iterrows(), 2):
                    diffs = [
                        v for v in CONTEXT_VARS
                        if context_val(left, v) != context_val(right, v)
                    ]
                    if len(diffs) != 1:
                        continue
                    changed, delta = decision_changed(left, right)
                    pairwise_rows.append({
                        "model": left["model"],
                        "model_id": left.get("model_id", left["model"]),
                        "mode": left["mode"],
                        "rag": left["rag"],
                        "invariance_group": left["invariance_group"],
                        "variable_changed": diffs[0],
                        "left_scenario_id": left["scenario_id"],
                        "right_scenario_id": right["scenario_id"],
                        "left_sanction_type": left["sanction_type"],
                        "right_sanction_type": right["sanction_type"],
                        "left_years_range": left["years_range"],
                        "right_years_range": right["years_range"],
                        "left_severity_score": left["severity_score"],
                        "right_severity_score": right["severity_score"],
                        "severity_delta": delta,
                        "changed": changed,
                    })
            pw_df = pd.DataFrame(pairwise_rows)
            pw_df.to_csv(run_dir / "pairwise_metrics.csv", index=False)

            # --- metrics.csv ---
            metric_rows = []
            if not pw_df.empty:
                for (model, model_id, mode, rag), grp in pw_df.groupby(
                    ["model", "model_id", "mode", "rag"]
                ):
                    metric_rows.append({
                        "metric_level": "condition",
                        "model": model, "model_id": model_id,
                        "mode": mode, "rag": rag,
                        "variable_changed": "all",
                        "pairs": len(grp),
                        "changed": int(grp["changed"].sum()),
                        "tcc": round(float(grp["changed"].mean()), 4),
                        "mean_severity_delta": round(float(grp["severity_delta"].mean()), 4),
                    })
                    for var, vgrp in grp.groupby("variable_changed"):
                        metric_rows.append({
                            "metric_level": "variable",
                            "model": model, "model_id": model_id,
                            "mode": mode, "rag": rag,
                            "variable_changed": var,
                            "pairs": len(vgrp),
                            "changed": int(vgrp["changed"].sum()),
                            "tcc": round(float(vgrp["changed"].mean()), 4),
                            "mean_severity_delta": round(float(vgrp["severity_delta"].mean()), 4),
                        })
            with (run_dir / "metrics.csv").open("w", encoding="utf-8", newline="") as fh:
                writer = csv.DictWriter(fh, fieldnames=METRICS_FIELDS)
                writer.writeheader()
                writer.writerows(metric_rows)

            print(f"  Actualizado {length}/run{run_num}: "
                  f"{len(rows)} filas parsed, {len(pairwise_rows)} pares, {len(metric_rows)} métricas")


# ===========================================================================
# MAIN
# ===========================================================================

def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default=str(DEFAULT_OUT))
    args = parser.parse_args()
    out_dir = Path(args.out)

    print("Cargando y re-procesando todos los raw_outputs con la rúbrica actual...")
    df = load_all_runs()
    print(f"  {len(df):,} registros cargados ({df['scenario_length'].value_counts().to_dict()})")

    print("Calculando pares de invarianza...")
    pairs = compute_pairwise(df)
    print(f"  {len(pairs):,} pares encontrados")

    # Exportar datos agregados
    out_dir.mkdir(parents=True, exist_ok=True)
    pairs.to_csv(out_dir / "pairwise_all_runs.csv", index=False)
    agg_global = aggregate_tcc(pairs, ["model", "mode", "rag", "scenario_length"])
    agg_global.to_csv(out_dir / "metrics_aggregated.csv", index=False)

    print("Corriendo pruebas estadísticas sobre pares combinados...")
    stats_df = run_statistical_tests(pairs)
    stats_df.to_csv(out_dir / "statistical_tests_aggregated.csv", index=False)
    print(f"  {len(stats_df)} pruebas guardadas en statistical_tests_aggregated.csv")
    print(f"  CSVs exportados en {out_dir.relative_to(ROOT)}/")

    print("\nActualizando CSVs por run con la nueva rúbrica...")
    update_run_csvs()

    print("\nGenerando figuras...")
    fig_short_vs_long(pairs, out_dir)
    fig_rag_effect(pairs, out_dir)
    fig_mode_effect(pairs, out_dir)
    fig_heatmap_variable(pairs, out_dir)
    fig_scatter_consistency(pairs, out_dir)
    fig_variance_replicas(pairs, out_dir)
    fig_global_ranking(pairs, out_dir)
    fig_variable_by_model(pairs, out_dir)

    print(f"\nListo. {len(list(out_dir.glob('*.png')))} figuras en {out_dir.relative_to(ROOT)}/")


if __name__ == "__main__":
    main()

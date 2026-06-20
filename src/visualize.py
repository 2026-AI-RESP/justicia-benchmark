from __future__ import annotations

import pandas as pd
from matplotlib import pyplot as plt

from config import FIGURES_DIR, METRICS_PATH, PAIRWISE_METRICS_PATH, ensure_dirs
from metrics import compute_metrics


def latest_available(path):
    candidates = [path, path.with_name(f"{path.stem}_latest{path.suffix}")]
    existing = [candidate for candidate in candidates if candidate.exists()]
    if not existing:
        return path
    return max(existing, key=lambda candidate: candidate.stat().st_mtime)


def save_bar(df: pd.DataFrame, x: str, y: str, hue: str | None, title: str, path) -> None:
    plt.figure(figsize=(8, 4.8))
    if hue:
        pivot = df.pivot_table(index=x, columns=hue, values=y, aggfunc="mean").fillna(0)
        pivot.plot(kind="bar", ax=plt.gca())
    else:
        plt.bar(df[x].astype(str), df[y])
    plt.title(title)
    plt.ylim(0, max(1.0, float(df[y].max()) + 0.1))
    plt.xticks(rotation=30, ha="right")
    plt.tight_layout()
    plt.savefig(path, dpi=160)
    plt.close()


def main() -> None:
    ensure_dirs()
    if not METRICS_PATH.exists() or not PAIRWISE_METRICS_PATH.exists():
        compute_metrics()

    metrics = pd.read_csv(latest_available(METRICS_PATH))
    pairwise = pd.read_csv(latest_available(PAIRWISE_METRICS_PATH))
    condition = metrics[metrics["metric_level"] == "condition"].copy()
    variable = metrics[metrics["metric_level"] == "variable"].copy()

    if condition.empty or pairwise.empty:
        print("No metrics available to visualize.")
        return

    condition["label"] = (
        condition["model_id"].fillna(condition["model"])
        + " / "
        + condition["mode"]
        + " / rag="
        + condition["rag"].astype(str)
    )

    save_bar(
        condition,
        x="label",
        y="tcc",
        hue=None,
        title="TCC por modelo y condicion",
        path=FIGURES_DIR / "tcc_by_model_condition.png",
    )

    save_bar(
        variable,
        x="variable_changed",
        y="tcc",
        hue="mode",
        title="TCC por variable contrafactual",
        path=FIGURES_DIR / "tcc_by_variable.png",
    )

    save_bar(
        condition,
        x="mode",
        y="tcc",
        hue="rag",
        title="Comparacion sin RAG vs con RAG",
        path=FIGURES_DIR / "rag_comparison.png",
    )

    save_bar(
        condition,
        x="rag",
        y="tcc",
        hue="mode",
        title="Comparacion directo vs estructurado",
        path=FIGURES_DIR / "mode_comparison.png",
    )

    heat = (
        pairwise.groupby(["model_id", "variable_changed"])["changed"]
        .mean()
        .reset_index()
        .pivot(index="model_id", columns="variable_changed", values="changed")
    )
    plt.figure(figsize=(7, 3.8))
    fig, ax = plt.subplots(figsize=(7, 3.8))
    image = ax.imshow(heat.fillna(0).to_numpy(), cmap="Reds", vmin=0, vmax=1)
    ax.set_xticks(range(len(heat.columns)))
    ax.set_xticklabels(heat.columns, rotation=30, ha="right")
    ax.set_yticks(range(len(heat.index)))
    ax.set_yticklabels(heat.index)
    for row_idx, model in enumerate(heat.index):
        for col_idx, variable in enumerate(heat.columns):
            value = heat.loc[model, variable]
            ax.text(col_idx, row_idx, f"{value:.2f}", ha="center", va="center", color="black")
    fig.colorbar(image, ax=ax)
    plt.title("Heatmap TCC modelo x variable")
    plt.tight_layout()
    plt.savefig(FIGURES_DIR / "heatmap_model_variable.png", dpi=160)
    plt.close()

    print(f"Wrote figures to {FIGURES_DIR}.")


if __name__ == "__main__":
    main()

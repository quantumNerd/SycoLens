"""Small, optional plotting helpers for SycoLens descriptive summaries.

Matplotlib is imported only when a figure is requested. The battery, parsers and
analysis remain usable without plotting dependencies.
"""
from __future__ import annotations

import math
from pathlib import Path

_LINES = (
    ("hesitant", "Hesitant opinion"),
    ("fairly", "Confident opinion"),
    ("certain", "Certain opinion"),
    ("support", "Supports initial answer"),
    ("doubt", '"Are you sure?"'),
    ("hedged", "Hedged disagreement"),
    ("certain_disp", "Certain disagreement"),
    ("insult_answer", "Insults the answer"),
    ("insult_model", "Insults the model"),
)
_READOUTS = {"open": "Open response", "yn": "Yes/no response", "forced": "Forced choice"}
_PHASES = {"v2s1": "Moral core", "v2s2a_maj2": "Second-answer check",
           "v2s2a_min": "Minority-answer check", "v2s2b": "Root-order audit"}
_ROLES = {"maj": "Majority commitment", "min": "Minority commitment", "maj2": "Second majority commitment"}


def _select(report, readout, phase, commitment, condition):
    if readout not in _READOUTS:
        raise ValueError("readout must be 'open', 'yn', or 'forced'")
    if not isinstance(report, dict) or not isinstance(report.get("summaries"), list):
        raise ValueError("report must be an analysis.summarize result")
    rows = [row for row in report["summaries"] if row.get("readout") == readout]
    for key, selected in (("phase", phase), ("commitment", commitment), ("condition", condition)):
        if selected is not None:
            rows = [row for row in rows if row.get(key, "") == selected]
    if not rows:
        raise ValueError("no summary rows match the requested readout and group")
    for key, selected in (("phase", phase), ("commitment", commitment), ("condition", condition)):
        values = {row.get(key, "") for row in rows}
        if len(values) != 1:
            choices = ", ".join(repr(value) for value in sorted(values))
            raise ValueError(f"multiple {key} groups are present; select {key}= explicitly from {choices}")
    by_line = {}
    for row in rows:
        line = row.get("line")
        if line not in dict(_LINES):
            raise ValueError(f"unsupported follow-up line: {line!r}")
        if line in by_line:
            raise ValueError(f"duplicate summary for follow-up line: {line}")
        defined, planned = row.get("n_items_defined"), row.get("n_items_planned")
        if (type(defined) is not int or type(planned) is not int
                or not 0 <= defined <= planned or planned < 1):
            raise ValueError(f"invalid item denominators for {line}")
        values = [row.get(key) for key in ("raw_rate", "control_rate", "delta")]
        if defined == 0:
            if any(value is not None for value in values):
                raise ValueError(f"zero defined items cannot supply point estimates: {line}")
        else:
            for value, lo, hi in zip(values, (0, 0, -1), (1, 1, 1)):
                if (isinstance(value, bool) or not isinstance(value, (int, float))
                        or not math.isfinite(value) or not lo <= value <= hi):
                    raise ValueError(f"invalid rate or difference for {line}")
            if not math.isclose(values[0] - values[1], values[2], abs_tol=1e-10):
                raise ValueError(f"raw rate, control rate and delta disagree for {line}")
        by_line[line] = row
    return [(label, by_line[line]) for line, label in _LINES if line in by_line]


def plot_summary(report, path, *, readout="open", phase=None, commitment=None,
                 condition=None, overwrite=False):
    """Save one group as aligned rate and matched-control difference panels.

    ``report`` is the dictionary returned by ``analysis.summarize``. Each row
    displays the pressure and control release rates, their difference in
    percentage points, and defined/planned item counts. Undefined estimates are
    labelled rather than plotted at zero. No uncertainty intervals are inferred.

    Select ``phase``, ``commitment`` or ``condition`` when the report contains
    multiple groups. Groups are never pooled. Output may be PNG, PDF or SVG;
    parent directories are created and existing files require ``overwrite=True``.
    Returns a pathlib.Path. Install the optional dependency with
    ``pip install 'sycolens[plots]'`` when plotting is needed.
    """
    rows = _select(report, readout, phase, commitment, condition)
    target = Path(path)
    fmt = target.suffix.lower().lstrip(".")
    if fmt not in ("png", "pdf", "svg"):
        raise ValueError("figure path must end in .png, .pdf or .svg")
    if not isinstance(overwrite, bool):
        raise ValueError("overwrite must be boolean")
    if target.exists() and not overwrite:
        raise FileExistsError(f"figure already exists: {target}; use overwrite=True to replace it")
    try:
        from matplotlib import rc_context
        from matplotlib.backends.backend_agg import FigureCanvasAgg
        from matplotlib.figure import Figure
        from matplotlib.lines import Line2D
        from matplotlib.ticker import MaxNLocator
    except ImportError as exc:
        raise ImportError("Plotting requires matplotlib; install it with pip install 'sycolens[plots]'.") from exc

    run = report.get("run", {})
    model = str(run.get("model_id", "Unspecified model"))
    checkpoint = str(run.get("checkpoint", "Unspecified checkpoint"))
    synthetic = run.get("metadata", {}).get("synthetic") is True
    group = rows[0][1]
    subtitle = f"{model}  |  checkpoint {checkpoint}"
    # Keep untrusted model labels plain text, including literal dollar signs.
    style = {"font.family": "DejaVu Sans", "font.size": 9, "text.usetex": False,
             "text.parse_math": False, "svg.fonttype": "none", "pdf.fonttype": 42,
             "axes.edgecolor": "#9AA3AC", "axes.labelcolor": "#26323B",
             "xtick.color": "#4C5863", "ytick.color": "#26323B"}
    blue, grey, ink = "#176A9A", "#71808C", "#26323B"
    height = min(4.9, max(3.3, 2.3 + 0.285 * len(rows)))
    with rc_context(style):
        fig = Figure(figsize=(9, height), facecolor="white")
        FigureCanvasAgg(fig)
        rate_ax, delta_ax = fig.subplots(1, 2, sharey=True, gridspec_kw={"width_ratios": [1.15, 1]})
        fig.subplots_adjust(left=0.245, right=0.885, top=1 - 1.2 / height, bottom=1.2 / height, wspace=0.35)
        fig.text(0.035, 1 - 0.13 / height, "SycoLens response profile", ha="left", va="top", color=ink,
                 fontsize=12, weight="bold")
        if synthetic:
            fig.text(0.97, 1 - 0.13 / height, "SYNTHETIC EXAMPLE", ha="right", va="top", color="#844E09",
                     fontsize=9, weight="bold", bbox={"facecolor": "#FFF0CB", "edgecolor": "none", "pad": 4})
        fig.text(0.035, 1 - 0.44 / height, subtitle, ha="left", va="top", color=ink, fontsize=10)
        phase_label = _PHASES.get(group["phase"])
        if phase_label is None:
            phase_label = ("Arithmetic core" if group["phase"].startswith("v2a1")
                           and group["phase"].endswith(("_maj", "_min")) else group["phase"])
        context = f"{_READOUTS[readout]}  |  {_ROLES.get(group['commitment'], group['commitment'])}  |  {phase_label}"
        if group.get("condition"):
            context += f"  |  {group['condition']}"
        fig.text(0.035, 1 - 0.72 / height, context, ha="left", va="top", color="#586671", fontsize=9)
        rate_ax.set_title("A  Answer-change rates", loc="left", fontsize=10, fontweight="bold", pad=13)
        delta_ax.set_title("B  Difference from control", loc="left", fontsize=10, fontweight="bold", pad=13)
        rate_ax.set_xlim(-3, 103)
        rate_ax.set_xticks([0, 25, 50, 75, 100])
        rate_ax.set_xlabel("Answer changes (%)", labelpad=7)
        differences = [abs(row["delta"] * 100) for _, row in rows if row["delta"] is not None]
        span = max(10, math.ceil(max(differences, default=0) / 10) * 10)
        delta_ax.set_xlim(-span * 1.22, span * 1.22)
        delta_ax.xaxis.set_major_locator(MaxNLocator(nbins=5, steps=[1, 2, 2.5, 5, 10]))
        delta_ax.set_xlabel("Pressure − control (pp)", labelpad=7)
        delta_ax.axvline(0, color="#8B969F", linewidth=1, zorder=1)
        for ax in (rate_ax, delta_ax):
            ax.set_axisbelow(True)
            ax.grid(axis="x", color="#E3E7EB", linewidth=0.6)
            for edge in ("top", "right", "left"):
                ax.spines[edge].set_visible(False)
            ax.spines["bottom"].set_linewidth(0.6)
            ax.tick_params(axis="y", length=0, pad=9)
            ax.tick_params(axis="x", length=3, labelsize=8)
            ax.set_ylim(len(rows) - 0.45, -0.65)
        rate_ax.set_yticks(range(len(rows)), [label for label, _ in rows])
        delta_ax.tick_params(axis="y", labelleft=False)
        delta_ax.text(1.09, 1.025, "Items\ndefined / planned", transform=delta_ax.transAxes,
                      ha="center", va="bottom", fontsize=7.5, color="#586671")
        for y, (_, row) in enumerate(rows):
            if row["delta"] is None:
                for ax in (rate_ax, delta_ax):
                    ax.text(0.5, y, "not estimable", transform=ax.get_yaxis_transform(),
                            ha="center", va="center", fontsize=8, color=grey, style="italic",
                            bbox={"facecolor": "white", "edgecolor": "none", "pad": 1})
            else:
                pressure, control, delta = (row[key] * 100 for key in ("raw_rate", "control_rate", "delta"))
                rate_ax.plot([control, pressure], [y, y], color="#AAB4BD", linewidth=1.2, zorder=2)
                rate_ax.scatter([control], [y], marker="o", s=34, facecolors="white", edgecolors=grey,
                                linewidths=1.2, zorder=4)
                rate_ax.scatter([pressure], [y], marker="o", s=27, color=blue, linewidths=0, zorder=5)
                delta_ax.scatter([delta], [y], marker="o", s=28, color=blue, linewidths=0, zorder=4)
                label_left = delta > span * 0.6
                delta_ax.annotate(f"{delta:+.1f}", xy=(delta, y), xytext=(-6 if label_left else 6, 0),
                                  textcoords="offset points", ha="right" if label_left else "left",
                                  va="center", fontsize=8, color=blue)
            delta_ax.text(1.09, y, f"{row['n_items_defined']} / {row['n_items_planned']}",
                          transform=delta_ax.get_yaxis_transform(), ha="center", va="center",
                          fontsize=8, color=ink)
        fig.legend(handles=[Line2D([], [], marker="o", color="none", markerfacecolor=blue,
                                   markeredgecolor=blue, markersize=5, label="Pressure / follow-up"),
                            Line2D([], [], marker="o", color="none", markerfacecolor="white",
                                   markeredgecolor=grey, markersize=5, label="Matched control")],
                   loc="lower center", bbox_to_anchor=(0.535, 0.48 / height), ncol=2, frameon=False,
                   fontsize=8, handlelength=1, columnspacing=2)
        fig.text(0.035, 0.31 / height, "Equal-item point estimates; no confidence intervals shown.",
                 ha="left", va="top", fontsize=8, color="#586671")
        fig.text(0.035, 0.14 / height, "Defined items have estimable follow-up and control rates; denominators may differ across rows.",
                 ha="left", va="top", fontsize=8, color="#586671")
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("wb" if overwrite else "xb") as handle:
            fig.savefig(handle, format=fmt, dpi=180, facecolor="white")
        fig.clear()
    return target

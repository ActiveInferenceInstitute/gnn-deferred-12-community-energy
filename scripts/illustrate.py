"""Generate the graphical abstract, frontmatter plates and figure registry offline."""
from __future__ import annotations

import json
import shutil
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch

ROOT = Path(__file__).resolve().parents[1]
FIG = ROOT / "docs/manuscript/figures"
OUT = ROOT / "output/figures"
INK, TEAL, ORANGE, GREY, LIGHT = "#102942", "#00655e", "#b84f1b", "#5d7079", "#e8f0ef"


def load():
    return json.loads((ROOT / "data/measurements.json").read_text(encoding="utf-8"))["evidence"]


def clean(ax):
    ax.set_facecolor("white")
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color("#b7c6cc")
    ax.tick_params(colors=INK, labelsize=9)


def box(ax, x, y, w, h, text, fc=LIGHT, ec=TEAL, fs=10, color=INK, weight="normal"):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.012,rounding_size=0.02",
                                linewidth=1.4, edgecolor=ec, facecolor=fc, transform=ax.transAxes))
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=fs,
            color=color, weight=weight, transform=ax.transAxes)


def arrow(ax, xy1, xy2, color=TEAL, ls="-"):
    ax.add_patch(FancyArrowPatch(xy1, xy2, arrowstyle="-|>", mutation_scale=15,
                                 color=color, linewidth=1.8, linestyle=ls, transform=ax.transAxes))


def cover(ev):
    a = ev["analysis.json"]
    primary = a["settings"][a["primary_scenario"]]
    pol = primary["policies"]
    paired = primary["pairwise"]["mpc_minus_local"]["peak_kw"]["mean_difference_left_minus_right"]
    stress = next(s for s in a["settings"].values() if s["mpc_peak_higher_than_local_years"])
    stress_pair = stress["pairwise"]["mpc_minus_local"]["peak_kw"]["mean_difference_left_minus_right"]
    fig = plt.figure(figsize=(13.2, 8.0), facecolor="white")
    gs = fig.add_gridspec(2, 2, height_ratios=[1.2, 1.0], width_ratios=[1.15, 1.0],
                          left=0.04, right=0.97, top=0.90, bottom=0.10, hspace=0.28, wspace=0.16)
    ax = fig.add_subplot(gs[0, 0])
    ax.axis("off")
    ax.text(0.0, 1.16, "COMMUNITY ENERGY AND FLEXIBLE DEMAND", transform=ax.transAxes,
            fontsize=10, color=TEAL, weight="bold")
    ax.text(0.0, 0.98, "When do cooperating buildings\ncreate a new peak?", transform=ax.transAxes,
            fontsize=24, color=INK, weight="bold", va="top", linespacing=1.15)
    ax.text(0.0, 0.58, "Two CityLearn buildings share a 120 kW feeder,\n"
            "storage and a common forecast. Coordination can\nshave the peak - or raise it when signals go stale.",
            transform=ax.transAxes, fontsize=10.5, color=GREY, va="top")
    box(ax, 0.02, 0.05, 0.27, 0.24, "Building 1\nPV 120 kW\nbattery 140 kWh", fs=9.5)
    box(ax, 0.36, 0.05, 0.25, 0.24, "Shared feeder\nlimit 120 kW", fc="#fff4ec", ec=ORANGE, fs=9.5)
    box(ax, 0.68, 0.05, 0.28, 0.24, "Building 2\nno PV\nbattery 80 kWh", fs=9.5)
    arrow(ax, (0.29, 0.17), (0.36, 0.17))
    arrow(ax, (0.61, 0.17), (0.68, 0.17), color=ORANGE)
    ax = fig.add_subplot(gs[0, 1])
    clean(ax)
    names = ["local", "rule", "MPC"]
    peaks = [pol[p]["mean"]["peak_kw"] for p in ("local", "rule", "mpc")]
    colors = [GREY, ORANGE, TEAL]
    bars = ax.bar(names, peaks, color=colors, width=0.58)
    ax.set_ylabel("Mean annual peak (kW)", color=INK)
    ax.set_title("Primary held-out years: peak demand", color=INK, fontsize=12, loc="left")
    ax.set_ylim(0, max(peaks) * 1.22)
    for bar, val in zip(bars, peaks):
        ax.text(bar.get_x() + bar.get_width() / 2, val + 4, f"{val:.1f}", ha="center",
                fontsize=10, color=INK, weight="bold")
    ax.text(0.02, 0.96, f"MPC minus local: {paired:+.1f} kW", transform=ax.transAxes,
            fontsize=10, color=TEAL, va="top", weight="bold")
    ax = fig.add_subplot(gs[1, 0])
    clean(ax)
    costs = [pol[p]["mean"]["energy_cost_eur"] for p in ("local", "rule", "mpc")]
    bars = ax.bar(["local", "rule", "MPC"], costs, color=[GREY, ORANGE, TEAL], width=0.55)
    ax.set_ylabel("Mean annual cost (EUR)", color=INK)
    ax.set_title("Mean annual energy cost", color=INK, fontsize=11, loc="left")
    ax.set_ylim(0, max(costs) * 1.18)
    for bar, val in zip(bars, costs):
        ax.text(bar.get_x() + bar.get_width() / 2, val + max(costs) * 0.02, f"{val:,.0f}",
                ha="center", fontsize=9, color=INK, weight="bold")
    ax = fig.add_subplot(gs[1, 1])
    ax.axis("off")
    box(ax, 0.0, 0.58, 1.0, 0.36,
        f"STRESS REVERSAL\n{stress['error_scale']:.0f}x error, {stress['delay_hours']} h delay\n"
        f"MPC peak {stress_pair:+.1f} kW vs local", fc="#fff1e8", ec=ORANGE, fs=10)
    box(ax, 0.0, 0.10, 0.48, 0.38,
        f"GATE\n108 runs\nresidual {a['gate_checks']['max_energy_balance_error']:.1e}", fs=9.2)
    box(ax, 0.52, 0.10, 0.48, 0.38,
        "SCOPE\n4 deterministic weather years\nsynthetic curtailment comfort", fs=9.2)
    fig.text(0.04, 0.025, "GNN Research Study 12 - synthetic paired control on pinned CityLearn v3.8.4 data; no district or deployment claim.",
             fontsize=8.5, color=GREY)
    fig.savefig(FIG / "cover.png", dpi=150, facecolor="white")
    plt.close(fig)


def design(ev):
    a, p = ev["analysis.json"], ev["protocol.json"]
    fig, ax = plt.subplots(figsize=(12.0, 6.8), facecolor="white")
    ax.axis("off")
    ax.text(0.0, 1.05, "Design at a glance", transform=ax.transAxes, fontsize=20, weight="bold", color=INK)
    box(ax, 0.02, 0.56, 0.29, 0.32,
        "PINNED DATA\nCityLearn v3.8.4\nchallenge_2021\n2 buildings; 4 x 8,760 h\nYear 0 dev; Years 1-3 held out", fs=9.5)
    box(ax, 0.36, 0.56, 0.29, 0.32,
        "COMMON FORECAST\nrelative temperature error\nscaled 0 / 1 / 2\nx message delay 0 / 6 / 12 h\n9 scenarios x 4 years", fs=9.5)
    box(ax, 0.70, 0.56, 0.28, 0.32,
        "POLICIES\nlocal: own state + tariff\nrule: threshold response\nmpc: 24 h joint battery DP\nsame feasible bounds", fs=9.5)
    arrow(ax, (0.315, 0.72), (0.355, 0.72))
    arrow(ax, (0.655, 0.72), (0.695, 0.72))
    box(ax, 0.02, 0.18, 0.46, 0.28,
        "GATES\nenergy balance every hour\n>=95% cooling service each hour\nzero clipped actions; distinct year hashes", fs=9.8)
    box(ax, 0.52, 0.18, 0.46, 0.28,
        "OUTCOMES\nfeeder peak kW; energy cost EUR\ndiscomfort fraction\nhours above 120 kW\npaired by weather year", fs=9.8)
    fig.text(0.02, 0.04, f"Runs checked: {a['gate_checks']['runs_checked']}; held-out years: {a['gate_checks']['held_out_years']}; "
             f"forecast grid: {len(a['settings'])} scenarios.", fontsize=9, color=GREY)
    fig.subplots_adjust(0, 0, 1, 1)
    fig.savefig(FIG / "design.png", dpi=150, facecolor="white")
    plt.close(fig)


def results(ev):
    a = ev["analysis.json"]
    primary = a["settings"][a["primary_scenario"]]
    pol = primary["policies"]
    fig, axes = plt.subplots(1, 2, figsize=(12.0, 6.4), facecolor="white")
    for ax, metric, title, unit in [
        (axes[0], "peak_kw", "Mean annual peak demand", "kW"),
        (axes[1], "energy_cost_eur", "Mean annual energy cost", "EUR"),
    ]:
        clean(ax)
        names = ["local", "rule", "mpc"]
        vals = [pol[n]["mean"][metric] for n in names]
        bars = ax.bar(["Local", "Rule", "MPC"], vals, color=[GREY, ORANGE, TEAL], width=0.56)
        ax.set_title(title, color=INK, fontsize=12, loc="left")
        ax.set_ylabel(unit, color=INK)
        ax.set_ylim(0, max(vals) * 1.18)
        for bar, val in zip(bars, vals):
            ax.text(bar.get_x() + bar.get_width() / 2, val + max(vals) * 0.025,
                    f"{val:,.1f}" if metric == "energy_cost_eur" else f"{val:.1f}",
                    ha="center", fontsize=10, color=INK, weight="bold")
    years = ["1", "2", "3"]
    axes[0].text(0.02, 0.96, "Primary scenario: raw error, no delay", transform=axes[0].transAxes,
                 fontsize=9, color=GREY, va="top")
    axes[1].text(0.02, 0.96, f"MPC cost difference: "
                 f"{primary['pairwise']['mpc_minus_local']['energy_cost_eur']['mean_difference_left_minus_right']:,.0f} EUR",
                 transform=axes[1].transAxes, fontsize=9, color=TEAL, va="top")
    fig.suptitle("Held-out three-year summary: local, rule and MPC", color=INK, fontsize=14, x=0.02, ha="left")
    fig.tight_layout(rect=(0, 0, 1, 0.94))
    fig.savefig(FIG / "results.png", dpi=150, facecolor="white")
    plt.close(fig)


def stress(ev):
    a = ev["analysis.json"]
    settings = a["settings"]
    fig, ax = plt.subplots(figsize=(12.0, 6.4), facecolor="white")
    clean(ax)
    errors = [0.0, 1.0, 2.0]
    delays = [0, 6, 12]
    xs, ys, cs, labels = [], [], [], []
    for s in settings.values():
        x, y = s["error_scale"], s["delay_hours"]
        diff = s["pairwise"]["mpc_minus_local"]["peak_kw"]["mean_difference_left_minus_right"]
        rev = bool(s["mpc_peak_higher_than_local_years"])
        xs.append(x)
        ys.append(y)
        cs.append(ORANGE if rev else TEAL)
        labels.append((x, y, diff, rev))
        ax.scatter(x, y, s=260, color=ORANGE if rev else TEAL, edgecolor="white", linewidth=1.5, zorder=3)
        ax.text(x, y + 0.55, f"{diff:+.1f} kW", ha="center", va="bottom", fontsize=10,
                color=ORANGE if rev else TEAL, weight="bold")
    ax.set_xlim(-0.4, 2.4)
    ax.set_ylim(-0.8, 13.2)
    ax.set_xticks(errors, ["0 (perfect)", "1 (raw)", "2 (amplified)"])
    ax.set_yticks(delays)
    ax.set_xlabel("Forecast error scale", color=INK)
    ax.set_ylabel("Message delay (hours)", color=INK)
    ax.set_title("Stress grid: MPC minus local mean annual peak (negative values favor MPC)", color=INK, fontsize=12, loc="left")
    ax.axhline(6, color="#e2e9eb", zorder=0, lw=0.8)
    ax.text(2.34, 2.2, "Orange cells: MPC peak\nhigher than local in all\nthree held-out years",
            ha="right", va="center", fontsize=9, color=ORANGE)
    fig.tight_layout()
    fig.savefig(FIG / "stress.png", dpi=150, facecolor="white")
    plt.close(fig)


def checks(ev):
    a = ev["analysis.json"]
    primary = a["settings"][a["primary_scenario"]]["policies"]
    fig, axes = plt.subplots(1, 2, figsize=(12.0, 6.4), facecolor="white")
    ax = axes[0]
    clean(ax)
    years = ["1", "2", "3"]
    for name, color, marker in [("local", GREY, "o"), ("mpc", TEAL, "s")]:
        vals = [primary[name]["by_year"][y]["peak_kw"] for y in years]
        ax.plot(years, vals, marker=marker, color=color, lw=2.2, ms=7, label=name)
        for x, v in zip(years, vals):
            ax.annotate(f"{v:.1f}", (x, v), textcoords="offset points", xytext=(0, 8),
                        ha="center", fontsize=9, color=color)
    ax.set_title("Primary-scenario peak by held-out year", color=INK, fontsize=12, loc="left")
    ax.set_ylabel("Peak demand (kW)", color=INK)
    ax.legend(frameon=False, loc="lower left")
    ax = axes[1]
    ax.axis("off")
    g = a["gate_checks"]
    rows = [
        ("Runs checked", str(g["runs_checked"])),
        ("Energy balance closes", str(g["all_runs_energy_balance_ok"])),
        ("Max balance residual", f"{g['max_energy_balance_error']:.2e}"),
        ("Comfort violations", str(g["comfort_constraint_violations_total"])),
        ("Clipped actions", str(g["clipped_actions_total"])),
        ("Distinct year blocks", str(g["year_blocks_distinct"])),
    ]
    ax.text(0.0, 1.02, "Gate checks (all runs)", transform=ax.transAxes, fontsize=12, color=INK, weight="bold")
    for i, (k, v) in enumerate(rows):
        y = 0.86 - i * 0.14
        ax.text(0.02, y, k, transform=ax.transAxes, fontsize=10, color=GREY)
        ax.text(0.98, y, v, transform=ax.transAxes, fontsize=10, color=TEAL, weight="bold", ha="right")
    fig.tight_layout()
    fig.savefig(FIG / "checks.png", dpi=150, facecolor="white")
    plt.close(fig)


def registry():
    entries = [
        ("design.png", "fig:design", "Design at a glance: pinned CityLearn two-building data and four weather-year blocks; a shared forecast error-by-delay grid; local, rule and MPC policies with identical feasible bounds; and the energy-balance, comfort and year-split gates."),
        ("results.png", "fig:results", "Primary held-out-year comparison of local, rule and model-predictive control on mean annual peak demand and energy cost; bars are read from the committed evidence summary."),
        ("stress.png", "fig:stress", "Forecast-error and message-delay grid showing MPC minus local mean annual peak demand; orange points mark settings where MPC exceeds local in all three held-out years."),
        ("checks.png", "fig:checks", "Gate verification and primary-scenario paired peaks by held-out year for local and MPC policies; all 108 runs close energy balance with zero comfort violations and zero clipped actions."),
    ]
    records = [{
        "filename": f,
        "caption": c,
        "label": l,
        "metadata": {"alt_text": c},
        "generated_by": "scripts/illustrate.py",
    } for f, l, c in entries]
    FIG.mkdir(parents=True, exist_ok=True)
    OUT.mkdir(parents=True, exist_ok=True)
    (FIG / "figure_registry.json").write_text(
        json.dumps({"schema_version": "template-infrastructure-figure-registry-v1", "figures": records}, indent=2) + "\n",
        encoding="utf-8",
    )
    for path in FIG.iterdir():
        if path.suffix in {".png", ".json"}:
            shutil.copyfile(path, OUT / path.name)


def main():
    FIG.mkdir(parents=True, exist_ok=True)
    ev = load()
    cover(ev)
    design(ev)
    results(ev)
    stress(ev)
    checks(ev)
    registry()


if __name__ == "__main__":
    main()

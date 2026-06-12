#!/usr/bin/env python3
"""
generate_figures.py — Generate all publication-quality figures for the metadata leakage paper.

Run: python3 generate_figures.py
Outputs all figures to ../figures/ as PDF and PNG.
"""

import os
import json
import math
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import matplotlib.ticker as ticker
from matplotlib.patches import FancyBboxPatch

BASE = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE, "..", "data", "processed")
RESULTS_DIR = os.path.join(BASE, "..", "data", "results")
FIG_DIR = os.path.join(BASE, "..", "figures")
os.makedirs(FIG_DIR, exist_ok=True)

# ---------------------------------------------------------------------------
# Academic style
# ---------------------------------------------------------------------------

plt.rcParams.update({
    "font.family":       "serif",
    "font.size":         10,
    "axes.titlesize":    11,
    "axes.labelsize":    10,
    "xtick.labelsize":   9,
    "ytick.labelsize":   9,
    "legend.fontsize":   9,
    "figure.dpi":        150,
    "pdf.fonttype":      42,
    "axes.spines.top":   False,
    "axes.spines.right": False,
    "axes.grid":         False,
})

# Colour-blind safe palette (Wong 2011)
PALETTE = {
    "whatsapp":   "#009E73",
    "messenger":  "#0072B2",
    "telegram":   "#56B4E9",
    "signal":     "#E69F00",
    "imessage":   "#D55E00",
    "rcs":        "#CC79A7",
}
CB_COLORS = list(PALETTE.values())


def save(fig, name: str) -> None:
    pdf_path = os.path.join(FIG_DIR, f"{name}.pdf")
    png_path = os.path.join(FIG_DIR, f"{name}.png")
    fig.savefig(pdf_path, bbox_inches="tight")
    fig.savefig(png_path, bbox_inches="tight", dpi=150)
    plt.close(fig)
    print(f"[+] {name}.pdf / .png")


# ---------------------------------------------------------------------------
# Figure 1: Platform Leakage Radar Chart
# ---------------------------------------------------------------------------

def fig1_radar():
    categories = ["Identity\nLeakage", "Presence\nDisclosure", "Network\nExposure",
                  "Social\nGraph", "Behavioural\nInference"]
    N = len(categories)

    # H=3, M=2, L=1 ratings derived from Table 1 in the paper
    data = {
        "WhatsApp":  [3, 3, 2, 3, 3],
        "Messenger": [3, 3, 3, 3, 3],
        "Telegram":  [3, 2, 2, 3, 2],
        "Signal":    [2, 1, 1, 2, 1],
        "iMessage":  [2, 2, 1, 1, 2],
        "RCS":       [3, 3, 3, 3, 2],
    }
    colors = CB_COLORS

    angles = [n / N * 2 * math.pi for n in range(N)]
    angles += angles[:1]

    fig, ax = plt.subplots(figsize=(5.5, 5.5), subplot_kw=dict(polar=True))

    ax.set_theta_offset(math.pi / 2)
    ax.set_theta_direction(-1)
    ax.set_xticks(angles[:-1])
    ax.set_xticklabels(categories, size=8.5)
    ax.set_ylim(0, 3)
    ax.set_yticks([1, 2, 3])
    ax.set_yticklabels(["Low", "Med", "High"], size=7.5, color="grey")
    ax.grid(color="grey", linestyle="--", linewidth=0.5, alpha=0.5)

    for (name, vals), color in zip(data.items(), colors):
        vals_plot = vals + vals[:1]
        ax.plot(angles, vals_plot, linewidth=1.8, color=color, label=name)
        ax.fill(angles, vals_plot, alpha=0.07, color=color)

    ax.legend(loc="upper right", bbox_to_anchor=(1.35, 1.15),
              framealpha=0.9, edgecolor="none")
    ax.set_title("Platform Metadata Leakage Profile", pad=18, fontsize=11, fontweight="bold")

    fig.text(0.5, -0.02, "SYNTHETIC DATA — Research purposes only",
             ha="center", fontsize=7, color="grey", style="italic")
    save(fig, "fig1_radar_leakage")


# ---------------------------------------------------------------------------
# Figure 2: Presence Heatmap
# ---------------------------------------------------------------------------

def fig2_heatmap():
    df = pd.read_csv(os.path.join(DATA_DIR, "presence_logs.csv"), comment="#")
    df["timestamp"] = pd.to_datetime(df["timestamp"])
    df["hour"] = df["timestamp"].dt.hour
    df["dow"]  = df["timestamp"].dt.dayofweek   # 0=Mon

    # Aggregate over both platforms (combined user activity)
    heatmap = np.zeros((7, 24), dtype=float)
    for _, row in df.iterrows():
        heatmap[row["dow"], row["hour"]] += 1

    # Normalise per row (day) so weekends vs weekdays are comparable
    row_max = heatmap.max(axis=1, keepdims=True)
    row_max[row_max == 0] = 1
    heatmap_norm = heatmap / row_max

    fig, ax = plt.subplots(figsize=(7, 3))
    im = ax.imshow(heatmap_norm, aspect="auto", cmap="YlOrRd", vmin=0, vmax=1,
                   origin="upper", interpolation="nearest")

    ax.set_xlabel("Hour of Day (UTC+5:30)")
    ax.set_ylabel("Day of Week")
    ax.set_xticks(range(0, 24, 2))
    ax.set_xticklabels([f"{h:02d}:00" for h in range(0, 24, 2)], rotation=45, ha="right")
    ax.set_yticks(range(7))
    ax.set_yticklabels(["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"])

    cb = fig.colorbar(im, ax=ax, shrink=0.85, label="Relative Activity Intensity")
    cb.ax.tick_params(labelsize=8)

    ax.set_title("Online Presence Heatmap (30-Day Observation Window)", fontweight="bold")
    ax.axvline(x=8.5,  color="white", lw=1.0, linestyle="--", alpha=0.7)
    ax.axvline(x=17.5, color="white", lw=1.0, linestyle="--", alpha=0.7)
    ax.axhline(y=4.5,  color="white", lw=1.0, linestyle="--", alpha=0.7)

    fig.text(0.5, -0.08, "SYNTHETIC DATA — Research purposes only",
             ha="center", fontsize=7, color="grey", style="italic")
    fig.tight_layout()
    save(fig, "fig2_presence_heatmap")


# ---------------------------------------------------------------------------
# Figure 3: Schedule Reconstruction Error
# ---------------------------------------------------------------------------

def fig3_schedule():
    with open(os.path.join(RESULTS_DIR, "stats_presence.json")) as f:
        stats = json.load(f)

    sr = stats["schedule_reconstruction"]["schedule_reconstruction"]
    series = stats["schedule_reconstruction"]["cumulative_mae_series"]

    attrs     = ["wake_time", "sleep_time", "work_start", "work_end"]
    labels    = ["Wake Time", "Sleep Time", "Work Start", "Work End"]
    colors_sr = ["#0072B2", "#D55E00", "#009E73", "#CC79A7"]

    fig, axes = plt.subplots(1, 2, figsize=(8, 3.5))

    # Left: bar chart of final MAE + std
    ax = axes[0]
    maes  = [sr[a]["mae_minutes"]    for a in attrs if a in sr]
    stds  = [sr[a]["std_minutes"]    for a in attrs if a in sr]
    valid = [labels[i] for i, a in enumerate(attrs) if a in sr]
    x = range(len(valid))
    bars = ax.bar(x, maes, color=colors_sr[:len(valid)], width=0.55,
                  zorder=3, edgecolor="white", linewidth=0.5)
    ax.errorbar(x, maes, yerr=stds, fmt="none", color="black",
                capsize=4, linewidth=1.2, zorder=4)
    ax.axhline(30, color="red", linestyle="--", linewidth=1.2, label="30-min threshold")
    ax.set_xticks(x)
    ax.set_xticklabels(valid, rotation=15, ha="right")
    ax.set_ylabel("MAE (minutes)")
    ax.set_title("Final Reconstruction Error", fontweight="bold")
    ax.legend(fontsize=8)
    ax.set_ylim(0, max(stds) * 1.2 + max(maes) * 1.1 + 5)
    ax.set_ylim(0, 65)

    # Right: cumulative MAE over days
    ax2 = axes[1]
    days = list(range(1, 31))
    for i, a in enumerate(attrs):
        if a in series:
            s = series[a]
            ax2.plot(days[:len(s)], s, color=colors_sr[i], linewidth=1.8, label=labels[i])
    ax2.axhline(30, color="red", linestyle="--", linewidth=1.2, label="30-min threshold")
    ax2.axvline(14, color="grey", linestyle=":", linewidth=1.0, label="Day 14")
    ax2.set_xlabel("Observation Window (days)")
    ax2.set_ylabel("Cumulative MAE (minutes)")
    ax2.set_title("Error Convergence over Time", fontweight="bold")
    ax2.legend(fontsize=7.5, loc="upper right")
    ax2.set_xlim(1, 30)
    ax2.set_ylim(0, 65)

    fig.suptitle("Schedule Reconstruction Accuracy from Presence Metadata",
                 fontsize=11, fontweight="bold", y=1.02)
    fig.text(0.5, -0.04, "SYNTHETIC DATA — Research purposes only",
             ha="center", fontsize=7, color="grey", style="italic")
    fig.tight_layout()
    save(fig, "fig3_schedule_reconstruction")


# ---------------------------------------------------------------------------
# Figure 4: Response Latency Violin Plot
# ---------------------------------------------------------------------------

def fig4_latency():
    df = pd.read_csv(os.path.join(DATA_DIR, "response_latency.csv"), comment="#")
    df["latency_log"] = np.log1p(df["latency_minutes"])

    contact_labels = {
        "A": "A — Close\nFriend",
        "B": "B — Colleague",
        "C": "C — Family",
        "D": "D — Acquaintance",
        "E": "E — Unknown",
    }
    order = ["A", "B", "C", "D", "E"]
    colors_lat = ["#009E73", "#0072B2", "#D55E00", "#CC79A7", "#56B4E9"]

    fig, ax = plt.subplots(figsize=(7, 4))

    parts = ax.violinplot(
        [df[df["contact_id"] == cid]["latency_log"].values for cid in order],
        positions=range(1, len(order)+1),
        showmedians=True,
        widths=0.7,
    )

    for i, (pc, color) in enumerate(zip(parts["bodies"], colors_lat)):
        pc.set_facecolor(color)
        pc.set_alpha(0.55)
        pc.set_edgecolor("none")

    parts["cmedians"].set_color("black")
    parts["cmedians"].set_linewidth(1.8)
    for key in ["cmins", "cmaxes", "cbars"]:
        parts[key].set_color("grey")
        parts[key].set_linewidth(0.8)

    ax.set_xticks(range(1, len(order)+1))
    ax.set_xticklabels([contact_labels[c] for c in order])
    yticks = [0, np.log1p(5), np.log1p(30), np.log1p(120), np.log1p(720)]
    ax.set_yticks(yticks)
    ax.set_yticklabels(["0", "5", "30", "120", "720"])
    ax.set_ylabel("Response Latency (minutes, log scale)")
    ax.set_xlabel("Contact Type")
    ax.set_title("Response Latency Distribution by Contact Type", fontweight="bold")

    annotation = (
        "Median latency separates contact priority:\n"
        "Contact A (3 min) vs Contact E (720 min)"
    )
    ax.text(0.97, 0.97, annotation, transform=ax.transAxes,
            ha="right", va="top", fontsize=8, color="#555555",
            bbox=dict(boxstyle="round,pad=0.3", fc="white", ec="lightgrey", alpha=0.8))

    fig.text(0.5, -0.04, "SYNTHETIC DATA — Research purposes only",
             ha="center", fontsize=7, color="grey", style="italic")
    fig.tight_layout()
    save(fig, "fig4_latency_violin")


# ---------------------------------------------------------------------------
# Figure 5: APB Completeness Over Time
# ---------------------------------------------------------------------------

def fig5_apb():
    with open(os.path.join(RESULTS_DIR, "stats_presence.json")) as f:
        stats = json.load(f)

    apb = stats["apb_completeness"]
    days = apb["days"]
    completeness = apb["completeness_by_platform"]
    day_80 = apb["days_to_80pct_completeness"]

    platform_colors = {
        "WhatsApp":       "#009E73",
        "Telegram":       "#56B4E9",
        "Signal":         "#E69F00",
        "Cross-platform": "#0072B2",
    }
    linestyles = {
        "WhatsApp":       "-",
        "Telegram":       "--",
        "Signal":         ":",
        "Cross-platform": "-.",
    }

    fig, ax = plt.subplots(figsize=(7, 4))

    for name, vals in completeness.items():
        color = platform_colors.get(name, "grey")
        ls = linestyles.get(name, "-")
        lw = 2.2 if name == "Cross-platform" else 1.8
        ax.plot(days, [v*100 for v in vals], color=color, linestyle=ls,
                linewidth=lw, label=name)
        d80 = day_80.get(name)
        if d80:
            v80 = completeness[name][d80-1] * 100
            ax.scatter([d80], [v80], color=color, zorder=5, s=40)
            offset = 1.5 if name != "Signal" else 0
            ax.annotate(f"Day {d80}", xy=(d80, v80),
                        xytext=(d80 + 1, v80 + offset),
                        fontsize=7.5, color=color, va="bottom")

    ax.axhline(80, color="red", linestyle="--", linewidth=1.0, alpha=0.7, label="80% threshold")
    ax.set_xlabel("Observation Window (days)")
    ax.set_ylabel("APB Completeness (%)")
    ax.set_title("Adversarial Persona Build (APB) Completeness Over Time", fontweight="bold")
    ax.set_xlim(1, 30)
    ax.set_ylim(0, 105)
    ax.legend(loc="lower right", framealpha=0.9, edgecolor="none")

    # Highlight cross-platform amplification region
    cp_day = day_80.get("Cross-platform", 9)
    wa_day = day_80.get("WhatsApp", 15)
    if cp_day and wa_day:
        ax.axvspan(cp_day, wa_day, alpha=0.06, color="#0072B2")
        ax.text((cp_day + wa_day) / 2, 35,
                f"↔ {wa_day - cp_day} days\nadvantage",
                ha="center", fontsize=8, color="#0072B2", style="italic")

    fig.text(0.5, -0.04, "SYNTHETIC DATA — Research purposes only",
             ha="center", fontsize=7, color="grey", style="italic")
    fig.tight_layout()
    save(fig, "fig5_apb_completeness")


# ---------------------------------------------------------------------------
# Figure 6: Platform MLS Bar Chart
# ---------------------------------------------------------------------------

def fig6_mls():
    with open(os.path.join(RESULTS_DIR, "stats_presence.json")) as f:
        stats = json.load(f)

    leakage = stats["platform_leakage_analysis"]
    rankings = leakage["platform_rankings"]
    cat_scores = leakage["category_sub_scores"]

    platforms = [e["platform"].title() for e in rankings]
    mls_vals  = [e["mls"] for e in rankings]
    raw_names = [e["platform"] for e in rankings]

    categories  = ["identity", "presence", "network", "social", "behavioral", "content"]
    cat_colors  = ["#0072B2", "#009E73", "#D55E00", "#CC79A7", "#E69F00", "#56B4E9"]
    cat_labels  = ["Identity", "Presence", "Network", "Social", "Behavioural", "Content"]

    fig, ax = plt.subplots(figsize=(7, 4.5))

    y = np.arange(len(platforms))
    bar_h = 0.6

    # Composite MLS as background bar
    bg_colors = []
    for v in mls_vals:
        if v >= 6.0:
            bg_colors.append("#ffcccc")
        elif v >= 4.5:
            bg_colors.append("#fff3cc")
        else:
            bg_colors.append("#ccffcc")

    ax.barh(y, mls_vals, height=bar_h * 1.6, color=bg_colors, alpha=0.5,
            zorder=1, edgecolor="none")

    # Stacked per-category sub-bars
    left_vals = np.zeros(len(platforms))
    for cat, color, label in zip(categories, cat_colors, cat_labels):
        cat_vals = []
        for raw in raw_names:
            scores = cat_scores.get(raw, {})
            cat_vals.append(scores.get(cat, 0))
        cat_arr = np.array(cat_vals)
        # Scale sub-bar to fit within composite bar
        scale = np.array(mls_vals) / (np.array(cat_vals).sum() + 1e-9) if False else 1.0
        ax.barh(y, cat_arr * 0.08, left=left_vals, height=bar_h * 0.4,
                color=color, label=label, zorder=3, edgecolor="none", alpha=0.9)
        left_vals += cat_arr * 0.08

    # MLS value labels
    for i, (v, platform) in enumerate(zip(mls_vals, platforms)):
        ax.text(v + 0.05, i, f"{v:.2f}", va="center", fontsize=9, fontweight="bold")

    ax.set_yticks(y)
    ax.set_yticklabels(platforms)
    ax.invert_yaxis()
    ax.set_xlabel("Metadata Leakage Score (MLS)")
    ax.set_title("Platform Metadata Leakage Score Comparison", fontweight="bold")
    ax.set_xlim(0, max(mls_vals) * 1.2)
    ax.axvline(5.0, color="grey", linestyle=":", linewidth=0.8, alpha=0.6)

    # Legend for categories
    handles = [mpatches.Patch(color=c, label=l)
               for c, l in zip(cat_colors, cat_labels)]
    ax.legend(handles=handles, title="Category", loc="lower right",
              fontsize=7.5, title_fontsize=8, framealpha=0.9, edgecolor="none",
              ncol=2)

    # Risk band annotations
    ax.text(6.5, -0.6, "High Risk", color="#cc0000", fontsize=8, style="italic")
    ax.text(4.6, -0.6, "Medium",    color="#cc8800", fontsize=8, style="italic")

    fig.text(0.5, -0.04, "SYNTHETIC DATA — Research purposes only",
             ha="center", fontsize=7, color="grey", style="italic")
    fig.tight_layout()
    save(fig, "fig6_platform_mls")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    print("=" * 55)
    print("Generating publication-quality figures...")
    print("=" * 55)

    fig1_radar()
    fig2_heatmap()
    fig3_schedule()
    fig4_latency()
    fig5_apb()
    fig6_mls()

    print(f"\n[✓] All figures saved to figures/")

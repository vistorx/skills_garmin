#!/usr/bin/env python3
"""Graphique 3 panneaux : volume d'impact / intensite / symptomes par zone.

Usage : python impact_symptom_chart.py data.json

data.json :
{
  "title": "Genoux : symptomes vs impact et intensite",
  "out": "/chemin/sortie.png",
  "weights": {"course": 1.0, "basket": 1.5, "escalade": 0.5, "renfo": 0.5},
  "activities": [{"date": "2026-09-26", "sport": "course", "steps": 9840,
                  "avg_hr": 125, "duration_min": 66}],
  "symptoms": {"genou gauche": [{"date": "2026-09-26", "value": 6, "measured": false}]},
  "events": [{"date": "2026-09-26", "label": "arret douleur"}],
  "shade": [{"start": "2026-10-16", "end": "2026-11-23", "label": "arret course"}],
  "z2": [119, 141],
  "footnote": "texte libre"
}
"""
import datetime as dt
import json
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D

PALETTE = ["#d62728", "#ff7f0e", "#2ca02c", "#1f77b4", "#9467bd", "#8c564b", "#17becf"]


def d(s):
    return dt.date.fromisoformat(s)


cfg = json.load(open(sys.argv[1]))
W = cfg["weights"]
sports = list(W)
C = {s: PALETTE[i % len(PALETTE)] for i, s in enumerate(sports)}
acts = cfg["activities"]
all_dates = [d(a["date"]) for a in acts] + [d(p["date"]) for pts in cfg["symptoms"].values() for p in pts]
start, end = min(all_dates) - dt.timedelta(days=1), max(all_dates) + dt.timedelta(days=1)

fig, (a1, a2, a3) = plt.subplots(3, 1, figsize=(13, 11), sharex=True,
                                 gridspec_kw={"height_ratios": [1.3, 1, 1.1]})
fig.suptitle(cfg["title"], fontsize=15, fontweight="bold", y=0.985)

# 1. Volume d'impact : pas x facteur de charge, empile par sport + cumul 7 jours
days = {}
for a in acts:
    days.setdefault(d(a["date"]), {}).setdefault(a["sport"], 0)
    days[d(a["date"])][a["sport"]] += (a.get("steps") or 0) * W[a["sport"]]
for day in sorted(days):
    bottom = 0
    for s in sports:
        v = days[day].get(s, 0) / 1000
        if v:
            a1.bar(day, v, bottom=bottom, color=C[s], width=0.85)
            bottom += v
rx = [start + dt.timedelta(days=i) for i in range((end - start).days + 1)]
ry = [sum(v for dd, sp in days.items() if 0 <= (x - dd).days < 7 for v in sp.values()) / 1000 for x in rx]
a1b = a1.twinx()
a1b.plot(rx, ry, color="black", lw=2, alpha=0.75)
a1b.set_ylim(0, max(ry) * 1.15 or 1)
a1b.set_ylabel("Cumul 7 jours (k impacts)")
a1.set_ylabel("Impacts du jour\n(k appuis eq. course)")
factors = ", ".join(f"{s} {W[s]:g}" for s in sports)
a1.set_title(f"Volume d'impact - pas x facteur de charge ({factors})", fontsize=10.5, loc="left")
a1.legend(handles=[Line2D([0], [0], color=C[s], lw=8, label=s) for s in sports]
          + [Line2D([0], [0], color="black", lw=2, label="cumul 7 j")],
          loc="upper right", ncol=len(sports) + 1, fontsize=9, frameon=False)
a1.grid(axis="y", alpha=0.3)

# 2. Intensite : FC moyenne, taille = duree
if cfg.get("z2"):
    lo, hi = cfg["z2"]
    a2.axhspan(lo, hi, color="#2ca02c", alpha=0.10)
hrs = [a["avg_hr"] for a in acts if a.get("avg_hr")]
for a in acts:
    if a.get("avg_hr"):
        a2.scatter(d(a["date"]), a["avg_hr"], s=20 + a.get("duration_min", 30) * 3,
                   color=C[a["sport"]], alpha=0.75, edgecolor="white", lw=0.8, zorder=3)
a2.set_ylim(min(hrs) - 8, max(hrs) + 10)
a2.set_ylabel("FC moyenne (bpm)")
a2.set_title("Intensite - FC moyenne par seance (taille = duree)", fontsize=10.5, loc="left")
a2.grid(axis="y", alpha=0.3)

# 3. Symptomes : plein = chiffre par l'athlete, creux = reconstruit
sym_colors = ["#9467bd", "#8c564b", "#e377c2", "#7f7f7f"]
for i, (label, pts) in enumerate(cfg["symptoms"].items()):
    col = sym_colors[i % len(sym_colors)]
    pts = sorted(pts, key=lambda p: p["date"])
    a3.plot([d(p["date"]) for p in pts], [p["value"] for p in pts], color=col, lw=2.2, label=label)
    for p in pts:
        a3.scatter(d(p["date"]), p["value"], s=70, zorder=3,
                   color=col if p["measured"] else "white", edgecolor=col, lw=2)
a3.set_ylim(-0.5, 7.5)
a3.set_ylabel("Douleur (0-10)")
a3.set_title("Symptomes - plein : chiffre par l'athlete / creux : reconstruit depuis ses retours",
             fontsize=10.5, loc="left")
a3.legend(loc="center right", bbox_to_anchor=(0.86, 0.72), fontsize=9, frameon=False)
a3.grid(axis="y", alpha=0.3)

for sh in cfg.get("shade", []):
    for ax in (a1, a2, a3):
        ax.axvspan(d(sh["start"]), d(sh["end"]), color="grey", alpha=0.08, zorder=0)
# Annotations en escalier pour eviter les chevauchements entre evenements proches
last, level = None, 0
for ev in sorted(cfg.get("events", []), key=lambda e: e["date"]):
    x = d(ev["date"])
    level = level + 1 if last and (x - last).days < 7 else 0
    last = x
    for ax in (a1, a2, a3):
        ax.axvline(x, color="black", ls=":", lw=1, alpha=0.5)
    a3.annotate(ev["label"], (x, 7.3 - level * 1.6), ha="center", va="top", fontsize=8,
                bbox=dict(boxstyle="round,pad=0.25", fc="white", ec="grey", alpha=0.9))

a3.xaxis.set_major_locator(mdates.WeekdayLocator(byweekday=mdates.MO))
a3.xaxis.set_major_formatter(mdates.DateFormatter("%d/%m"))
a3.set_xlim(start, end)
if cfg.get("footnote"):
    fig.text(0.01, 0.005, cfg["footnote"], fontsize=8, color="dimgrey")
plt.tight_layout(rect=[0, 0.015, 1, 0.97])
plt.savefig(cfg["out"], dpi=140)
print(cfg["out"])

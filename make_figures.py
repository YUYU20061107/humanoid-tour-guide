#!/usr/bin/env python3
"""Figure from measured results only: results/failure_modes.json -> figures/failure_modes.png"""
import json
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parent
data = json.loads((ROOT / "results/failure_modes.json").read_text())
conds = data["conditions"]
labels = ["none", "pre\np=.4", "mid\np=.4", "mid\np=1", "persist\n5", "persist\n20",
          "persist\n50", "persist\n100", "persist\n200", "elevators\nall cut", "stop\nisolated"]
assert len(labels) == len(conds) == 11
strict = [c["strict_success_rate"] for c in conds]
completed = [c["completed_rate"] for c in conds]
visit = [c["stop_visit_rate"] for c in conds]

fig, (ax, ax2) = plt.subplots(1, 2, figsize=(10, 3.6), gridspec_kw={"width_ratios": [1.7, 1]})
x = range(len(conds))
ax.bar([i - 0.22 for i in x], completed, 0.44, label="completed (flow finished)", color="#9db8d2")
ax.bar([i + 0.22 for i in x], strict, 0.44, label="strict success (all stops + return)", color="#1f4e79")
ax.plot(list(x), visit, "o-", color="#c0504d", ms=3, label="stop visit rate")
ax.set_xticks(list(x), labels, fontsize=7)
ax.set_ylim(0, 1.08); ax.set_ylabel("rate (200 tours/condition)")
ax.set_title("Random edge loss is absorbed;\nstructural cuts are not", fontsize=10)
ax.legend(fontsize=7, frameon=True, loc="center left", bbox_to_anchor=(0.01,0.32)); ax.grid(axis="y", alpha=.25)

persist = [c for c in conds if c["condition"].startswith("persistent_")]
n = [int(c["condition"].split("_")[1]) for c in persist]
ax2.plot(n, [c["mean_cost_m"] for c in persist], "o-", color="#1f4e79")
for c, k in zip(persist, n):
    ax2.annotate(f"{c['mean_cost_m']:.0f}m", (k, c["mean_cost_m"]), fontsize=7,
                 textcoords="offset points", xytext=(0, 5), ha="center")
ax2.set_xlabel("persistent random edges blocked (of 1,402)")
ax2.set_ylabel("mean equivalent distance (m)")
ax2.set_title("Cost rises before success falls\n(200 blocked: strict 0.990)", fontsize=10)
ax2.grid(alpha=.25)
fig.tight_layout()
out = ROOT / "figures/failure_modes.png"
out.parent.mkdir(exist_ok=True)
fig.savefig(out, dpi=300)
print(out, strict[-2:])

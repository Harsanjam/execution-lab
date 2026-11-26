"""Generate the public walkthrough figure from its actual CLI replay JSON."""

import argparse
import json
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("replay", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    case = json.loads(args.replay.read_text(encoding="utf-8"))
    if (case["source"], case["side"], case["shares"]) != ("synthetic/shock/91001", "buy", 12000):
        parser.error("use the 12,000-share shock buy replay for seed 91001")
    market = case["market"]
    steps = list(range(len(market)))
    zone = ZoneInfo("America/New_York")
    labels = [datetime.fromisoformat(q["time"]).astimezone(zone).strftime("%H:%M") for q in market]
    teal, blue, ink, muted = "#006b57", "#476ea5", "#173630", "#4a625b"

    fig, (schedule, depth) = plt.subplots(2, 1, sharex=True, figsize=(10.2, 4.9),
                                         gridspec_kw={"height_ratios": [2.2, 1.0]})
    fig.subplots_adjust(left=.102, right=.965, bottom=.145, top=.81, hspace=.32)
    fig.text(.102, .955, "Buying 12,000 shares through a liquidity shock",
             size=19, weight="bold", va="top", color=ink)
    fig.text(.102, .883, "Five-minute decisions  ·  synthetic market  ·  seed 91001",
             size=10, color=muted)
    for ax in (schedule, depth):
        ax.axvspan(3.5, 8.5, color="#e8efe6", zorder=0)
        ax.axvline(5, color="#8c9d91", linestyle=(0, (2, 3)), linewidth=1.05)
        ax.spines[["top", "right", "left"]].set_visible(False)
        ax.spines["bottom"].set_color("#becbc3")
        ax.tick_params(length=0, pad=5, colors=muted, labelsize=9)
        ax.grid(axis="y", color="#e0e6e0", linewidth=.75)
        ax.set_axisbelow(True)
        ax.set_xlim(-.4, 11.35)
    for strategy, label, color, style in (("learned", "Learned policy", teal, "-"), ("twap", "TWAP", blue, "--")):
        values = [case["shares"] - fill["remaining"] for fill in case["strategies"][strategy]["fills"]]
        schedule.step(steps, values, where="post", color=color, lw=2.4, ls=style, label=label)
        schedule.scatter([5], [values[5]], color=color, edgecolor="white", s=43, zorder=5)
    schedule.set_ylim(0, 12900)
    schedule.set_yticks([0, 4000, 8000, 12000])
    schedule.yaxis.set_major_formatter(FuncFormatter(lambda n, _: f"{n:,.0f}"))
    schedule.set_ylabel("Shares filled", color=ink)
    schedule.legend(loc="upper left", ncols=2, frameon=False, fontsize=9)
    schedule.text(6.1, 11800, "Liquidity shock", fontsize=9, color=muted, ha="center")
    depth.bar(steps, [q["ask_size"] for q in market], color="#8caaa0", width=.60)
    depth.bar(5, market[5]["ask_size"], color=teal, width=.60)
    depth.set_yticks([0, 20000, 40000], ["0", "20,000", "40,000"])
    depth.set_ylabel("Shares at ask", color=ink)
    depth.set_xticks(steps, labels)
    depth.set_xlabel("Decision time (Eastern)", color=ink, fontsize=9, labelpad=10)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(args.output, dpi=160, facecolor="white", metadata={"Software": "Execution Lab"})
    plt.close(fig)


if __name__ == "__main__":
    main()

"""Draws the writeup's figures. Every number is in experiments.md (entry in brackets)."""
import os
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "figures")
INK, GREY, BLUE, RED = "#1f2933", "#9aa5b1", "#2563eb", "#d9480f"
plt.rcParams.update({"font.size": 12, "axes.spines.top": False, "axes.spines.right": False,
                     "text.color": INK, "axes.labelcolor": INK, "axes.edgecolor": GREY})


def save(fig, name):
    fig.savefig(f"{OUT}/{name}.png", dpi=160, bbox_inches="tight", facecolor="white")
    plt.close(fig)


def register():
    # [015] three public entries regraded after adding only the missing register rows
    before, after = [0.357, 0.329, 0.371], [0.846, 0.831, 0.830]
    fig, ax = plt.subplots(figsize=(9, 3.6))
    for y, (b, a) in enumerate(zip(before, after)):
        ax.plot([b, a], [y, y], color=GREY, lw=3, zorder=1)
        ax.scatter(b, y, s=130, color=RED, zorder=2)
        ax.scatter(a, y, s=130, color=BLUE, zorder=2)
        ax.text(b - 0.02, y, f"{b:.2f}", ha="right", va="center", color=RED)
        ax.text(a + 0.02, y, f"{a:.2f}", ha="left", va="center", color=BLUE)
    ax.set_yticks(range(3), ["Public entry A", "Public entry B", "Public entry C"])
    ax.set_ylim(2.6, -0.6)
    ax.set_xlim(0, 1)
    ax.set_xlabel("Score on the roof-deck task")
    ax.set_title("Same design, 2 or 3 more rows of paperwork", loc="left", weight="bold")
    save(fig, "register")


def budget():
    # (US$ at Neon list price, score) before and after one step
    checks = {"Memo, mesh (Neon) [013]": ((3.80, 0.524), (5.20, 0.622)),
              "Memo, fire test, run 1 (GPT) [004]": ((0.54, 0.484), (0.70, 0.532)),
              "Memo, fire test, run 2 (GPT) [004]": ((0.71, 0.452), (0.95, 0.548)),
              "Design, roof deck (Neon) [017]": ((10.13, 0.286), (11.24, 0.357))}
    other = {"Roof deck, 36 more minutes [016]": ((4.80, 0.271), (10.13, 0.286)),
             "Roof deck, after first delivery [023]": ((5.28, 0.329), (7.41, 0.329)),
             "Heat rejection, open reviewer [003, 005]": ((2.51, 0.386), (4.58, 0.386)),
             "Solar memo, open reviewer [004]": ((0.82, 0.918), (1.32, 0.918))}
    fig, ax = plt.subplots(figsize=(9, 5))
    for group, color, label in ((other, GREY, "More work, or an open reviewer"),
                                (checks, BLUE, "Final check against the task")):
        for i, (a, b) in enumerate(group.values()):
            ax.annotate("", b, a, arrowprops={"arrowstyle": "-|>", "color": color, "lw": 2.5})
            ax.scatter(*a, color=color, s=28)
            if i == 0:
                ax.plot([], [], color=color, lw=2.5, label=label)
    for x, y, t in ((3.9, 0.64, "mesh memo"), (1.0, 0.50, "fire-test memo\n(2 runs)"), (1.45, 0.91, "solar memo"),
                    (2.6, 0.40, "heat rejection"), (9.6, 0.375, "roof deck"), (6.6, 0.245, "roof deck"), (5.5, 0.342, "roof deck")):
        ax.text(x, y, t, fontsize=10, color=INK)
    ax.set_xlim(0, 12)
    ax.set_ylim(0.2, 1)
    ax.set_xlabel("Cost of the run so far (US$, Gemini 4 Neon list price)")
    ax.set_ylabel("Task score")
    ax.set_title("What the next dollar buys, inside a single run", loc="left", weight="bold")
    ax.legend(frameon=False, loc="upper right")
    save(fig, "budget")


def losses():
    # share of the task's points: kept, and lost by cause
    rows = [("Roof deck, Neon [023]", 0.329, 0.517, 0.154, "gate closed by credits missing"),
            ("Mesh memo, Neon [013]", 0.622, 17 / 82, 1 - 0.622 - 17 / 82, "question left open")]
    fig, ax = plt.subplots(figsize=(9, 2.9))
    for y, (_, kept, main, rest, text) in enumerate(rows):
        ax.barh(y, kept, color=BLUE)
        ax.barh(y, main, left=kept, color=RED)
        ax.barh(y, rest, left=kept + main, color="#e4e7eb")
        ax.text(kept / 2, y, f"kept {kept:.2f}", ha="center", va="center", color="white")
        ax.text(kept + main / 2, y, f"{text}\n{main:.2f}", ha="center", va="center", color="white", fontsize=9)
        ax.text(kept + main + rest / 2, y, f"other\n{rest:.2f}", ha="center", va="center", fontsize=9)
    ax.set_yticks(range(len(rows)), [r[0].split(" [")[0] for r in rows])
    ax.invert_yaxis()
    ax.set_xlim(0, 1)
    ax.set_xlabel("Share of the task's score")
    ax.set_title("In these two tasks, most of the loss is reporting", loc="left", weight="bold")
    save(fig, "losses")


def architecture():
    fig, ax = plt.subplots(figsize=(11, 3.6))
    ax.axis("off")
    ax.set_xlim(0, 11)
    ax.set_ylim(0, 3.6)
    boxes = [(0.1, "Task\n+ files", "white"), (2.35, "Worker\none conversation,\n40-minute budget", "#dbeafe"),
             (5.15, "Final check\nsame conversation,\ntask text again", "#dbeafe"), (7.95, "Delivery check\ncode only: files exist\nand open", "#e4e7eb")]
    width = [1.6, 2.2, 2.2, 2.2]
    for (x, text, color), w in zip(boxes, width):
        ax.add_patch(FancyBboxPatch((x, 1.7), w, 1.2, boxstyle="round,pad=0.05", fc=color, ec=INK))
        head, _, body = text.partition("\n")
        ax.text(x + w / 2, 2.62, head, ha="center", va="center", weight="bold")
        ax.text(x + w / 2, 2.12, body, ha="center", va="center", fontsize=10)
    for a, b in ((1.78, 2.27), (4.63, 5.07), (7.43, 7.87)):
        ax.annotate("", (b, 2.3), (a, 2.3), arrowprops={"arrowstyle": "-|>", "color": INK, "lw": 1.8})
    ax.annotate("", (3.45, 1.6), (9.05, 1.6), arrowprops={"arrowstyle": "-|>", "color": RED, "lw": 1.8, "connectionstyle": "arc3,rad=-0.22"})
    ax.text(6.25, 0.55, "missing or broken file: back to the worker, at most twice", ha="center", color=RED, fontsize=10)
    ax.text(3.45, 3.2, "past 150k tokens: restart from the task and the model's own notes", ha="center", fontsize=9.5)
    save(fig, "architecture")


def score_cost():
    # (US$ at list price, score), one point per scored run of this harness on a competition model
    runs = {"Gemini 4 Neon": (BLUE, [(7.41, 0.329, "roof deck"), (6.16, 0.271, "roof deck"), (5.20, 0.622, "mesh memo"),
                                     (8.39, 0.833, "cable sizing"), (8.40, 0.844, "roof deck")]),  # [023, 024, 013, 026, 030]
            "Gemini Helium": (RED, [(4.63, 0.300, "roof deck"), (2.41, 0.524, "mesh memo")]),  # [027, 031]
            "Claude Sonnet 5.6": (INK, [(2.04, 0.314, "roof deck"), (1.23, 0.634, "mesh memo"), (2.22, 0.868, "cable sizing"),
                                          (3.86, 0.386, "heat rejection"), (2.26, 0.271, "seismic"), (2.01, 0.267, "wind")])}  # [033 to 036, 041]
    fig, ax = plt.subplots(figsize=(9, 4.2))
    for name, (color, points) in runs.items():
        ax.scatter([p[0] for p in points], [p[1] for p in points], s=90, color=color, label=name)
        for x, y, task in points:
            left = task == "wind"  # its label would cover the seismic point
            low = task == "cable sizing" and x > 8  # the roof deck point is right above it
            ax.text(x + (0 if low else -0.13 if left else 0.13), y - (0.065 if low else 0), task, fontsize=10, color=color,
                    va="center", ha="center" if low else "right" if left else "left")
    ax.set_xlim(0, 10)
    ax.set_ylim(0.2, 1)
    ax.set_xlabel("Cost of the run (US$, list price)")
    ax.set_ylabel("Score")
    ax.set_title("Cost does not buy the gate: one run per point", loc="left", weight="bold")
    ax.legend(frameon=False, loc="upper center", bbox_to_anchor=(0.5, -0.15), ncol=3)
    save(fig, "score_cost")


def dev_failures():
    # the delivery in artifacts/ for each task [041]; solar with the Opus 5.5 grade [004]; True: a design task with its gate closed
    rows = [("Solar review memo", "GPT", 0.918, False), ("Cable sizing", "Sonnet", 0.868, False), ("Roof deck", "Neon", 0.844, False), ("Landscape sheet", "GPT", 0.779, False),
            ("Frame extension", "GPT", 0.778, False), ("Foundation strategy", "GPT", 0.726, False),
            ("Fire-test memo", "GPT", 0.6154, False), ("Fire-solve memo", "GPT", 0.566, False), ("Engineer's estimate", "GPT", 0.5652, False),
            ("Mesh memo", "Helium", 0.524, False),
            ("Heat rejection", "Sonnet", 0.386, True), ("Review corrections", "GPT", 0.380, True),
            ("Seismic diaphragm", "Sonnet", 0.271, True), ("Wind diaphragm", "Sonnet", 0.267, True)]
    fig, ax = plt.subplots(figsize=(9, 5.4))
    for y, (_, _, kept, closed) in enumerate(rows):
        ax.barh(y, kept, color=BLUE)
        ax.barh(y, 1 - kept, left=kept, color=RED if closed else "#e4e7eb")
        ax.text(kept - 0.01, y, f"{kept:.2f}", ha="right", va="center", color="white", fontsize=10)
    for color, label in ((BLUE, "Kept"), ("#e4e7eb", "Lost: criteria or credits missed"), (RED, "Lost with the design gate closed")):
        ax.barh(0, 0, color=color, label=label)
    ax.set_yticks(range(len(rows)), [f"{t} ({m})" for t, m, _, _ in rows])
    ax.invert_yaxis()
    ax.set_xlim(0, 1)
    ax.set_xlabel("Share of the task's score")
    ax.set_title("Where the points go, 14 dev tasks", loc="left", weight="bold")
    ax.legend(frameon=False, loc="upper center", bbox_to_anchor=(0.4, -0.13), ncol=3, fontsize=10)
    save(fig, "dev_failures")


for draw in (register, budget, losses, architecture, score_cost, dev_failures):
    draw()

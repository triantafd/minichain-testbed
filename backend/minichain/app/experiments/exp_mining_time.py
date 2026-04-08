"""Experiment 1: Mining time vs. difficulty level.

Mines N blocks at each difficulty (1–5) and records the wall-clock time per block.
Produces a bar chart with error bars (mean +/- std) and a raw scatter overlay.
"""

from __future__ import annotations

import statistics
import time

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from minichain.app.core.blockchain import Blockchain
from minichain.app.experiments import ensure_results_dir

BLOCKS_PER_DIFFICULTY = 10
DIFFICULTIES = range(1, 6)


def run(
    difficulties: range = DIFFICULTIES,
    blocks_per_difficulty: int = BLOCKS_PER_DIFFICULTY,
) -> dict[int, list[float]]:
    """Run the experiment and return {difficulty: [time_per_block, ...]}."""
    results: dict[int, list[float]] = {}

    for diff in difficulties:
        chain = Blockchain(difficulty=diff)
        times: list[float] = []
        for _ in range(blocks_per_difficulty):
            t0 = time.perf_counter()
            chain.mine_block(
                transactions=[],
                miner_address="experiment-miner",
            )
            elapsed = time.perf_counter() - t0
            times.append(elapsed)
        results[diff] = times
        mean = statistics.mean(times)
        std = statistics.stdev(times) if len(times) > 1 else 0.0
        print(f"  difficulty={diff}  mean={mean:.4f}s  std={std:.4f}s  blocks={len(times)}")

    return results


def plot(
    results: dict[int, list[float]],
    filename: str = "mining_time_vs_difficulty.png",
    blocks_per_difficulty: int = BLOCKS_PER_DIFFICULTY,
) -> str:
    """Generate and save a bar chart. Returns the output file path."""
    out_dir = ensure_results_dir()
    diffs = sorted(results.keys())
    means = [statistics.mean(results[d]) for d in diffs]
    stds = [statistics.stdev(results[d]) if len(results[d]) > 1 else 0.0 for d in diffs]

    fig, ax = plt.subplots(figsize=(8, 5))

    ax.bar(diffs, means, yerr=stds, capsize=5, color="#4C72B0", alpha=0.85, label="Mean")

    for d in diffs:
        ax.scatter([d] * len(results[d]), results[d], color="#DD8452", alpha=0.5, s=20, zorder=3)

    ax.set_xlabel("Difficulty (leading zeros)")
    ax.set_ylabel("Mining time (seconds)")
    ax.set_title(f"Mining Time vs. PoW Difficulty ({blocks_per_difficulty} blocks per difficulty)")
    ax.set_xticks(diffs)
    ax.legend(["Mean ± std", "Individual blocks"])
    ax.grid(axis="y", alpha=0.3)
    fig.tight_layout()

    path = out_dir / filename
    fig.savefig(path, dpi=150)
    plt.close(fig)
    print(f"  Plot saved: {path}")
    return str(path)


def main() -> None:
    print("\n=== Experiment 1: Mining Time vs. Difficulty ===\n")
    results = run()
    plot(results)


if __name__ == "__main__":
    main()

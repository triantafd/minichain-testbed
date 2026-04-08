"""Experiment 3: Multi-node network simulation.

Simulates N in-process nodes and measures:
  - chain sync delay after one node mines
  - fork rate under simulated network delay
  - fork resolution time (longest-chain convergence)

No real HTTP — nodes are plain Python objects connected via direct calls,
with configurable simulated latency.
"""

from __future__ import annotations

import random
import statistics
import time

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from minichain.app.core.blockchain import Blockchain
from minichain.app.core.consensus import resolve_fork
from minichain.app.experiments import ensure_results_dir

DIFFICULTY = 1


# ── simulated node ───────────────────────────────────────────────────────

class SimNode:
    """Lightweight in-process node for network simulations."""

    def __init__(self, node_id: int, difficulty: int = DIFFICULTY) -> None:
        self.node_id = node_id
        self.chain = Blockchain(difficulty=difficulty)
        self.peers: list[SimNode] = []

    def mine(self) -> None:
        self.chain.mine_block(
            transactions=[],
            miner_address=f"node-{self.node_id}",
        )

    def sync_from(self, peer: SimNode) -> bool:
        """Adopt peer's chain if it is longer and valid (simulates /sync)."""
        return resolve_fork(
            current=self.chain,
            candidate=peer.chain,
            check_difficulty=False,
        )

    def broadcast_and_sync(self, *, delay_range: tuple[float, float] = (0.0, 0.0)) -> int:
        """Push own chain to all peers. Returns number of peers that adopted it."""
        adopted = 0
        for peer in self.peers:
            lo, hi = delay_range
            if hi > 0:
                time.sleep(random.uniform(lo, hi))
            if peer.sync_from(self):
                adopted += 1
        return adopted


def _build_network(n: int, difficulty: int = DIFFICULTY) -> list[SimNode]:
    """Create n fully-connected nodes."""
    nodes = [SimNode(i, difficulty=difficulty) for i in range(n)]
    for node in nodes:
        node.peers = [p for p in nodes if p is not node]
    return nodes


# ══════════════════════════════════════════════════════════════════════════
# Experiment 3a: Sync delay — one node mines, others sync
# ══════════════════════════════════════════════════════════════════════════

def run_sync_delay(
    node_counts: list[int] | None = None,
    rounds: int = 5,
) -> dict[int, list[float]]:
    """Measure how long it takes for all peers to adopt a newly mined block."""
    if node_counts is None:
        node_counts = [3, 5, 7, 10]

    results: dict[int, list[float]] = {}
    for n in node_counts:
        times: list[float] = []
        for _ in range(rounds):
            nodes = _build_network(n)
            miner = nodes[0]
            miner.mine()

            t0 = time.perf_counter()
            miner.broadcast_and_sync()
            elapsed = time.perf_counter() - t0
            times.append(elapsed * 1000)

            assert all(len(node.chain) == len(miner.chain) for node in nodes)

        results[n] = times
        mean = statistics.mean(times)
        print(f"  nodes={n:>3}  sync_delay={mean:.2f}ms")
    return results


# ══════════════════════════════════════════════════════════════════════════
# Experiment 3b: Fork rate under network delay
# ══════════════════════════════════════════════════════════════════════════

def run_fork_simulation(
    num_nodes: int = 5,
    rounds: int = 20,
    delay_range: tuple[float, float] = (0.001, 0.005),
) -> dict[str, list]:
    """Two random nodes mine concurrently; measure fork frequency and resolution.

    Returns {"fork_occurred": [bool,...], "resolution_ms": [float,...]}.
    """
    fork_flags: list[bool] = []
    resolution_times: list[float] = []

    for _ in range(rounds):
        nodes = _build_network(num_nodes)

        miner_a, miner_b = random.sample(nodes, 2)
        miner_a.mine()
        miner_b.mine()

        chain_tips = {n.chain.latest_block().hash for n in nodes}
        forked = len(chain_tips) > 1
        fork_flags.append(forked)

        t0 = time.perf_counter()
        winner = miner_a
        if len(miner_b.chain) >= len(miner_a.chain):
            winner = miner_b
        if len(miner_a.chain) == len(miner_b.chain):
            winner.mine()

        for node in nodes:
            if node is not winner:
                node.sync_from(winner)
        elapsed = time.perf_counter() - t0
        resolution_times.append(elapsed * 1000)

        tips_after = {n.chain.latest_block().hash for n in nodes}
        assert len(tips_after) == 1, "All nodes should converge after resolution"

    fork_count = sum(fork_flags)
    print(f"  nodes={num_nodes}  rounds={rounds}  forks={fork_count}/{rounds}  "
          f"mean_resolution={statistics.mean(resolution_times):.2f}ms")

    return {"fork_occurred": fork_flags, "resolution_ms": resolution_times}


# ══════════════════════════════════════════════════════════════════════════
# Experiment 3c: 3 vs 5 nodes — comparative performance
# ══════════════════════════════════════════════════════════════════════════

def run_node_comparison(
    node_counts: list[int] | None = None,
    blocks_per_run: int = 10,
) -> dict[int, dict[str, float]]:
    """Each node count: mine blocks, round-robin, measure total time + final chain length."""
    if node_counts is None:
        node_counts = [3, 5]

    results: dict[int, dict[str, float]] = {}
    for n in node_counts:
        nodes = _build_network(n)
        t0 = time.perf_counter()
        for block_i in range(blocks_per_run):
            miner = nodes[block_i % n]
            miner.mine()
            miner.broadcast_and_sync()
        total = time.perf_counter() - t0

        lengths = [len(node.chain) for node in nodes]
        assert len(set(lengths)) == 1, "All nodes should agree on chain length"

        results[n] = {
            "total_time_s": total,
            "blocks": lengths[0],
            "blocks_per_sec": blocks_per_run / total if total > 0 else 0,
        }
        print(f"  nodes={n}  blocks={lengths[0]}  time={total:.3f}s  "
              f"blocks/s={blocks_per_run / total:.1f}")

    return results


# ── plotting ─────────────────────────────────────────────────────────────

def plot_sync_delay(
    results: dict[int, list[float]],
    filename: str = "sync_delay.png",
    difficulty: int = DIFFICULTY,
    rounds: int = 5,
) -> str:
    out_dir = ensure_results_dir()
    counts = sorted(results.keys())
    means = [statistics.mean(results[c]) for c in counts]
    stds = [statistics.stdev(results[c]) if len(results[c]) > 1 else 0.0 for c in counts]

    fig, ax = plt.subplots(figsize=(8, 5))
    ax.bar([str(c) for c in counts], means, yerr=stds, capsize=5, color="#4C72B0", alpha=0.85)
    ax.set_xlabel("Number of nodes")
    ax.set_ylabel("Sync delay (ms)")
    ax.set_title(f"Chain Sync Delay vs. Network Size (difficulty={difficulty}, {rounds} rounds)")
    ax.grid(axis="y", alpha=0.3)
    fig.tight_layout()

    path = out_dir / filename
    fig.savefig(path, dpi=150)
    plt.close(fig)
    print(f"  Plot saved: {path}")
    return str(path)


def plot_fork_simulation(
    results: dict[str, list],
    filename: str = "fork_simulation.png",
    num_nodes: int = 5,
    difficulty: int = DIFFICULTY,
    rounds: int = 20,
) -> str:
    out_dir = ensure_results_dir()
    fork_flags = results["fork_occurred"]
    resolution_ms = results["resolution_ms"]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 5))

    fork_count = sum(fork_flags)
    no_fork = len(fork_flags) - fork_count
    ax1.bar(["Fork", "No fork"], [fork_count, no_fork], color=["#C44E52", "#55A868"])
    ax1.set_ylabel("Count")
    ax1.set_title("Fork Frequency")

    ax2.hist(resolution_ms, bins=max(5, len(resolution_ms) // 3), color="#4C72B0", alpha=0.85, edgecolor="white")
    ax2.set_xlabel("Resolution time (ms)")
    ax2.set_ylabel("Count")
    ax2.set_title("Fork Resolution Time Distribution")

    fig.suptitle(f"Fork Simulation Results ({num_nodes} nodes, difficulty={difficulty}, {rounds} rounds)", fontsize=13)
    fig.tight_layout()

    path = out_dir / filename
    fig.savefig(path, dpi=150)
    plt.close(fig)
    print(f"  Plot saved: {path}")
    return str(path)


def plot_node_comparison(
    results: dict[int, dict[str, float]],
    filename: str = "node_comparison.png",
    difficulty: int = DIFFICULTY,
    blocks_per_run: int = 10,
) -> str:
    out_dir = ensure_results_dir()
    counts = sorted(results.keys())

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10, 5))

    times = [results[c]["total_time_s"] for c in counts]
    bps = [results[c]["blocks_per_sec"] for c in counts]
    labels = [f"{c} nodes" for c in counts]

    ax1.bar(labels, times, color="#4C72B0")
    ax1.set_ylabel("Total time (s)")
    ax1.set_title("Total Mining + Sync Time")

    ax2.bar(labels, bps, color="#55A868")
    ax2.set_ylabel("Blocks / second")
    ax2.set_title("Effective Throughput")

    node_label = " vs ".join(str(c) for c in counts)
    fig.suptitle(f"{node_label} Nodes Comparison (difficulty={difficulty}, {blocks_per_run} blocks)", fontsize=13)
    fig.tight_layout()

    path = out_dir / filename
    fig.savefig(path, dpi=150)
    plt.close(fig)
    print(f"  Plot saved: {path}")
    return str(path)


def main() -> None:
    print("\n=== Experiment 3a: Sync Delay vs. Network Size ===\n")
    sync_results = run_sync_delay()
    plot_sync_delay(sync_results)

    print("\n=== Experiment 3b: Fork Simulation ===\n")
    fork_results = run_fork_simulation()
    plot_fork_simulation(fork_results)

    print("\n=== Experiment 3c: 3 vs 5 Nodes Comparison ===\n")
    comp_results = run_node_comparison()
    plot_node_comparison(comp_results)


if __name__ == "__main__":
    main()

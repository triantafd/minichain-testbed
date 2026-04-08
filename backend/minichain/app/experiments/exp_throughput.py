"""Experiment 2: Transaction throughput under varying load.

Creates batches of N transactions (10, 25, 50, 100) and measures:
  - validation time (signature + balance checks)
  - mining time (PoW + tx inclusion)
  - effective throughput  (accepted_txs / total_time)
"""

from __future__ import annotations

import statistics
import time

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from minichain.app.core.blockchain import Blockchain, MINING_REWARD
from minichain.app.core.transaction import Transaction
from minichain.app.core.wallet import Wallet
from minichain.app.experiments import ensure_results_dir

BATCH_SIZES = [10, 25, 50, 100]
DIFFICULTY = 1
ROUNDS = 3


def _create_funded_wallet(chain: Blockchain, coins_needed: float) -> Wallet:
    """Mine blocks until a wallet has at least *coins_needed*."""
    w = Wallet.create()
    while chain.get_balance(w.public_key_hex()) < coins_needed:
        chain.mine_block(transactions=[], miner_address=w.public_key_hex())
    return w


def run(
    batch_sizes: list[int] = BATCH_SIZES,
    difficulty: int = DIFFICULTY,
    rounds: int = ROUNDS,
) -> dict[int, dict[str, list[float]]]:
    """Run the experiment.

    Returns {batch_size: {"validate_ms": [...], "mine_ms": [...], "tps": [...]}}.
    """
    results: dict[int, dict[str, list[float]]] = {}

    for size in batch_sizes:
        validate_times: list[float] = []
        mine_times: list[float] = []
        throughputs: list[float] = []

        for r in range(rounds):
            chain = Blockchain(difficulty=difficulty)

            sender = _create_funded_wallet(chain, size * 1.0)
            receiver = Wallet.create()

            txs = [
                Transaction.create(
                    sender_wallet=sender,
                    recipient_public_key_hex=receiver.public_key_hex(),
                    amount=1.0,
                    timestamp=1000.0 + i,
                )
                for i in range(size)
            ]

            t0 = time.perf_counter()
            accepted, rejected = chain.validate_transactions(txs)
            t_validate = time.perf_counter() - t0

            t1 = time.perf_counter()
            chain.mine_block(
                transactions=accepted,
                miner_address=receiver.public_key_hex(),
                skip_validation=True,
            )
            t_mine = time.perf_counter() - t1

            total = t_validate + t_mine
            tps = len(accepted) / total if total > 0 else 0.0

            validate_times.append(t_validate * 1000)
            mine_times.append(t_mine * 1000)
            throughputs.append(tps)

        results[size] = {
            "validate_ms": validate_times,
            "mine_ms": mine_times,
            "tps": throughputs,
        }
        mean_tps = statistics.mean(throughputs)
        print(f"  batch={size:>4}  accepted={len(accepted):>4}  "
              f"validate={statistics.mean(validate_times):.1f}ms  "
              f"mine={statistics.mean(mine_times):.1f}ms  "
              f"throughput={mean_tps:.0f} tx/s")

    return results


def plot(
    results: dict[int, dict[str, list[float]]],
    difficulty: int = DIFFICULTY,
    rounds: int = ROUNDS,
) -> list[str]:
    """Generate two plots: stacked timing and throughput. Returns saved paths."""
    out_dir = ensure_results_dir()
    sizes = sorted(results.keys())
    paths: list[str] = []

    params = f"difficulty={difficulty}, {rounds} rounds"

    # ── Plot 1: Stacked bar — validate vs mine time ──────────────────────
    fig, ax = plt.subplots(figsize=(8, 5))
    val_means = [statistics.mean(results[s]["validate_ms"]) for s in sizes]
    mine_means = [statistics.mean(results[s]["mine_ms"]) for s in sizes]

    x_labels = [str(s) for s in sizes]
    ax.bar(x_labels, val_means, label="Validation", color="#4C72B0")
    ax.bar(x_labels, mine_means, bottom=val_means, label="Mining (PoW)", color="#DD8452")
    ax.set_xlabel("Transactions per block")
    ax.set_ylabel("Time (ms)")
    ax.set_title(f"Block Processing Time Breakdown ({params})")
    ax.legend()
    ax.grid(axis="y", alpha=0.3)
    fig.tight_layout()

    p1 = out_dir / "throughput_breakdown.png"
    fig.savefig(p1, dpi=150)
    plt.close(fig)
    paths.append(str(p1))

    # ── Plot 2: Throughput (tx/s) ────────────────────────────────────────
    fig2, ax2 = plt.subplots(figsize=(8, 5))
    tps_means = [statistics.mean(results[s]["tps"]) for s in sizes]
    tps_stds = [statistics.stdev(results[s]["tps"]) if len(results[s]["tps"]) > 1 else 0.0 for s in sizes]

    ax2.bar(x_labels, tps_means, yerr=tps_stds, capsize=5, color="#55A868", alpha=0.85)
    ax2.set_xlabel("Transactions per block")
    ax2.set_ylabel("Throughput (tx/s)")
    ax2.set_title(f"Transaction Throughput vs. Batch Size ({params})")
    ax2.grid(axis="y", alpha=0.3)
    fig2.tight_layout()

    p2 = out_dir / "throughput_tps.png"
    fig2.savefig(p2, dpi=150)
    plt.close(fig2)
    paths.append(str(p2))

    for p in paths:
        print(f"  Plot saved: {p}")
    return paths


def main() -> None:
    print("\n=== Experiment 2: Transaction Throughput ===\n")
    results = run()
    plot(results)


if __name__ == "__main__":
    main()

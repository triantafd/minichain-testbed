"""Run all MiniChain experiments and generate plots in backend/results/.

Usage:
    cd backend
    .venv/bin/python -m minichain.app.experiments.run_all
"""

from __future__ import annotations

import time

from minichain.app.experiments import ensure_results_dir
from minichain.app.experiments import exp_mining_time
from minichain.app.experiments import exp_throughput
from minichain.app.experiments import exp_network_sim


def main() -> None:
    ensure_results_dir()
    t0 = time.perf_counter()

    exp_mining_time.main()
    exp_throughput.main()
    exp_network_sim.main()

    elapsed = time.perf_counter() - t0
    print(f"\n{'='*50}")
    print(f"All experiments completed in {elapsed:.1f}s")
    print(f"Plots saved in: {ensure_results_dir()}")


if __name__ == "__main__":
    main()

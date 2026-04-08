"""Smoke tests for the experiment scripts.

These run each experiment with minimal parameters to verify they work
without errors and produce the expected output files.
"""

from __future__ import annotations

import os

import pytest

from minichain.app.experiments import ensure_results_dir
from minichain.app.experiments.exp_mining_time import run as run_mining, plot as plot_mining
from minichain.app.experiments.exp_throughput import run as run_throughput, plot as plot_throughput
from minichain.app.experiments.exp_network_sim import (
    run_sync_delay,
    run_fork_simulation,
    run_node_comparison,
    plot_sync_delay,
    plot_fork_simulation,
    plot_node_comparison,
)


class TestMiningTimeExperiment:

    def test_run_returns_timing_data(self):
        results = run_mining(difficulties=range(1, 3), blocks_per_difficulty=2)
        assert 1 in results and 2 in results
        assert len(results[1]) == 2
        for t in results[1]:
            assert t > 0

    def test_plot_creates_file(self):
        results = run_mining(difficulties=range(1, 3), blocks_per_difficulty=2)
        path = plot_mining(results, filename="test_mining.png")
        assert os.path.isfile(path)
        os.remove(path)

    def test_higher_difficulty_takes_longer_on_average(self):
        results = run_mining(difficulties=range(1, 4), blocks_per_difficulty=5)
        import statistics
        means = {d: statistics.mean(times) for d, times in results.items()}
        assert means[3] > means[1]


class TestThroughputExperiment:

    def test_run_returns_metrics(self):
        results = run_throughput(batch_sizes=[5, 10], difficulty=1, rounds=2)
        assert 5 in results and 10 in results
        for key in ("validate_ms", "mine_ms", "tps"):
            assert key in results[5]
            assert len(results[5][key]) == 2

    def test_plot_creates_files(self):
        results = run_throughput(batch_sizes=[5], difficulty=1, rounds=1)
        paths = plot_throughput(results)
        assert len(paths) == 2
        for p in paths:
            assert os.path.isfile(p)
            os.remove(p)


class TestNetworkSimExperiment:

    def test_sync_delay_all_nodes_converge(self):
        results = run_sync_delay(node_counts=[3, 5], rounds=2)
        assert 3 in results and 5 in results
        for t in results[3]:
            assert t >= 0

    def test_sync_delay_plot(self):
        results = run_sync_delay(node_counts=[3], rounds=2)
        path = plot_sync_delay(results, filename="test_sync.png")
        assert os.path.isfile(path)
        os.remove(path)

    def test_fork_simulation_converges(self):
        results = run_fork_simulation(num_nodes=3, rounds=5, delay_range=(0.0, 0.0))
        assert len(results["fork_occurred"]) == 5
        assert len(results["resolution_ms"]) == 5

    def test_fork_plot(self):
        results = run_fork_simulation(num_nodes=3, rounds=5, delay_range=(0.0, 0.0))
        path = plot_fork_simulation(results, filename="test_fork.png")
        assert os.path.isfile(path)
        os.remove(path)

    def test_node_comparison_converges(self):
        results = run_node_comparison(node_counts=[3, 5], blocks_per_run=3)
        assert 3 in results and 5 in results
        assert results[3]["blocks"] == 4   # genesis + 3 mined

    def test_node_comparison_plot(self):
        results = run_node_comparison(node_counts=[3], blocks_per_run=3)
        path = plot_node_comparison(results, filename="test_compare.png")
        assert os.path.isfile(path)
        os.remove(path)

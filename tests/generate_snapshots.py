import argparse
import contextlib
import hashlib
import io
import json
import random
import subprocess
import sys
import tempfile
from dataclasses import asdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from eon_types import Chromosome, GAConfig
from evaluator import Evaluator
from ga_engine import GAEngine
from json_loader import load_network_from_json
from network import create_network, list_networks, load_from_json
from temporal import run_temporal
from visualization import (
    plot_batch,
    plot_ga_convergence,
    plot_mbb,
    plot_network,
    plot_temporal,
    plot_transceivers,
)

from tests.snapshot_utils import normalize, random_state_digest, write_snapshot
from tests.strict_golden import capture_all as strict_ga_golden
from tests.test_cli_visualization_characterization import (
    figure_signature,
    fixed_ga_result,
    fixed_temporal_results,
)


def network_snapshot(network):
    return normalize(network)


def evaluator_snapshot():
    network = create_network("small")
    evaluator = Evaluator(network, GAConfig())
    routing = [index % network.params.k_paths for index in range(len(network.demands))]
    generous = evaluator.compute_generous_lightpaths(routing)
    current = Chromosome(routing, generous)
    previous = Chromosome(
        [0] * len(network.demands),
        [max(0, value - 1) for value in generous],
    )
    return {
        "routing": routing,
        "generous_lightpaths": generous,
        "directional_loads": evaluator.compute_directional_loads(routing),
        "without_previous": asdict(evaluator.evaluate(current)),
        "with_previous": asdict(evaluator.evaluate(current, previous)),
        "tx_overflows": evaluator.get_tx_overflows(current.lightpath_genes),
        "mbb_peak": evaluator.get_mbb_peak(current, previous),
        "capacity_violations": evaluator.get_capacity_violations(current),
        "spare_links": evaluator.get_spare_links(current),
    }


def ga_snapshot():
    random.seed(42)
    config = GAConfig(
        population_size=8,
        max_generations=4,
        convergence_window=30,
    )
    with contextlib.redirect_stdout(io.StringIO()):
        result = GAEngine(create_network("small"), config).run()
    return {
        "result": normalize(result),
        "random_state_sha256": random_state_digest(),
    }


def temporal_snapshot(hard_constraint):
    config = GAConfig(
        population_size=6,
        max_generations=3,
        convergence_window=30,
    )
    with contextlib.redirect_stdout(io.StringIO()):
        result = run_temporal(
            create_network("small"),
            num_timesteps=2,
            demand_variation=0.2,
            reconfig_penalty_weight=5.0,
            max_reconfig_fraction=0.0 if hard_constraint else 0.5,
            hard_constraint=hard_constraint,
            ga_config=config,
            seed=42,
        )
    result = dict(result)
    result.pop("duration_ms")
    return {
        "result": normalize(result),
        "random_state_sha256": random_state_digest(),
    }


def cli_help_snapshot():
    completed = subprocess.run(
        [sys.executable, str(ROOT / "main.py"), "--help"],
        cwd=ROOT,
        check=True,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
    )
    return completed.stdout.replace(str(ROOT), "<ROOT>").splitlines()


def visualization_snapshot():
    ga_result = fixed_ga_result()
    temporal_results = fixed_temporal_results()
    network = create_network("small")
    with tempfile.TemporaryDirectory() as directory:
        output = Path(directory)
        figures = {
            "ga": plot_ga_convergence(
                ga_result, 1250.0, str(output / "ga.png")
            ),
            "network": plot_network(
                network, ga_result, str(output / "network.png")
            ),
            "temporal": plot_temporal(
                temporal_results, 2500.0, str(output / "temporal.png")
            ),
            "mbb": plot_mbb(
                temporal_results, network, str(output / "mbb.png")
            ),
            "transceivers": plot_transceivers(
                ga_result, network, str(output / "tx.png")
            ),
            "batch": plot_batch(
                [12.5, 14.0, 16.0],
                [10, 11, 12],
                total_duration_ms=3000.0,
                filepath=str(output / "batch.png"),
            ),
        }
        return {
            name: figure_signature(figure)
            for name, figure in figures.items()
        }


SELECTABLE = {"strict_ga_golden"}


def generate_all(only=None):
    if only is not None:
        unknown = only - SELECTABLE
        if unknown:
            raise ValueError(
                f"--only supports {sorted(SELECTABLE)}; got {sorted(unknown)}"
            )

    if only is None or "strict_ga_golden" in only:
        write_snapshot("strict_ga_golden", strict_ga_golden())
    if only is not None:
        return

    for name in ("small", "medium", "large"):
        write_snapshot(f"network_{name}", network_snapshot(create_network(name)))

    write_snapshot("network_catalog", list_networks())

    for path in sorted((ROOT / "sample_networks").glob("*.json")):
        direct = load_network_from_json(str(path))
        facade = load_from_json(str(path))
        if direct != facade:
            raise AssertionError(f"Loader mismatch for {path.name}")
        write_snapshot(f"json_{path.stem}", network_snapshot(direct))

    write_snapshot("evaluator_small", evaluator_snapshot())
    write_snapshot("ga_small_seed_42", ga_snapshot())
    write_snapshot("temporal_small_seed_42", temporal_snapshot(False))
    write_snapshot("temporal_hard_small_seed_42", temporal_snapshot(True))
    write_snapshot("cli_help", cli_help_snapshot())
    write_snapshot("visualization", visualization_snapshot())


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--write", action="store_true")
    parser.add_argument(
        "--only",
        default=None,
        help="Comma separated snapshot names; regenerates only those.",
    )
    args = parser.parse_args()
    if not args.write:
        parser.error("Pass --write to regenerate characterization snapshots")
    only = None
    if args.only:
        only = {name.strip() for name in args.only.split(",") if name.strip()}
    generate_all(only)
    print("Characterization snapshots written.")


if __name__ == "__main__":
    main()

"""Deterministic behaviour capture for the strict GA.

The strict pipeline had no characterization coverage: of the existing test
modules only ``test_strict_pipeline`` and ``test_ga_refinement`` touch it, and
neither pins the search trajectory.  The rolling-reoptimization work refactors
hot-path expressions inside ``strict_ga`` (shared repair/surrogate capacity
formula, adaptive-parameter restructuring, an initial-population hook) that are
"identical by construction" only as long as nothing perturbs the random stream.

``capture_case`` records enough state to detect any such perturbation, most
importantly the engine RNG state digest, which changes if an operator consumes
one extra or one fewer random draw.  Every wall-clock field is excluded so the
snapshot is reproducible on any machine.
"""

from __future__ import annotations

import hashlib
from typing import Any, Dict, List, Tuple

from strict_eon import StrictInstance
from strict_ga import StrictGAConfig, StrictGAEngine

from tests.test_ga_refinement import threshold_instance
from tests.test_strict_pipeline import tiny_instance


# (snapshot key, instance factory, profile, seed)
CASES: Tuple[Tuple[str, Any, str, int], ...] = (
    ("tiny_reference", tiny_instance, "reference", 11),
    ("threshold_guided", threshold_instance, "guided", 13),
    ("grouped_complete", lambda: threshold_instance(True), "complete", 17),
    ("grouped_beam", lambda: threshold_instance(True), "lightpath_beam", 19),
)

POPULATION = 8
EVALUATION_BUDGET = 120
MAX_GENERATIONS = 40


def _rng_digest(engine: StrictGAEngine) -> str:
    return hashlib.sha256(repr(engine.rng.getstate()).encode("utf-8")).hexdigest()


def _gene_keys(chromosome) -> List[List[Any]]:
    return sorted(
        [gene.ip_arc, gene.optical_path, gene.slot_hint]
        for gene in chromosome.lightpaths
    )


def capture_case(instance: StrictInstance, profile: str, seed: int) -> Dict[str, Any]:
    """Run one short, fully deterministic GA and record its trajectory."""
    config = StrictGAConfig(
        population_size=POPULATION,
        evaluation_budget=EVALUATION_BUDGET,
        max_generations=MAX_GENERATIONS,
        profile=profile,
        seed=seed,
    )
    engine = StrictGAEngine(instance, config)
    result = engine.run()
    report = {
        key: value
        for key, value in result.best_report.as_dict().items()
        if key != "notes"
    }
    return {
        "routing_genes": list(result.best_chromosome.routing_genes),
        "lightpath_genes": _gene_keys(result.best_chromosome),
        "allocations": sorted(
            [alloc.ip_arc, alloc.optical_path, alloc.slot]
            for alloc in result.best_decoded.allocations
        ),
        "report": report,
        "evaluations": result.evaluations,
        "evaluation_requests": result.evaluation_requests,
        "cache_hits": result.cache_hits,
        "generations": result.generations,
        "validator_calls": result.validator_calls,
        "surrogate_proposals": result.surrogate_proposals,
        "stop_reason": result.stop_reason,
        "budget_completed": result.budget_completed,
        "lightpath_lower_bound": result.lightpath_lower_bound,
        "gap_to_lower_bound": result.gap_to_lower_bound,
        "optimality_certified": result.optimality_certified,
        "evaluations_to_bound": result.evaluations_to_bound,
        "history_best_rank": [list(item.best_rank) for item in result.history],
        "history_best_lightpaths": [item.best_lightpaths for item in result.history],
        "history_mutation_rate": [item.mutation_rate for item in result.history],
        "history_immigrants": [item.immigrants for item in result.history],
        "history_feasible_rate": [item.feasible_rate for item in result.history],
        "history_diversity": [item.diversity for item in result.history],
        "history_evaluations": [item.evaluations for item in result.history],
        "operator_stats": {
            name: {key: value for key, value in stats.items() if key != "time_s"}
            for name, stats in sorted(result.operator_stats.items())
        },
        "rng_state_sha256": _rng_digest(engine),
    }


def capture_all() -> Dict[str, Any]:
    return {
        name: capture_case(factory(), profile, seed)
        for name, factory, profile, seed in CASES
    }

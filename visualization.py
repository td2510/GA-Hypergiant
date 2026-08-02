"""
visualization.py — Matplotlib figures for research reports.

All functions save a figure to *filepath* (or show it if filepath=None).
Each function returns the matplotlib Figure object.
"""

import os
import math
from typing import List, Dict, Optional

import matplotlib
matplotlib.use('Agg')  # non-interactive backend for saving
import matplotlib.pyplot as plt
import matplotlib.gridspec as gridspec
import numpy as np

from eon_types import GenerationRecord, GAResult, TimestepResult


# ── Color palette ───────────────────────────────────────────────────────────

C_EMERALD = '#059669'
C_TEAL    = '#0d9488'
C_AMBER   = '#d97706'
C_RED     = '#dc2626'
C_VIOLET  = '#7c3aed'
C_BLUE    = '#2563eb'
C_GRAY    = '#6b7280'


def _fmt_time(ms: float) -> str:
    """Format milliseconds into a human-readable string."""
    if ms < 1000:
        return f"{ms:.0f}ms"
    elif ms < 60_000:
        return f"{ms/1000:.1f}s"
    else:
        return f"{ms/60_000:.1f}min"


# ── 1. GA Convergence (4-panel) ────────────────────────────────────────────

def plot_ga_convergence(result: GAResult, duration_ms: float = 0,
                        filepath: Optional[str] = None):
    """4-panel figure: fitness, feasibility, lightpaths, overflow."""
    if not result.history:
        return None
    h = result.history
    gens = [r.generation for r in h]

    title = 'GA Convergence'
    if duration_ms > 0:
        title += f'  (wall time: {_fmt_time(duration_ms)})'

    fig, axes = plt.subplots(2, 2, figsize=(12, 8))
    fig.suptitle(title, fontsize=14, fontweight='bold')

    # Fitness
    ax = axes[0, 0]
    ax.plot(gens, [r.best_fitness for r in h], color=C_EMERALD, lw=1.5, label='Best')
    ax.plot(gens, [r.avg_fitness for r in h], color=C_GRAY, lw=1, ls='--', label='Avg')
    ax.set_xlabel('Generation'); ax.set_ylabel('Fitness')
    ax.set_title('Fitness over Generations'); ax.legend(); ax.grid(alpha=0.3)

    # Feasibility
    ax = axes[0, 1]
    ax.plot(gens, [r.feasibility_rate * 100 for r in h], color=C_TEAL, lw=1.5)
    ax.set_xlabel('Generation'); ax.set_ylabel('Feasibility (%)')
    ax.set_title('Population Feasibility Rate'); ax.grid(alpha=0.3)
    ax.set_ylim(-5, 105)

    # Lightpaths
    ax = axes[1, 0]
    ax.plot(gens, [r.total_lightpaths for r in h], color=C_BLUE, lw=1.5)
    ax.set_xlabel('Generation'); ax.set_ylabel('Lightpaths')
    ax.set_title('Total Lightpaths (Best)'); ax.grid(alpha=0.3)

    # Overflow / violations
    ax = axes[1, 1]
    ax.plot(gens, [r.tx_overflow for r in h], color=C_AMBER, lw=1.5, label='TX Overflow')
    ax.plot(gens, [r.mbb_violations for r in h], color=C_RED, lw=1.5, label='MBB Violations')
    ax.set_xlabel('Generation'); ax.set_ylabel('Count')
    ax.set_title('Constraint Violations'); ax.legend(); ax.grid(alpha=0.3)

    fig.tight_layout()
    if filepath:
        fig.savefig(filepath, dpi=150, bbox_inches='tight')
    return fig


# ── 2. Network Topology ────────────────────────────────────────────────────

def plot_network(network, result: Optional[GAResult] = None,
                 filepath: Optional[str] = None):
    """Draw network graph with optional solution overlay (link loads)."""
    import networkx as nx
    from eon_types import NetworkData
    G = nx.Graph()
    for n in network.ip_nodes:
        G.add_node(n.id, label=n.name, tx=n.transceivers)
    for lk in network.ip_links:
        G.add_edge(lk.from_node, lk.to_node)

    pos = nx.spring_layout(G, seed=42)

    title = f'Network Topology ({len(network.ip_nodes)} nodes, ' \
            f'{len(network.demands)} demands)'
    if result and result.best_evaluation:
        ev = result.best_evaluation
        title += f'\nBest: fitness={result.best_fitness:.2f}, ' \
                 f'LPs={ev.total_lightpaths}, ' \
                 f'feasible={"Yes" if ev.feasible else "No"}'

    fig, ax = plt.subplots(figsize=(10, 7))
    ax.set_title(title, fontsize=13, fontweight='bold')

    # Draw edges
    edge_widths = []
    edge_colors = []
    if result and result.best_evaluation:
        from network import link_key
        for lk in network.ip_links:
            key = link_key(lk.from_node, lk.to_node)
            ld = result.best_evaluation.link_loads.get(key, {'fwd': 0, 'bwd': 0})
            load = max(ld['fwd'], ld['bwd'])
            edge_widths.append(1 + load / 20)
            edge_colors.append(C_EMERALD if load > 0 else '#d1d5db')
    else:
        edge_widths = [1.0] * G.number_of_edges()
        edge_colors = ['#d1d5db'] * G.number_of_edges()

    nx.draw_networkx_edges(G, pos, ax=ax, width=edge_widths,
                           edge_color=edge_colors, alpha=0.7)

    # Draw nodes
    node_colors = [C_EMERALD] * G.number_of_nodes()
    nx.draw_networkx_nodes(G, pos, ax=ax, node_size=600,
                           node_color=node_colors, edgecolors='white', linewidths=2)
    labels = {n.id: f"N{n.id}" for n in network.ip_nodes}
    nx.draw_networkx_labels(G, pos, labels, ax=ax, font_size=9, font_weight='bold')

    # Annotate demands
    if not result:
        for d in network.demands:
            sx, sy = pos[d.source]
            dx, dy = pos[d.destination]
            ax.annotate(f"{d.volume}G", xy=((sx+dx)/2, (sy+dy)/2),
                        fontsize=7, color=C_AMBER, ha='center',
                        fontweight='bold')

    ax.axis('off')
    fig.tight_layout()
    if filepath:
        fig.savefig(filepath, dpi=150, bbox_inches='tight')
    return fig


# ── 3. Temporal Results ────────────────────────────────────────────────────

def plot_temporal(results: List[TimestepResult], duration_ms: float = 0,
                  filepath: Optional[str] = None):
    """3-panel figure: fitness, lightpaths, reconfigs per timestep."""
    if not results:
        return None
    ts = [f"T{r.timestep+1}" for r in results]

    title = 'Temporal Optimization Results'
    if duration_ms > 0:
        title += f'  (wall time: {_fmt_time(duration_ms)})'

    fig, axes = plt.subplots(1, 3, figsize=(15, 4.5))
    fig.suptitle(title, fontsize=14, fontweight='bold')

    # Fitness
    axes[0].bar(ts, [r.fitness for r in results], color=C_VIOLET, alpha=0.85)
    axes[0].set_ylabel('Fitness'); axes[0].set_title('Fitness per Timestep')

    # Lightpaths
    axes[1].bar(ts, [r.lightpaths for r in results], color=C_BLUE, alpha=0.85)
    axes[1].set_ylabel('Lightpaths'); axes[1].set_title('Lightpaths per Timestep')

    # Reconfigs
    rec = [r.reconfig_count if r.timestep > 0 else 0 for r in results]
    colors = [C_AMBER if r > 0 else '#d1d5db' for r in rec]
    axes[2].bar(ts, rec, color=colors, alpha=0.85)
    axes[2].set_ylabel('Reconfigs'); axes[2].set_title('Reconfigurations per Timestep')

    for ax in axes:
        ax.grid(axis='y', alpha=0.3)

    fig.tight_layout()
    if filepath:
        fig.savefig(filepath, dpi=150, bbox_inches='tight')
    return fig


# ── 4. MBB Transition ──────────────────────────────────────────────────────

def plot_mbb(results: List[TimestepResult], network=None,
             filepath: Optional[str] = None):
    """Stacked bar chart of MBB peak transceiver usage per node per transition.

    If *network* is provided, draws a horizontal line at each node's
    transceiver limit to show the MBB feasibility boundary.
    """
    mbb_steps = [r for r in results if r.mbb_peak_usage]
    if not mbb_steps:
        return None

    node_ids = sorted(
        set(nid for r in mbb_steps for nid in r.mbb_peak_usage.keys()),
        key=lambda x: int(x)
    )
    labels = [f"T{r.timestep}→T{r.timestep+1}" for r in mbb_steps]

    colors = plt.cm.Set2(np.linspace(0, 1, len(node_ids)))

    fig, ax = plt.subplots(figsize=(10, 5))
    bottom = np.zeros(len(mbb_steps))
    for j, nid in enumerate(node_ids):
        vals = [r.mbb_peak_usage.get(nid, 0) for r in mbb_steps]
        ax.bar(labels, vals, bottom=bottom, color=colors[j % len(colors)],
               label=f'N{nid}', edgecolor='white', linewidth=0.5)
        bottom += np.array(vals)

    # Draw transceiver limit line if network provided
    if network:
        tx_limits = {n.id: n.transceivers for n in network.ip_nodes}
        # Average limit across all nodes (they're usually the same)
        avg_limit = sum(tx_limits.get(nid, 0) for nid in node_ids) / len(node_ids)
        ax.axhline(y=avg_limit, color=C_RED, ls='--', lw=1.5, alpha=0.7,
                   label=f'TX limit = {avg_limit:.0f}')

    ax.set_ylabel('Peak Transceivers')
    ax.set_title('MBB Transition: Peak TX Usage per Node\n'
                 'peak_v = Σ max(y_old, y_new) ≤ t_v',
                 fontsize=13, fontweight='bold')
    ax.legend(bbox_to_anchor=(1.02, 1), loc='upper left', fontsize=8,
              ncol=max(1, len(node_ids) // 10))
    ax.grid(axis='y', alpha=0.3)
    fig.tight_layout()
    if filepath:
        fig.savefig(filepath, dpi=150, bbox_inches='tight')
    return fig


# ── 5. Transceiver Usage ──────────────────────────────────────────────────

def plot_transceivers(result: GAResult, network=None,
                      filepath: Optional[str] = None):
    """Bar chart of transceiver usage per node with limit line."""
    if not result.best_evaluation:
        return None
    ev = result.best_evaluation
    nodes = sorted(ev.transceiver_usage.keys())
    names = [f"N{n}" for n in nodes]
    used = [ev.transceiver_usage.get(n, 0) for n in nodes]
    overflow = [ev.transceiver_overflow.get(n, 0) for n in nodes]
    limits = []
    if network:
        tx_map = {n.id: n.transceivers for n in network.ip_nodes}
        limits = [tx_map.get(n, 0) for n in nodes]

    fig, ax = plt.subplots(figsize=(10, 5))
    x = np.arange(len(nodes))
    ax.bar(x, used, color=C_EMERALD, alpha=0.85, label='Used')
    ax.bar(x, overflow, bottom=[u - o for u, o in zip(used, overflow)],
           color=C_RED, alpha=0.85, label='Overflow')

    if limits:
        ax.plot(x, limits, color=C_RED, ls='--', lw=1.5, marker='o',
                markersize=4, alpha=0.7, label='Limit')

    ax.set_xticks(x); ax.set_xticklabels(names)
    ax.set_ylabel('Transceivers'); ax.set_xlabel('Node')
    ax.set_title('Transceiver Usage per Node', fontsize=13, fontweight='bold')
    ax.legend(); ax.grid(axis='y', alpha=0.3)
    fig.tight_layout()
    if filepath:
        fig.savefig(filepath, dpi=150, bbox_inches='tight')
    return fig


# ── 6. Batch Run Comparison ────────────────────────────────────────────────

def plot_batch(fitnesses: List[float], lightpaths_list: List[int],
               label: str = 'GA', total_duration_ms: float = 0,
               filepath: Optional[str] = None):
    """Histogram of fitness distribution across batch runs."""
    title = f'Batch Run Distribution ({label}, n={len(fitnesses)})'
    if total_duration_ms > 0:
        title += f'  (total: {_fmt_time(total_duration_ms)})'

    fig, axes = plt.subplots(1, 2, figsize=(12, 4.5))
    fig.suptitle(title, fontsize=13, fontweight='bold')

    axes[0].hist(fitnesses, bins=max(5, len(fitnesses)//3), color=C_EMERALD, alpha=0.85,
                 edgecolor='white')
    axes[0].set_xlabel('Fitness'); axes[0].set_ylabel('Count')
    axes[0].set_title('Fitness Distribution'); axes[0].grid(axis='y', alpha=0.3)

    axes[1].hist(lightpaths_list, bins=max(3, len(lightpaths_list)//3),
                 color=C_BLUE, alpha=0.85, edgecolor='white')
    axes[1].set_xlabel('Lightpaths'); axes[1].set_ylabel('Count')
    axes[1].set_title('Lightpath Distribution'); axes[1].grid(axis='y', alpha=0.3)

    fig.tight_layout()
    if filepath:
        fig.savefig(filepath, dpi=150, bbox_inches='tight')
    return fig

"""Report figures for a rolling study.

Everything is drawn from the CSVs under ``raw_results``, so figures can be
redrawn without re-running anything.  House style, inherited from the earlier
studies: Agg backend, grid alpha 0.25, figure-level legend, tight_layout with a
reserved band, and the figure closed afterwards.
"""

from __future__ import annotations

from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt

from dynamic.requests import ARRIVAL, DEPARTURE

METHOD_LABEL = {
    "ga": "GA (tái tối ưu)",
    "sa": "SA (tái tối ưu)",
    "greedy": "Tham lam tăng dần",
    "y0": "y⁰ đóng băng (không tối ưu)",
}
METHOD_COLOR = {
    "ga": "#2563eb", "sa": "#7c3aed", "greedy": "#d97706", "y0": "#6b7280",
}
METHOD_ORDER = ("y0", "greedy", "sa", "ga")

C_BLOCKED = "#dc2626"
C_LIGHTPATH = "#059669"
C_REROUTE = "#7c3aed"
C_OFFERED = "#111827"

FACET_DPI = 190
PANEL_DPI = 180


def _number(row: Dict[str, Any], key: str, default: float = 0.0) -> float:
    value = row.get(key, "")
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _truthy(value: Any) -> bool:
    return str(value).strip().lower() in {"1", "true", "yes"}


def by_run(rows: Sequence[Dict[str, Any]]) -> Dict[str, List[Dict[str, Any]]]:
    grouped: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for row in rows:
        grouped[row["run_id"]].append(row)
    for items in grouped.values():
        items.sort(key=lambda row: int(row["slot_index"]))
    return grouped


def pick_runs(
    rows: Sequence[Dict[str, Any]], *, rho_ratio: Optional[float] = None
) -> Dict[str, List[Dict[str, Any]]]:
    """One run per method; for the GA, the requested rho or the first found."""
    grouped = by_run(rows)
    chosen: Dict[str, List[Dict[str, Any]]] = {}
    for run_id, items in sorted(grouped.items()):
        method = items[0]["method"]
        if method == "ga" and rho_ratio is not None:
            if abs(_number(items[0], "rho_ratio") - rho_ratio) > 1e-9:
                continue
        chosen.setdefault(method, items)
    return chosen


def _step_series(rows: Sequence[Dict[str, Any]], key: str) -> Tuple[List[float], List[float]]:
    """A step function over the observation, closed at the final boundary."""
    hours: List[float] = []
    values: List[float] = []
    for row in rows:
        hours.append(_number(row, "hour_start"))
        values.append(_number(row, key))
    if rows:
        hours.append(_number(rows[-1], "hour_end"))
        values.append(values[-1])
    return hours, values


def _mean_rate(rows: Sequence[Dict[str, Any]], numerator: str, denominator: str):
    hours, values = [], []
    for row in rows:
        span = _number(row, "hour_end") - _number(row, "hour_start")
        hours.append(_number(row, "hour_start"))
        values.append(_number(row, numerator) / span if span > 0 else 0.0)
    if rows:
        hours.append(_number(rows[-1], "hour_end"))
        values.append(values[-1])
    return hours, values


def _reopt_lines(axis, rows: Sequence[Dict[str, Any]], label: bool) -> None:
    for index, row in enumerate(rows):
        axis.axvline(
            _number(row, "hour_start"),
            color="#6b7280",
            linestyle="--",
            linewidth=0.9,
            alpha=0.55,
            label="Thời điểm tái tối ưu" if (label and index == 0) else None,
        )


def plot_timeline(
    slot_rows: Sequence[Dict[str, Any]],
    output: Path,
    *,
    method: str = "ga",
    rho_ratio: Optional[float] = None,
    y0_lightpaths: Optional[int] = None,
):
    """The centrepiece: throughput against offered load, and the step in
    lightpath count that drops at each re-optimization instant."""
    runs = pick_runs(slot_rows, rho_ratio=rho_ratio)
    rows = runs.get(method)
    if not rows:
        return None

    figure, (top, bottom) = plt.subplots(
        2, 1, figsize=(12.0, 7.2), sharex=True, height_ratios=[3, 2]
    )
    hours, offered = _mean_rate(rows, "offered_gbps_timeunits", "")
    _, carried = _mean_rate(rows, "carried_gbps_timeunits", "")

    top.step(hours, offered, where="post", color=C_OFFERED, linestyle="--",
             linewidth=1.8, label="Lưu lượng chào (offered)")
    top.step(hours, carried, where="post", color=METHOD_COLOR[method],
             linewidth=2.2, label="Throughput")
    top.fill_between(hours, carried, offered, step="post", color=C_BLOCKED,
                     alpha=0.18, label="Lưu lượng bị chặn")
    top.set_ylabel("Lưu lượng (Gbps)")
    top.grid(alpha=0.25)
    _reopt_lines(top, rows, label=True)

    lp_hours, lightpaths = _step_series(rows, "lightpaths")
    bottom.step(lp_hours, lightpaths, where="post", color=C_LIGHTPATH,
                linewidth=2.2, label="Số lightpath")
    if y0_lightpaths:
        bottom.axhline(y0_lightpaths, color="#6b7280", linestyle=":",
                       linewidth=1.4, label=f"y⁰ ban đầu ({y0_lightpaths})")
    # Service-disruption markers sit on the step curve at their own slot, with
    # area proportional to how many live flows were rerouted there.
    active = [
        (_number(row, "hour_start"), _number(row, "lightpaths"), _number(row, "reroute_count"))
        for row in rows
        if _number(row, "reroute_count") > 0
    ]
    if active:
        bottom.scatter(
            [hour for hour, _, _ in active],
            [count for _, count, _ in active],
            s=[min(240.0, 12.0 + 3.0 * value) for _, _, value in active],
            color=C_REROUTE, alpha=0.65, zorder=5,
            label="Gián đoạn (đổi đường)",
        )
    bottom.set_ylabel("Số lightpath")
    bottom.set_xlabel("Thời gian quan sát (giờ)")
    bottom.grid(alpha=0.25)
    _reopt_lines(bottom, rows, label=False)

    bootstrap = next((r for r in rows if not _truthy(r["reported"])), None)
    if bootstrap is not None:
        bottom.annotate(
            "khởi tạo\n(không tính vào kết quả)",
            xy=(_number(bootstrap, "hour_start"), min(lightpaths)),
            xytext=(6, 10), textcoords="offset points",
            fontsize=8, color="#6b7280",
        )

    handles, labels = [], []
    for axis in (top, bottom):
        for handle, label in zip(*axis.get_legend_handles_labels()):
            if label not in labels:
                handles.append(handle)
                labels.append(label)
    figure.legend(handles, labels, loc="upper center",
                  bbox_to_anchor=(0.5, 0.965), ncol=4, frameon=False)
    figure.suptitle("Tái tối ưu cuốn chiếu trong 24 giờ", y=0.995)
    figure.tight_layout(rect=(0, 0, 1, 0.90))
    output.parent.mkdir(parents=True, exist_ok=True)
    figure.savefig(output, dpi=FACET_DPI)
    plt.close(figure)
    return figure


def plot_timeline_methods(
    slot_rows: Sequence[Dict[str, Any]],
    output: Path,
    *,
    rho_ratio: Optional[float] = None,
):
    """The same two panels with all three methods overlaid."""
    runs = pick_runs(slot_rows, rho_ratio=rho_ratio)
    if not runs:
        return None

    figure, (top, bottom) = plt.subplots(
        2, 1, figsize=(12.0, 7.2), sharex=True, height_ratios=[3, 2]
    )
    reference = next(iter(runs.values()))
    hours, offered = _mean_rate(reference, "offered_gbps_timeunits", "")
    top.step(hours, offered, where="post", color=C_OFFERED, linestyle="--",
             linewidth=1.8, label="Lưu lượng chào (offered)")

    for method in METHOD_ORDER:
        rows = runs.get(method)
        if not rows:
            continue
        method_hours, carried = _mean_rate(rows, "carried_gbps_timeunits", "")
        top.step(method_hours, carried, where="post",
                 color=METHOD_COLOR[method], linewidth=2.0,
                 label=METHOD_LABEL[method])
        lp_hours, lightpaths = _step_series(rows, "lightpaths")
        bottom.step(lp_hours, lightpaths, where="post",
                    color=METHOD_COLOR[method], linewidth=2.0,
                    label=METHOD_LABEL[method])

    top.set_ylabel("Throughput (Gbps)")
    top.grid(alpha=0.25)
    bottom.set_ylabel("Số lightpath")
    bottom.set_xlabel("Thời gian quan sát (giờ)")
    bottom.grid(alpha=0.25)
    _reopt_lines(top, reference, label=True)
    _reopt_lines(bottom, reference, label=False)

    handles, labels = top.get_legend_handles_labels()
    figure.legend(handles, labels, loc="upper center",
                  bbox_to_anchor=(0.5, 0.965), ncol=4, frameon=False)
    figure.suptitle("Ba phương pháp trên cùng một trục", y=0.995)
    figure.tight_layout(rect=(0, 0, 1, 0.90))
    output.parent.mkdir(parents=True, exist_ok=True)
    figure.savefig(output, dpi=FACET_DPI)
    plt.close(figure)
    return figure


def plot_method_comparison(slot_rows: Sequence[Dict[str, Any]], output: Path,
                           *, rho_ratio: Optional[float] = None):
    runs = pick_runs(slot_rows, rho_ratio=rho_ratio)
    if not runs:
        return None
    panels = (
        ("lightpaths", "Số lightpath"),
        ("blocking_rate_volume", "Tỉ lệ chặn (theo tải)"),
        ("max_transceiver_utilization", "Transceiver cao nhất / giới hạn"),
        ("max_wavelength_utilization", "Bước sóng cao nhất / giới hạn"),
    )
    figure, axes = plt.subplots(2, 2, figsize=(11.5, 7.2), sharex=True)
    for axis, (key, label) in zip(axes.flat, panels):
        for method in METHOD_ORDER:
            rows = [r for r in runs.get(method, []) if _truthy(r["reported"])]
            if not rows:
                continue
            axis.plot(
                [int(r["slot_index"]) for r in rows],
                [_number(r, key) for r in rows],
                marker="o", markersize=5.0, linewidth=2.0,
                color=METHOD_COLOR[method], label=METHOD_LABEL[method],
            )
        axis.set_ylabel(label)
        axis.grid(alpha=0.25)
    for axis in axes[-1]:
        axis.set_xlabel("Slot")
    handles, labels = axes.flat[0].get_legend_handles_labels()
    figure.legend(handles, labels, loc="upper center",
                  bbox_to_anchor=(0.5, 0.955), ncol=3, frameon=False)
    figure.suptitle("So sánh theo từng slot", y=0.995)
    figure.tight_layout(rect=(0, 0, 1, 0.90))
    output.parent.mkdir(parents=True, exist_ok=True)
    figure.savefig(output, dpi=FACET_DPI)
    plt.close(figure)
    return figure


def plot_rho_sweep(run_rows: Sequence[Dict[str, Any]], output: Path):
    ga = [row for row in run_rows if row["method"] == "ga"]
    if len({_number(row, "rho_ratio") for row in ga}) < 2:
        return None
    ga.sort(key=lambda row: _number(row, "rho_ratio"))
    ratios = [_number(row, "rho_ratio") for row in ga]
    panels = (
        ("mean_lightpaths", "Số lightpath trung bình"),
        ("blocking_rate_volume", "Tỉ lệ chặn (theo tải)"),
        ("total_reconfiguration", "Tổng q⁺+q⁻"),
        ("lightpath_hours", "Lightpath-giờ"),
    )
    held = [int(_number(row, "slots_held")) for row in ga]
    figure, axes = plt.subplots(2, 2, figsize=(11.5, 7.2), sharex=True)
    for axis, (key, label) in zip(axes.flat, panels):
        values = [_number(row, key) for row in ga]
        axis.plot(ratios, values, marker="o", markersize=5.5, linewidth=2.2,
                  color=METHOD_COLOR["ga"])
        # A chain containing held slots is not "rho = r|L|" but "rho = r|L|
        # where it was achievable", so the count has to travel with the point.
        for ratio, value, count in zip(ratios, values, held):
            if count:
                axis.annotate(
                    f"{count} held",
                    xy=(ratio, value), xytext=(0, -14),
                    textcoords="offset points", ha="center",
                    fontsize=8, color=C_BLOCKED,
                )
        axis.set_ylabel(label)
        axis.grid(alpha=0.25)
    for axis in axes[-1]:
        axis.set_xlabel("r  (ρ = ⌈r·|L|⌉)")
    note = (
        "điểm có nhãn 'held' chứa slot không tái cấu hình được trong ρ"
        if any(held)
        else "mọi slot đều tái cấu hình được trong ρ"
    )
    figure.suptitle(f"Ảnh hưởng của ngân sách tái cấu hình ρ\n{note}", y=0.995,
                    fontsize=11)
    figure.tight_layout(rect=(0, 0, 1, 0.90))
    output.parent.mkdir(parents=True, exist_ok=True)
    figure.savefig(output, dpi=FACET_DPI)
    plt.close(figure)
    return figure


def plot_safety_pareto(run_rows: Sequence[Dict[str, Any]], output: Path):
    """Lightpaths against blocking, parameterised by the safety margin."""
    ga = [row for row in run_rows if row["method"] == "ga"]
    if len({_number(row, "safety_margin") for row in ga}) < 2:
        return None
    ga.sort(key=lambda row: _number(row, "safety_margin"))
    # A margin so large that the network cannot be built is not a point on the
    # trade-off curve; joining it to the front would draw a smooth line down to
    # a configuration that does not exist.
    front = [row for row in ga if not int(_number(row, "slots_held"))]
    collapsed = [row for row in ga if int(_number(row, "slots_held"))]

    figure, axis = plt.subplots(figsize=(8.2, 5.4))
    if front:
        axis.plot(
            [_number(row, "mean_lightpaths") for row in front],
            [_number(row, "blocking_rate_volume") for row in front],
            marker="o", markersize=6.0, linewidth=2.0, color=METHOD_COLOR["ga"],
            label="Đánh đổi khả thi",
        )
    if collapsed:
        axis.scatter(
            [_number(row, "mean_lightpaths") for row in collapsed],
            [_number(row, "blocking_rate_volume") for row in collapsed],
            marker="x", s=90, linewidths=2.2, color=C_BLOCKED,
            label="Biên quá lớn — mạng không dựng nổi",
        )
        axis.legend(loc="center right", frameon=False, fontsize=9)
    for row in ga:
        held = int(_number(row, "slots_held"))
        axis.annotate(
            f"s={_number(row, 'safety_margin'):.2f}",
            xy=(_number(row, "mean_lightpaths"), _number(row, "blocking_rate_volume")),
            xytext=(0, 8), textcoords="offset points", fontsize=8, ha="center",
        )
        if held:
            # A collapsed point is not a trade-off, it is a configuration the
            # network could not build at all; it must not read as one.
            axis.annotate(
                f"{held} held",
                xy=(_number(row, "mean_lightpaths"), _number(row, "blocking_rate_volume")),
                xytext=(0, -16), textcoords="offset points",
                fontsize=8, ha="center", color=C_BLOCKED,
            )
    axis.set_xlabel("Số lightpath trung bình")
    axis.set_ylabel("Tỉ lệ chặn (theo tải)")
    axis.grid(alpha=0.25)
    figure.suptitle("Đánh đổi lightpath và blocking theo biên an toàn", y=0.98)
    figure.tight_layout(rect=(0, 0, 1, 0.94))
    output.parent.mkdir(parents=True, exist_ok=True)
    figure.savefig(output, dpi=PANEL_DPI)
    plt.close(figure)
    return figure


def plot_gain_vs_initial(run_rows: Sequence[Dict[str, Any]], output: Path,
                         *, rho_ratio: Optional[float] = None):
    """Everything normalised to the unoptimized baseline at 100%."""
    chosen: Dict[str, Dict[str, Any]] = {}
    for row in run_rows:
        method = row["method"]
        if method == "ga" and rho_ratio is not None:
            if abs(_number(row, "rho_ratio") - rho_ratio) > 1e-9:
                continue
        chosen.setdefault(method, row)
    reference = chosen.get("y0")
    if reference is None or len(chosen) < 2:
        return None

    # Reconfiguration is deliberately absent: y0 never reconfigures, so a
    # percentage of it is undefined.  dynamic_reconfiguration.png shows it on
    # its own scale.
    metrics = (
        ("lightpath_hours", "Lightpath-giờ"),
        ("blocked_gbps_hours", "Lưu lượng bị chặn"),
        ("carried_gbps_hours", "Lưu lượng chở được"),
    )
    present = [method for method in METHOD_ORDER if chosen.get(method) is not None]
    figure, axis = plt.subplots(figsize=(9.4, 5.2))
    width = min(0.26, 0.82 / max(1, len(present)))
    centre = (len(present) - 1) / 2.0
    for offset, method in enumerate(present):
        row = chosen[method]
        values = []
        for key, _ in metrics:
            base = _number(reference, key)
            values.append(100.0 * _number(row, key) / base if base > 0 else 0.0)
        positions = [index + (offset - centre) * width for index in range(len(metrics))]
        bars = axis.bar(positions, values, width=width,
                        color=METHOD_COLOR[method], label=METHOD_LABEL[method])
        for bar, value in zip(bars, values):
            axis.annotate(f"{value:.0f}", xy=(bar.get_x() + bar.get_width() / 2, value),
                          xytext=(0, 3), textcoords="offset points",
                          ha="center", fontsize=8)
    axis.axhline(100.0, color="#6b7280", linestyle=":", linewidth=1.2)
    axis.set_xticks(range(len(metrics)))
    axis.set_xticklabels([label for _, label in metrics])
    axis.set_ylabel("So với y⁰ đóng băng (%)")
    axis.grid(alpha=0.25, axis="y")
    handles, labels = axis.get_legend_handles_labels()
    figure.legend(handles, labels, loc="upper center",
                  bbox_to_anchor=(0.5, 0.955), ncol=3, frameon=False)
    figure.suptitle("Cải thiện so với trạng thái không tối ưu", y=0.995)
    figure.tight_layout(rect=(0, 0, 1, 0.88))
    output.parent.mkdir(parents=True, exist_ok=True)
    figure.savefig(output, dpi=PANEL_DPI)
    plt.close(figure)
    return figure


def plot_blocking_breakdown(slot_rows: Sequence[Dict[str, Any]], output: Path,
                            *, method: str = "ga",
                            rho_ratio: Optional[float] = None):
    runs = pick_runs(slot_rows, rho_ratio=rho_ratio)
    rows = [r for r in runs.get(method, []) if _truthy(r["reported"])]
    if not rows:
        return None
    reasons = (
        ("blocked_capacity", "Hết dung lượng", C_BLOCKED),
        ("blocked_peering", "Hết peering", "#d97706"),
        ("blocked_transceiver", "Hết transceiver", C_REROUTE),
        ("blocked_wavelength", "Hết bước sóng", "#0d9488"),
        ("blocked_unroutable", "Không có đường", "#6b7280"),
        ("dropped_at_reopt", "Rớt khi tái tối ưu", "#111827"),
    )
    slots = [int(row["slot_index"]) for row in rows]
    figure, axis = plt.subplots(figsize=(9.6, 5.2))
    bottom = [0.0] * len(rows)
    for key, label, colour in reasons:
        values = [_number(row, key) for row in rows]
        if not any(values):
            continue
        axis.bar(slots, values, bottom=bottom, color=colour, label=label)
        bottom = [b + v for b, v in zip(bottom, values)]
    axis.set_xlabel("Slot")
    axis.set_ylabel("Số request bị chặn")
    axis.grid(alpha=0.25, axis="y")
    handles, labels = axis.get_legend_handles_labels()
    figure.legend(handles, labels, loc="upper center",
                  bbox_to_anchor=(0.5, 0.955), ncol=3, frameon=False)
    figure.suptitle(f"Lý do chặn theo slot — {METHOD_LABEL.get(method, method)}", y=0.995)
    figure.tight_layout(rect=(0, 0, 1, 0.88))
    output.parent.mkdir(parents=True, exist_ok=True)
    figure.savefig(output, dpi=PANEL_DPI)
    plt.close(figure)
    return figure


def plot_reconfiguration(slot_rows: Sequence[Dict[str, Any]], output: Path,
                         *, rho_ratio: Optional[float] = None):
    runs = pick_runs(slot_rows, rho_ratio=rho_ratio)
    rows = [r for r in runs.get("ga", []) if _truthy(r["reported"])]
    if not rows:
        return None
    slots = [int(row["slot_index"]) for row in rows]
    added = [_number(row, "added_lightpaths") for row in rows]
    removed = [_number(row, "removed_lightpaths") for row in rows]
    figure, axis = plt.subplots(figsize=(9.6, 5.2))
    axis.bar(slots, added, color=C_LIGHTPATH, label="q⁺ (mở thêm)")
    axis.bar(slots, removed, bottom=added, color=C_BLOCKED, label="q⁻ (gỡ bỏ)")
    axis.plot(slots, [_number(row, "rho") for row in rows], color="#111827",
              linestyle="--", marker="o", markersize=4.5, label="Ngân sách ρ")
    axis.plot(slots, [_number(row, "reroute_count") for row in rows],
              color=C_REROUTE, marker="s", markersize=4.5, linewidth=1.6,
              label="Số flow bị đổi đường")
    axis.set_xlabel("Slot")
    axis.set_ylabel("Số lightpath")
    axis.grid(alpha=0.25, axis="y")
    handles, labels = axis.get_legend_handles_labels()
    figure.legend(handles, labels, loc="upper center",
                  bbox_to_anchor=(0.5, 0.955), ncol=4, frameon=False)
    figure.suptitle("Tái cấu hình theo slot so với ngân sách ρ", y=0.995)
    figure.tight_layout(rect=(0, 0, 1, 0.88))
    output.parent.mkdir(parents=True, exist_ok=True)
    figure.savefig(output, dpi=PANEL_DPI)
    plt.close(figure)
    return figure


FIGURES = (
    "dynamic_paper_timeline.png",
    "dynamic_timeline_ga.png",
    "dynamic_timeline_methods.png",
    "dynamic_method_comparison.png",
    "dynamic_rho_sweep.png",
    "dynamic_safety_pareto.png",
    "dynamic_gain_vs_initial.png",
    "dynamic_blocking_breakdown.png",
    "dynamic_reconfiguration.png",
)


def render_all(
    slot_rows: Sequence[Dict[str, Any]],
    run_rows: Sequence[Dict[str, Any]],
    output: Path,
    *,
    rho_ratio: Optional[float] = None,
    y0_lightpaths: Optional[int] = None,
    events: Optional[Sequence[Tuple[float, str]]] = None,
) -> List[str]:
    """Draw everything the data supports; skip what it does not."""
    written: List[str] = []
    jobs = (
        ("dynamic_paper_timeline.png",
         lambda path: plot_paper_timeline(slot_rows, path, rho_ratio=rho_ratio,
                                          events=events)),
        ("dynamic_timeline_ga.png",
         lambda path: plot_timeline(slot_rows, path, rho_ratio=rho_ratio,
                                    y0_lightpaths=y0_lightpaths)),
        ("dynamic_timeline_methods.png",
         lambda path: plot_timeline_methods(slot_rows, path, rho_ratio=rho_ratio)),
        ("dynamic_method_comparison.png",
         lambda path: plot_method_comparison(slot_rows, path, rho_ratio=rho_ratio)),
        ("dynamic_rho_sweep.png", lambda path: plot_rho_sweep(run_rows, path)),
        ("dynamic_safety_pareto.png", lambda path: plot_safety_pareto(run_rows, path)),
        ("dynamic_gain_vs_initial.png",
         lambda path: plot_gain_vs_initial(run_rows, path, rho_ratio=rho_ratio)),
        ("dynamic_blocking_breakdown.png",
         lambda path: plot_blocking_breakdown(slot_rows, path, rho_ratio=rho_ratio)),
        ("dynamic_reconfiguration.png",
         lambda path: plot_reconfiguration(slot_rows, path, rho_ratio=rho_ratio)),
    )
    for name, draw in jobs:
        if draw(output / name) is not None:
            written.append(name)
    return written


def plot_paper_timeline(
    slot_rows: Sequence[Dict[str, Any]],
    output: Path,
    *,
    rho_ratio: Optional[float] = None,
    events: Optional[Sequence[Tuple[float, str]]] = None,
    upper: str = "ga",
    lower: str = "y0",
):
    """The figure the work was specified from.

    Offered load above the throughput of two methods on one axis, with a
    dashed vertical at every re-optimization instant, service-disruption
    markers where live flows were rerouted, and the request arrival and
    departure events on a rail below.
    """
    runs = pick_runs(slot_rows, rho_ratio=rho_ratio)
    top_rows = runs.get(upper)
    low_rows = runs.get(lower)
    if not top_rows:
        return None

    figure, (axis, rail) = plt.subplots(
        2, 1, figsize=(12.6, 7.4), sharex=True, height_ratios=[4, 1]
    )

    hours, offered = _mean_rate(top_rows, "offered_gbps_timeunits", "")
    axis.step(hours, offered, where="post", color=C_OFFERED, linewidth=2.6,
              label="Offered load")
    _, carried_top = _mean_rate(top_rows, "carried_gbps_timeunits", "")
    axis.step(hours, carried_top, where="post", color=C_LIGHTPATH, linewidth=2.4,
              label=f"Throughput — {METHOD_LABEL.get(upper, upper)}")
    if low_rows:
        low_hours, carried_low = _mean_rate(low_rows, "carried_gbps_timeunits", "")
        axis.step(low_hours, carried_low, where="post", color=METHOD_COLOR["greedy"],
                  linewidth=2.4, label=f"Throughput — {METHOD_LABEL.get(lower, lower)}")
        axis.fill_between(low_hours, carried_low, offered[: len(carried_low)],
                          step="post", color=C_BLOCKED, alpha=0.10)

    _reopt_lines(axis, top_rows, label=True)
    axis.set_ylabel("Lưu lượng (Gbps)")
    axis.grid(alpha=0.25)
    axis.set_ylim(bottom=0)

    # Service disruption: a live flow moved to another path at a
    # re-optimization instant.
    disruptions = [
        (_number(row, "hour_start"), _number(row, "reroute_count"))
        for row in top_rows
        if _number(row, "reroute_count") > 0
    ]
    for hour, count in disruptions:
        axis.annotate(
            "SD", xy=(hour, 0), xytext=(0, 14), textcoords="offset points",
            ha="center", fontsize=8, color="white", fontweight="bold",
            bbox=dict(boxstyle="round,pad=0.30", facecolor="#1f4e5f", edgecolor="none"),
        )
    if disruptions:
        axis.plot([], [], marker="s", linestyle="", color="#1f4e5f",
                  label="SD — gián đoạn do đổi đường")

    if events:
        for hour, kind in events:
            if kind == ARRIVAL:
                rail.vlines(hour, 0.08, 0.95, color=METHOD_COLOR["ga"],
                            linewidth=0.45, alpha=0.5)
            else:
                rail.vlines(hour, -0.95, -0.08, color=METHOD_COLOR["greedy"],
                            linewidth=0.45, alpha=0.5)
        rail.plot([], [], color=METHOD_COLOR["ga"], label="request đến")
        rail.plot([], [], color=METHOD_COLOR["greedy"], label="request rời")
        rail.legend(loc="upper right", frameon=False, fontsize=8, ncol=2)
    rail.axhline(0.0, color="#1f4e5f", linewidth=1.4)
    rail.set_ylim(-1.2, 1.4)
    rail.set_yticks([])
    rail.set_xlabel("Thời gian quan sát (giờ)")
    for index, row in enumerate(top_rows):
        hour = _number(row, "hour_start")
        rail.axvline(hour, color="#6b7280", linestyle="--", linewidth=0.9, alpha=0.55)
        rail.annotate(f"n={index}" if index < 2 else str(index),
                      xy=(hour, -1.1), fontsize=7, color="#6b7280", ha="left")

    handles, labels = axis.get_legend_handles_labels()
    figure.legend(handles, labels, loc="upper center",
                  bbox_to_anchor=(0.5, 0.965), ncol=4, frameon=False)
    figure.suptitle(
        "Tái tối ưu cuốn chiếu: lưu lượng chào, throughput và thời điểm tái cấu hình",
        y=0.995,
    )
    figure.tight_layout(rect=(0, 0, 1, 0.90))
    output.parent.mkdir(parents=True, exist_ok=True)
    figure.savefig(output, dpi=FACET_DPI)
    plt.close(figure)
    return figure

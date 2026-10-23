"""Stable string-id to integer mapping.

``StrictInstance`` indexes nodes by ``int``; the dataset uses ``ip_13`` /
``opt_4``.  The integer is the numeric suffix, never an enumeration order: an
enumeration would silently change if the dataset were regenerated with a
different row order, turning every stored result into nonsense without any
error.  A malformed id therefore raises instead of falling back.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import csv
import hashlib
from pathlib import Path
import re
from typing import Dict, Iterable, List, Sequence

IP_PATTERN = re.compile(r"^ip_(\d+)$")
OPT_PATTERN = re.compile(r"^opt_(\d+)$")

IDMAP_FIELDS = ["kind", "dataset_id", "int_id"]


@dataclass(frozen=True)
class IdMap:
    ip_to_int: Dict[str, int] = field(default_factory=dict)
    opt_to_int: Dict[str, int] = field(default_factory=dict)
    int_to_ip: Dict[int, str] = field(default_factory=dict)
    int_to_opt: Dict[int, str] = field(default_factory=dict)

    def ip(self, name: str) -> int:
        try:
            return self.ip_to_int[name]
        except KeyError:
            raise KeyError(f"Unknown IP node id {name!r}") from None

    def opt(self, name: str) -> int:
        try:
            return self.opt_to_int[name]
        except KeyError:
            raise KeyError(f"Unknown optical node id {name!r}") from None

    def ip_name(self, value: int) -> str:
        return self.int_to_ip[value]

    def opt_name(self, value: int) -> str:
        return self.int_to_opt[value]

    def digest(self) -> str:
        """Order-independent fingerprint, embedded in run manifests."""
        parts: List[str] = []
        for kind, mapping in (("ip", self.ip_to_int), ("opt", self.opt_to_int)):
            for name in sorted(mapping):
                parts.append(f"{kind}:{name}:{mapping[name]}")
        return hashlib.sha256("\n".join(parts).encode("utf-8")).hexdigest()

    def rows(self) -> List[Dict[str, object]]:
        rows: List[Dict[str, object]] = []
        for name in sorted(self.ip_to_int, key=lambda key: self.ip_to_int[key]):
            rows.append({"kind": "ip", "dataset_id": name, "int_id": self.ip_to_int[name]})
        for name in sorted(self.opt_to_int, key=lambda key: self.opt_to_int[key]):
            rows.append({"kind": "opt", "dataset_id": name, "int_id": self.opt_to_int[name]})
        return rows


def _parse(names: Iterable[str], pattern: re.Pattern, kind: str) -> Dict[str, int]:
    mapping: Dict[str, int] = {}
    for name in names:
        match = pattern.match(name)
        if match is None:
            raise ValueError(
                f"{kind} id {name!r} does not match {pattern.pattern}; "
                f"refusing to fall back to enumeration order"
            )
        value = int(match.group(1))
        if name in mapping:
            continue
        mapping[name] = value
    seen: Dict[int, str] = {}
    for name, value in mapping.items():
        if value in seen:
            raise ValueError(
                f"{kind} ids {seen[value]!r} and {name!r} both map to {value}"
            )
        seen[value] = name
    return mapping


def build_id_map(ip_names: Sequence[str], optical_names: Sequence[str]) -> IdMap:
    ip_to_int = _parse(ip_names, IP_PATTERN, "IP node")
    opt_to_int = _parse(optical_names, OPT_PATTERN, "optical node")
    return IdMap(
        ip_to_int=ip_to_int,
        opt_to_int=opt_to_int,
        int_to_ip={value: name for name, value in ip_to_int.items()},
        int_to_opt={value: name for name, value in opt_to_int.items()},
    )


def write_id_map(path: str | Path, idmap: IdMap) -> None:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    with open(target, "w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=IDMAP_FIELDS, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(idmap.rows())


def read_id_map(path: str | Path) -> IdMap:
    ip_names: List[str] = []
    opt_names: List[str] = []
    with open(path, "r", encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            if row["kind"] == "ip":
                ip_names.append(row["dataset_id"])
            elif row["kind"] == "opt":
                opt_names.append(row["dataset_id"])
            else:
                raise ValueError(f"Unknown id map kind {row['kind']!r}")
    return build_id_map(ip_names, opt_names)

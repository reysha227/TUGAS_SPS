"""Common recording model and conservative delimited-file reader."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
import csv
import re
from typing import Any

import numpy as np


@dataclass
class Recording:
    recording_id: str
    axis: np.ndarray
    values: np.ndarray
    channel_names: list[str]
    fs_hz: float | None = None
    label: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)
    axis_unit: str = "sample"
    group_id: str | None = None

    def __post_init__(self) -> None:
        self.axis = np.asarray(self.axis)
        self.values = np.asarray(self.values, dtype=float)
        if self.values.ndim == 1:
            self.values = self.values[:, None]
        if self.values.ndim != 2:
            raise ValueError("values must be a two-dimensional N x C matrix")
        if self.axis.ndim != 1 or len(self.axis) != len(self.values):
            raise ValueError("axis length must match the number of value rows")
        if len(self.channel_names) != self.values.shape[1]:
            raise ValueError("channel_names length must match the number of columns")
        if self.fs_hz is not None and self.fs_hz <= 0:
            raise ValueError("fs_hz must be positive when provided")


def read_numeric_table(path: str | Path) -> tuple[list[str] | None, np.ndarray]:
    """Read a rectangular numeric CSV/TXT table without guessing its axis semantics."""
    path = Path(path)
    text = None
    for encoding in ("utf-8-sig", "utf-8", "latin-1"):
        try:
            text = path.read_text(encoding=encoding)
            break
        except UnicodeDecodeError:
            continue
    if text is None:
        raise UnicodeError(f"Could not decode {path}")

    lines = [line.strip() for line in text.splitlines() if line.strip() and not line.lstrip().startswith("#")]
    if not lines:
        return None, np.empty((0, 0), dtype=float)

    sample = "\n".join(lines[:10])
    try:
        delimiter = csv.Sniffer().sniff(sample, delimiters=",;\t|").delimiter
    except csv.Error:
        delimiter = None

    def split_row(line: str) -> list[str]:
        if delimiter:
            return [cell.strip() for cell in next(csv.reader([line], delimiter=delimiter))]
        return re.split(r"\s+", line.strip())

    first = split_row(lines[0])
    has_header = False
    try:
        [float(value) for value in first]
    except ValueError:
        has_header = True

    headers = first if has_header else None
    data_lines = lines[1:] if has_header else lines
    rows: list[list[float]] = []
    width = len(headers) if headers else len(first)
    for line in data_lines:
        cells = split_row(line)
        if len(cells) != width:
            continue
        try:
            rows.append([float(value) for value in cells])
        except ValueError:
            continue
    return headers, np.asarray(rows, dtype=float).reshape((-1, width))
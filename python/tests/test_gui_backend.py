from __future__ import annotations

from pathlib import Path
import sys

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "python"))

from gui.app import Backend


def test_backend_loads_sample_and_processes_python_filter() -> None:
    backend = Backend()
    assert backend.fileName == "beef.csv"
    assert backend.channels
    backend.process("Moving average", 15, 0.05, 4, 2.0, True, "hann", "none")
    assert len(backend.rawData) == len(backend.filtData) == len(backend.timeAxis)
    assert backend.backendName == "Python (NumPy DSP)"
    assert backend.specF
    assert backend.frequencyUnit == "Hz"


def test_backend_export_matches_common_csv_schema(tmp_path: Path) -> None:
    backend = Backend()
    destination = tmp_path / "filtered.csv"
    backend.saveCsv(str(destination))
    result = pd.read_csv(destination)
    assert list(result.columns) == ["time_min", "raw", "filtered"]
    np.testing.assert_allclose(result["raw"], backend.rawData)
    np.testing.assert_allclose(result["filtered"], backend.filtData)


def test_backend_does_not_claim_fft_for_irregular_timestamps() -> None:
    backend = Backend()
    fruit = ROOT / "sample_data" / "fruit.csv"
    backend.openFile(str(fruit))
    assert "unavailable" == backend.frequencyUnit or not backend.specF

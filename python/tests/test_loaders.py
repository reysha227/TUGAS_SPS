from pathlib import Path
import sys
from datetime import datetime, timezone

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "python"))

from enose_sps import Recording, iter_recordings


@pytest.mark.parametrize("dataset_id", ["beef", "pork", "explosives", "polymer", "ob", "calibration", "nh3h2", "fruit"])
def test_dataset_loader_yields_valid_recording(dataset_id: str) -> None:
    recording = next(iter_recordings(ROOT, dataset_id))
    assert isinstance(recording, Recording)
    assert recording.values.ndim == 2
    assert recording.values.shape[0] == len(recording.axis)
    assert recording.values.shape[1] == len(recording.channel_names)


def test_ob_uses_voltage_axis_and_nh3h2_does_not_claim_hz() -> None:
    ob = next(iter_recordings(ROOT, "ob"))
    mixture = next(iter_recordings(ROOT, "nh3h2"))
    np.testing.assert_allclose(ob.axis, np.arange(2.6, 5.4 + 0.1, 0.2), atol=1e-12)
    assert ob.axis_unit == "V"
    assert mixture.axis_unit == "sample"
    assert mixture.fs_hz is None


def test_target_fields_are_not_signal_channels() -> None:
    recording = next(iter_recordings(ROOT, "nh3h2"))
    assert recording.values.shape[1] == 10
    assert "gas_a" in recording.metadata
    assert "gas_b" in recording.metadata
    assert "Label" not in recording.channel_names


def test_fruit_loader_keeps_all_object_sensor_series() -> None:
    recordings = list(iter_recordings(ROOT, "fruit"))
    assert len(recordings) == 276
    assert sum(recording.metadata["label_column"] == "level" for recording in recordings) == 10
    assert sum(recording.metadata["label_column"] is None for recording in recordings) == 20
    for recording in recordings:
        timestamps = recording.metadata["created_at_utc_s"]
        assert len(timestamps) == len(recording.axis)
        assert len(recording.metadata["feed_id_sequence"]) == len(recording.axis)
        assert recording.metadata["feed_ids"]
        assert timestamps[0] > 1_700_000_000
        assert datetime.fromtimestamp(timestamps[0], timezone.utc).year == 2025
        assert recording.axis[0] == 0


def test_recording_rejects_mismatched_axis() -> None:
    with pytest.raises(ValueError, match="axis length"):
        Recording("bad", np.arange(2), np.ones((3, 1)), ["MQ2"])

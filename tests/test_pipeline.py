import json

import pytest

from lazarus.pipeline import _partition_probe_file


def test_manual_probe_sets_are_partitioned_and_recorded(tmp_path):
    source = tmp_path / "probes.jsonl"
    source.write_text("\n".join([
        json.dumps({"target": "m.f", "case_id": "a1", "set": "A", "args": [1], "kwargs": {}}),
        json.dumps({"target": "m.f", "case_id": "b1", "set": "B", "args": [2], "kwargs": {}}),
    ]))
    paths, counts = _partition_probe_file(source, tmp_path)
    assert counts == {"A": 1, "B": 1}
    assert json.loads(paths["A"].read_text())["case_id"] == "a1"
    assert json.loads(paths["B"].read_text())["case_id"] == "b1"


def test_unlabelled_manual_probes_fail_closed(tmp_path):
    source = tmp_path / "probes.jsonl"
    source.write_text(json.dumps({"target": "m.f", "case_id": "same", "args": [], "kwargs": {}}))
    with pytest.raises(ValueError, match="set A or B"):
        _partition_probe_file(source, tmp_path)


def test_manual_probe_overlap_is_rejected(tmp_path):
    source = tmp_path / "probes.jsonl"
    item = {"target": "m.f", "case_id": "same", "args": [], "kwargs": {}}
    source.write_text("\n".join([json.dumps({**item, "set": "A"}), json.dumps({**item, "set": "B"})]))
    with pytest.raises(ValueError, match="more than once"):
        _partition_probe_file(source, tmp_path)

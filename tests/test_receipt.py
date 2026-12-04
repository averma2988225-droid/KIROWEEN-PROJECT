from lazarus.receipt import Receipt, verdict


def test_small_or_invalid_runs_are_unverified():
    assert verdict({"compared": 2, "exact": 2, "score": 100.0}) == "UNVERIFIED"
    assert verdict({"compared": 3, "exact": 3, "invalid": 1, "score": 100.0}) == "PARTIAL"


def test_near_matches_are_not_exact_verification():
    assert verdict({"compared": 3, "exact": 2, "near": 1, "different": 0}) == "VERIFIED_NEAR"


def test_verdict_explains_partial_evidence():
    assert verdict({"compared": 3, "exact": 3, "invalid": 1, "different": 0}) == "PARTIAL"


def test_receipt_has_version_and_evidence_counts():
    receipt = Receipt("demo", "2020-01-01", "3.8", "3.12", after={
        "compared": 3, "exact": 3, "near": 0, "different": 0,
    })
    data = receipt.to_dict()
    assert data["schema_version"] == 1
    assert data["counts"]["exact"] == 3
    assert data["verdict"] == "VERIFIED"


def test_receipt_preserves_probe_configuration_and_coverage():
    receipt = Receipt("demo", "2020-01-01", "3.8", "3.12", probe_config={"seed": 7, "cases": 4}, coverage={"old": {"skipped": []}})
    data = receipt.to_dict()
    assert data["probe_config"] == {"seed": 7, "cases": 4}
    assert data["coverage"]["old"]["skipped"] == []


def test_verdict_uses_independent_heldout_results():
    receipt = Receipt("demo", "2020-01-01", "3.8", "3.12",
                      after={"compared": 3, "exact": 3, "different": 0},
                      heldout={"compared": 3, "exact": 2, "different": 1})
    assert receipt.verdict == "FAILED"
    assert receipt.to_dict()["counts"]["different"] == 1


def test_receipt_serializes_counterexamples():
    receipt = Receipt("demo", "2020-01-01", "3.8", "3.12",
                      counterexamples=[{"func": "m.f", "minimized": [0], "kind": "VALUE_MISMATCH"}])
    assert receipt.to_dict()["counterexamples"][0]["minimized"] == [0]

from hypothesis import given, strategies as st
from lazarus.oracle import diff, _eq
from lazarus.receipt import verdict


def case(args, out):
    return {"args": args, "out": out}


def test_equal_and_float_tolerance():
    old = {"m.f": [case("1", {"ok": 0.1 + 0.2})]}
    new = {"m.f": [case("1", {"ok": 0.3})]}
    b = diff(old, new)
    assert b.compared == 1 and b.equal == 1 and b.score == 100.0


def test_new_crash_and_changed_and_exception_types():
    old = {"m.f": [case("a", {"ok": 1}), case("b", {"ok": 1}), case("c", {"exc": "TypeError"}), case("d", {"exc": "TypeError"})]}
    new = {"m.f": [case("a", {"exc": "AttributeError"}), case("b", {"ok": 2}), case("c", {"exc": "TypeError"}), case("d", {"exc": "ValueError"})]}
    b = diff(old, new)
    assert b.kinds() == {"EXECUTION_ERROR": 1, "VALUE_MISMATCH": 1, "EXCEPTION_MISMATCH": 1}
    assert b.equal == 1 and b.different == 3


def test_input_drift_excluded():
    b = diff({"m.f": [case("a", {"ok": 1})]}, {"m.f": [case("DIFFERENT", {"ok": 9})]})
    assert b.compared == 0 and b.input_drift == 1 and b.invalid == 1 and verdict(b.to_dict()) == "UNVERIFIED"


def test_extra_case_is_invalid_not_silently_dropped():
    old = {"m.f": [case("a", {"ok": 1}), case("b", {"ok": 2})]}
    new = {"m.f": [case("a", {"ok": 1})]}
    b = diff(old, new)
    assert b.equal == 1 and b.invalid == 1 and b.kinds() == {"INVALID_CASE": 1}


def test_case_ids_prevent_reordered_inputs_from_passing():
    old = {"m.f": [
        {"case_id": "a", "args": "first", "out": {"ok": 1}},
        {"case_id": "b", "args": "second", "out": {"ok": 2}},
    ]}
    new = {"m.f": [
        {"case_id": "b", "args": "second", "out": {"ok": 2}},
        {"case_id": "a", "args": "first", "out": {"ok": 1}},
    ]}
    b = diff(old, new)
    assert b.equal == 2 and b.invalid == 0


def test_near_match_is_counted_separately():
    b = diff({"m.f": [case("1", {"ok": 0.1 + 0.2})]}, {"m.f": [case("1", {"ok": 0.3})]})
    assert b.near == 1 and b.exact == 0 and b.equal == 1


def test_duplicate_case_ids_are_invalid_evidence():
    old = {"m.f": [
        {"case_id": "same", "args": "a", "out": {"ok": 1}},
        {"case_id": "same", "args": "b", "out": {"ok": 2}},
    ]}
    new = {"m.f": [{"case_id": "same", "args": "a", "out": {"ok": 1}}]}
    b = diff(old, new)
    assert b.invalid == 1 and b.kinds()["INVALID_CASE"] == 1


def test_two_import_failures_are_not_an_exact_match():
    old = {"<import> m": [case("", {"exc": "ImportError"})]}
    new = {"<import> m": [case("", {"exc": "ModuleNotFoundError"})]}
    b = diff(old, new)
    assert b.compared == 0 and b.invalid == 1 and b.kinds() == {"IMPORT_FAILURE": 1}


def test_float_edges_and_large_integers_remain_distinct():
    assert diff({"m.f": [case("nan", {"ok": float("nan")})]}, {"m.f": [case("nan", {"ok": float("nan")})]}).exact == 1
    assert diff({"m.f": [case("inf", {"ok": float("inf")})]}, {"m.f": [case("inf", {"ok": float("-inf")})]}).different == 1
    huge = 10**100
    assert diff({"m.f": [case("huge", {"ok": huge})]}, {"m.f": [case("huge", {"ok": huge + 1})]}).different == 1


def test_nested_sets_are_compared_without_normalizing_them_away():
    assert diff({"m.f": [case("same", {"ok": {1, 2}})]}, {"m.f": [case("same", {"ok": {2, 1}})]}).exact == 1
    assert diff({"m.f": [case("changed", {"ok": {1, 2}})]}, {"m.f": [case("changed", {"ok": {1, 3}})]}).different == 1


def test_strict_mode_promotes_near_match_to_difference():
    from lazarus.oracle import CompareConfig

    b = diff(
        {"m.f": [case("1", {"ok": 0.1 + 0.2})]},
        {"m.f": [case("1", {"ok": 0.3})]},
        CompareConfig(strict=True),
    )
    assert b.near == 0 and b.different == 1


def test_driver_runs_on_platforms_without_sigalrm():
    import sys
    from lazarus.oracle import run_driver

    result = run_driver(sys.executable, "demo/deadlib", ncases=1)
    assert "__lazarus_meta__" in result


def test_user_probe_file_replaces_generated_cases(tmp_path):
    import json
    import sys
    from lazarus.oracle import run_driver

    probe_file = tmp_path / "probes.jsonl"
    probe_file.write_text(json.dumps({
        "target": "lazarus.receipt.verdict",
        "case_id": "manual-1",
        "args": [{"compared": 3, "exact": 3}],
        "kwargs": {},
    }) + "\n")
    result = run_driver(sys.executable, ".", ncases=1, modules=("lazarus.receipt",), probe_file=probe_file)
    assert result["lazarus.receipt.verdict"][0]["case_id"] == "manual-1"


def test_new_function_is_reported():
    b = diff({"m.f": [case("a", {"ok": 1})]}, {"m.f": [case("a", {"ok": 1})], "m.g": []})
    assert b.new_functions == 1 and b.kinds() == {"new_function": 1}


def test_missing_function_and_import_error():
    b = diff({"m.f": [case("a", {"ok": 1})]}, {"<import> m": [case("", {"exc": "ImportError"})]})
    assert {"missing_in_new", "new_import_error"} <= set(b.kinds())


def test_bool_not_equal_to_int():
    assert not _eq(True, 1)


@given(st.lists(st.one_of(st.integers(), st.floats(allow_nan=False, allow_infinity=False), st.text(max_size=5)), max_size=8))
def test_self_diff_is_always_perfect(vals):
    r = {"m.f": [case(str(i), {"ok": v}) for i, v in enumerate(vals)]}
    b = diff(r, r)
    assert b.equal == b.compared and (b.compared == 0 or b.score == 100.0)


@given(st.lists(st.integers(), min_size=1, max_size=8))
def test_any_change_is_detected(vals):
    old = {"m.f": [case(str(i), {"ok": v}) for i, v in enumerate(vals)]}
    new = {"m.f": [case(str(i), {"ok": v + 1}) for i, v in enumerate(vals)]}
    assert diff(old, new).equal == 0

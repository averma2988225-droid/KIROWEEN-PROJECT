from lazarus.shrink import minimize


def test_minimize_reduces_a_failing_nested_input():
    result = minimize([9, 4], lambda value: sum(value) > 0)
    assert result == [1]

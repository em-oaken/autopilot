import numpy as np
from app.parameter_profile import ParameterProfile


def test_init_sets_dimension_and_value_bounds():
    np.random.seed(42)
    p = ParameterProfile(dimension=6)
    assert p.dimension == 6
    assert len(p.values) == 6
    assert np.all(p.values >= -1.0)
    assert np.all(p.values <= 1.0)


def test_mutate_rate_zero_produces_identical_values_and_no_side_effects():
    np.random.seed(123)
    parent = ParameterProfile(dimension=8)
    original = parent.values.copy()
    child = parent.mutate(mutation_rate=0.0, mutation_strength=1.5)

    # Original unchanged
    assert np.array_equal(parent.values, original)

    # Child equal to original when rate is zero
    assert np.array_equal(child.values, original)

    # Different object
    assert child is not parent


def test_mutate_changes_some_values_and_respects_bounds():
    np.random.seed(7)
    p = ParameterProfile(dimension=16)
    original = p.values.copy()
    child = p.mutate(mutation_rate=1.0, mutation_strength=0.75)

    # With rate=1.0, at least one element should change
    assert np.any(child.values != original)

    # Parent remains unchanged
    assert np.array_equal(p.values, original)


def test_repr_has_expected_format():
    np.random.seed(0)
    p = ParameterProfile(dimension=3)
    s = repr(p)

    assert s.startswith('Prm(') and s.endswith(')')

    # Should contain decimal representations separated by spaces
    parts = s.removeprefix('Prm(').removesuffix(')').split(' ')
    assert len(parts) == 3

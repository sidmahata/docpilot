from docpilot.evaluate import hit, reciprocal_rank


def test_hit_when_an_expected_section_is_found():
    assert hit(["x", "b"], ["a", "b"]) == 1.0


def test_no_hit_when_nothing_expected_is_found():
    assert hit(["x", "y"], ["a"]) == 0.0


def test_reciprocal_rank_is_one_over_the_position():
    assert reciprocal_rank(["a"], ["a"]) == 1.0
    assert reciprocal_rank(["x", "a"], ["a"]) == 0.5
    assert reciprocal_rank(["x", "y", "z", "a"], ["a"]) == 0.25


def test_reciprocal_rank_uses_the_first_match_in_the_results():
    # "b" at position 2 comes before "a" at position 3, even though "a" is listed first.
    assert reciprocal_rank(["x", "b", "a"], ["a", "b"]) == 0.5


def test_reciprocal_rank_is_zero_when_not_found_or_empty():
    assert reciprocal_rank(["x", "y"], ["a"]) == 0.0
    assert reciprocal_rank([], ["a"]) == 0.0

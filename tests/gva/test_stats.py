import pytest

from gva import stats


def test_nearest_rank_1_to_20():
    xs = list(range(1, 21))
    assert stats.percentile_nearest_rank(xs, 50) == 10
    assert stats.percentile_nearest_rank(xs, 95) == 19


def test_rejects_empty():
    with pytest.raises(ValueError):
        stats.percentile_nearest_rank([], 50)
    with pytest.raises(ValueError):
        stats.summarize([])
    with pytest.raises(ValueError):
        stats.percentile_nearest_rank([1.0], 0)
    with pytest.raises(ValueError):
        stats.percentile_nearest_rank([1.0], 101)
    with pytest.raises(ValueError):
        stats.wilson_interval(1, 0)
    with pytest.raises(ValueError):
        stats.wilson_interval(11, 10)


def test_indicative_under_30():
    assert stats.summarize([1.0] * 29)["indicative"] is True
    assert stats.summarize([1.0] * 30)["indicative"] is False
    summary = stats.summarize([3.0, 1.0, 2.0])
    assert summary["n"] == 3
    assert summary["min"] == 1.0 and summary["max"] == 3.0
    assert summary["p50"] == 2.0


def test_wilson_interval_known_values():
    low, high = stats.wilson_interval(8, 10)
    assert low == pytest.approx(0.49, abs=0.005)
    assert high == pytest.approx(0.94, abs=0.005)

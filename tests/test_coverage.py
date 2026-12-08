import pytest
from builders import activity, point, right_of_way, straight_line

from running_rights_of_way.coverage import SegmentProximityCoverageCalculator
from running_rights_of_way.domain import CoverageStatus


@pytest.fixture
def calculator() -> SegmentProximityCoverageCalculator:
    return SegmentProximityCoverageCalculator(max_distance_m=20, done_threshold=0.8, partial_threshold=0.2)


def test_run_along_whole_path_is_done(calculator: SegmentProximityCoverageCalculator):
    path = right_of_way("path", straight_line(0, 500))

    [coverage] = calculator.calculate([path], [activity("1", straight_line(0, 500, north_m=5))])

    assert coverage.covered_fraction == pytest.approx(1.0)
    assert coverage.status == CoverageStatus.DONE
    assert coverage.activity_ids == ["1"]


def test_run_along_half_a_path_is_partial(calculator: SegmentProximityCoverageCalculator):
    path = right_of_way("path", straight_line(0, 1000))

    [coverage] = calculator.calculate([path], [activity("1", straight_line(0, 500))])

    assert coverage.covered_fraction == pytest.approx(0.52, abs=0.02)
    assert coverage.status == CoverageStatus.PARTIAL


def test_crossing_a_path_is_not_done_but_lists_the_activity(calculator: SegmentProximityCoverageCalculator):
    path = right_of_way("path", straight_line(0, 1000))
    crossing = [point(-200, 500), point(200, 500)]

    [coverage] = calculator.calculate([path], [activity("7", crossing)])

    assert coverage.status == CoverageStatus.NOT_DONE
    assert coverage.covered_fraction < 0.05
    assert coverage.activity_ids == ["7"]


def test_track_beyond_max_distance_does_not_count(calculator: SegmentProximityCoverageCalculator):
    path = right_of_way("path", straight_line(0, 500))

    [coverage] = calculator.calculate([path], [activity("1", straight_line(0, 500, north_m=40))])

    assert coverage.covered_fraction == 0
    assert coverage.activity_ids == []


def test_coverage_is_over_all_parts_of_a_path(calculator: SegmentProximityCoverageCalculator):
    path = right_of_way("path", straight_line(0, 500), straight_line(0, 500, north_m=300))

    [coverage] = calculator.calculate([path], [activity("1", straight_line(0, 500))])

    assert coverage.covered_fraction == pytest.approx(0.5, abs=0.02)


def test_activity_ids_are_unique_and_per_path(calculator: SegmentProximityCoverageCalculator):
    north = right_of_way("north", straight_line(0, 500, north_m=300))
    south = right_of_way("south", straight_line(0, 500))
    activities = [activity("1", straight_line(0, 500)), activity("2", straight_line(0, 500, north_m=300))]

    coverages = calculator.calculate([north, south], activities)

    assert [c.activity_ids for c in coverages] == [["2"], ["1"]]


def test_no_activities_leaves_every_path_not_done(calculator: SegmentProximityCoverageCalculator):
    paths = [right_of_way("a", straight_line(0, 100)), right_of_way("b", straight_line(0, 100, north_m=500))]

    coverages = calculator.calculate(paths, [activity("1", [point(0, 0)])])

    assert [(c.covered_fraction, c.status) for c in coverages] == [(0, CoverageStatus.NOT_DONE)] * 2

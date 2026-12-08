import pytest
from builders import right_of_way, straight_line

from running_rights_of_way.completion import StatusWeightedCompletionScorer
from running_rights_of_way.domain import CoverageStatus, PathCoverage

PATH = right_of_way("path", straight_line(0, 100))


def coverage(status: CoverageStatus) -> PathCoverage:
    return PathCoverage(right_of_way=PATH, covered_fraction=0.5, status=status, activity_ids=[])


def test_done_counts_fully_partial_counts_half_and_not_done_counts_nothing():
    statuses = [CoverageStatus.DONE, CoverageStatus.PARTIAL, CoverageStatus.NOT_DONE, CoverageStatus.NOT_DONE]

    completion = StatusWeightedCompletionScorer(partial_weight=0.5).score([coverage(s) for s in statuses])

    assert completion.fraction == pytest.approx(1.5 / 4)
    assert completion.path_count == 4
    assert completion.inaccessible_count == 0


def test_inaccessible_paths_are_left_out_of_completion():
    statuses = [CoverageStatus.DONE, CoverageStatus.INACCESSIBLE, CoverageStatus.INACCESSIBLE]

    completion = StatusWeightedCompletionScorer(partial_weight=0.5).score([coverage(s) for s in statuses])

    assert (completion.fraction, completion.path_count, completion.inaccessible_count) == (1.0, 1, 2)


def test_an_area_with_no_paths_is_zero_complete():
    completion = StatusWeightedCompletionScorer(partial_weight=0.5).score([])

    assert (completion.fraction, completion.path_count, completion.inaccessible_count) == (0.0, 0, 0)

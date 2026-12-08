from running_rights_of_way.domain import AreaCompletion, CoverageStatus, PathCoverage


class StatusWeightedCompletionScorer:
    def __init__(self, partial_weight: float):
        self.weights = {CoverageStatus.DONE: 1.0, CoverageStatus.PARTIAL: partial_weight, CoverageStatus.NOT_DONE: 0.0}

    def score(self, coverages: list[PathCoverage]) -> AreaCompletion:
        counted = [c for c in coverages if c.status != CoverageStatus.INACCESSIBLE]
        inaccessible_count = len(coverages) - len(counted)
        if not counted:
            return AreaCompletion(fraction=0.0, path_count=0, inaccessible_count=inaccessible_count)
        total = sum(self.weights[c.status] for c in counted)
        return AreaCompletion(
            fraction=total / len(counted), path_count=len(counted), inaccessible_count=inaccessible_count
        )

import numpy as np
import shapely

from running_rights_of_way.domain import Activity, CoverageStatus, PathCoverage, RightOfWay
from running_rights_of_way.geometry import to_british_national_grid

PIECE_LENGTH_M = 5.0


class SegmentProximityCoverageCalculator:
    def __init__(self, max_distance_m: float, done_threshold: float, partial_threshold: float):
        self.max_distance_m = max_distance_m
        self.done_threshold = done_threshold
        self.partial_threshold = partial_threshold

    def calculate(self, rights_of_way: list[RightOfWay], activities: list[Activity]) -> list[PathCoverage]:
        pieces, piece_path = _labelled_segments(
            [
                (position, _densify(to_british_national_grid(line)))
                for position, r in enumerate(rights_of_way)
                for line in r.lines
            ]
        )
        tracked = [a for a in activities if len(a.track) >= 2]
        track_segments, segment_activity = _labelled_segments(
            [(position, to_british_national_grid(a.track)) for position, a in enumerate(tracked)]
        )
        piece_index, segment_index = shapely.STRtree(track_segments).query(
            shapely.line_interpolate_point(pieces, 0.5, normalized=True),
            predicate="dwithin",
            distance=self.max_distance_m,
        )
        covered = np.zeros(len(pieces), dtype=bool)
        covered[piece_index] = True
        lengths = shapely.length(pieces)
        total_length = np.bincount(piece_path, lengths, minlength=len(rights_of_way))
        covered_length = np.bincount(piece_path, lengths * covered, minlength=len(rights_of_way))
        activity_ids = _activity_ids_by_path(
            len(rights_of_way),
            piece_path[piece_index],
            segment_activity[segment_index],
            [a.summary.id for a in tracked],
        )
        return [
            self._coverage(right_of_way, covered_length[position] / total_length[position], activity_ids[position])
            for position, right_of_way in enumerate(rights_of_way)
        ]

    def _coverage(self, right_of_way: RightOfWay, covered_fraction: float, activity_ids: list[str]) -> PathCoverage:
        return PathCoverage(
            right_of_way=right_of_way,
            covered_fraction=covered_fraction,
            status=self._status(covered_fraction),
            activity_ids=activity_ids,
        )

    def _status(self, covered_fraction: float) -> CoverageStatus:
        if covered_fraction >= self.done_threshold:
            return CoverageStatus.DONE
        if covered_fraction >= self.partial_threshold:
            return CoverageStatus.PARTIAL
        return CoverageStatus.NOT_DONE


def _densify(coordinates: np.ndarray) -> np.ndarray:
    return shapely.get_coordinates(shapely.segmentize(shapely.linestrings(coordinates), PIECE_LENGTH_M))


def _labelled_segments(labelled_lines: list[tuple[int, np.ndarray]]) -> tuple[np.ndarray, np.ndarray]:
    segments = [shapely.linestrings(np.stack([c[:-1], c[1:]], axis=1)) for _, c in labelled_lines]
    labels = [np.full(len(s), label) for (label, _), s in zip(labelled_lines, segments, strict=True)]
    return (
        np.concatenate([np.empty(0, dtype=object), *segments]),
        np.concatenate([np.empty(0, dtype=np.int64), *labels]),
    )


def _activity_ids_by_path(
    path_count: int, path_positions: np.ndarray, activity_positions: np.ndarray, activity_ids: list[str]
) -> list[list[str]]:
    ids_by_path: list[list[str]] = [[] for _ in range(path_count)]
    for path_position, activity_position in np.unique(
        np.column_stack([path_positions, activity_positions]), axis=0
    ).tolist():
        ids_by_path[path_position].append(activity_ids[activity_position])
    return ids_by_path

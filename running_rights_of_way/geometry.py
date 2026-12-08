import numpy as np
from pyproj import Transformer
from shapely.geometry import LineString, MultiLineString

from running_rights_of_way.domain import RightOfWay, TrackPoint

WGS84 = "EPSG:4326"
BRITISH_NATIONAL_GRID = "EPSG:27700"
_TO_BRITISH_NATIONAL_GRID = Transformer.from_crs(WGS84, BRITISH_NATIONAL_GRID, always_xy=True)


def to_line(points: list[TrackPoint]) -> LineString:
    return LineString([(point.lon, point.lat) for point in points])


def to_multi_line(right_of_way: RightOfWay) -> MultiLineString:
    return MultiLineString([to_line(line) for line in right_of_way.lines])


def to_british_national_grid(points: list[TrackPoint]) -> np.ndarray:
    eastings, northings = _TO_BRITISH_NATIONAL_GRID.transform(
        [point.lon for point in points], [point.lat for point in points]
    )
    return np.column_stack([eastings, northings])

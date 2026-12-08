import json
from pathlib import Path

from builders import right_of_way, straight_line

from running_rights_of_way.domain import LegalStatus, RightOfWay, WayType
from running_rights_of_way.rights_of_way_loader import (
    GeoJsonRightOfWayLoader,
    MergedRightOfWayLoader,
)


def feature(parish: str, path_id: int, way_type: str, leg_stat: str, geometry: dict) -> dict:
    return {
        "type": "Feature",
        "properties": {
            "PARISH": parish,
            "PATHID": path_id,
            "TYPE": way_type,
            "UNIQUEID": "unreliable",
            "LEG_STAT": leg_stat,
        },
        "geometry": geometry,
    }


def line(*coords: tuple[float, float]) -> dict:
    return {"type": "LineString", "coordinates": [list(c) for c in coords]}


def multi_line(*lines: list[tuple[float, float]]) -> dict:
    return {"type": "MultiLineString", "coordinates": [[list(c) for c in coords] for coords in lines]}


FEATURES = [
    feature("Bradford North", 10, "Footpath", "non-definitive", line((-1.90, 53.80), (-1.91, 53.81))),
    feature("Bradford North", 10, "Footpath", "non-definitive", line((-1.92, 53.82), (-1.93, 53.83))),
    feature(
        "Bradford West",
        7,
        "Bridleway",
        "non-definitive",
        multi_line([(-1.94, 53.84), (-1.95, 53.85)], [(-1.96, 53.86), (-1.97, 53.87)]),
    ),
    feature("Bradford Southern", 1, "Footpath", "definitive", line((-1.98, 53.88), (-1.99, 53.89))),
]


def write_geojson(path: Path) -> Path:
    path.write_text(json.dumps({"type": "FeatureCollection", "features": FEATURES}))
    return path


def test_geojson_loader_standardises_names_to_rowmaps_format(tmp_path: Path):
    loader = GeoJsonRightOfWayLoader(write_geojson(tmp_path / "paths.geojson"))

    names = sorted(r.name for r in loader.get_rights_of_way())

    assert names == ["BA|Bradford North|10", "BA|Bradford Southern|1", "BA|Bradford West|7"]


def test_geojson_loader_groups_features_and_splits_multilines_into_lines(tmp_path: Path):
    loader = GeoJsonRightOfWayLoader(write_geojson(tmp_path / "paths.geojson"))

    paths = {r.name: r for r in loader.get_rights_of_way()}

    assert len(paths["BA|Bradford North|10"].lines) == 2
    assert len(paths["BA|Bradford West|7"].lines) == 2
    assert paths["BA|Bradford North|10"].lines[0][0].lat == 53.80
    assert paths["BA|Bradford North|10"].lines[0][0].lon == -1.90


def test_geojson_loader_maps_way_type_and_legal_status(tmp_path: Path):
    loader = GeoJsonRightOfWayLoader(write_geojson(tmp_path / "paths.geojson"))

    paths = {r.name: r for r in loader.get_rights_of_way()}

    assert paths["BA|Bradford West|7"].way_type == WayType.BRIDLEWAY
    assert paths["BA|Bradford West|7"].legal_status == LegalStatus.NON_DEFINITIVE
    assert paths["BA|Bradford Southern|1"].way_type == WayType.FOOTPATH
    assert paths["BA|Bradford Southern|1"].legal_status == LegalStatus.DEFINITIVE


class FixedRightOfWayLoader:
    def __init__(self, rights_of_way: list[RightOfWay]):
        self.rights_of_way = rights_of_way

    def get_rights_of_way(self) -> list[RightOfWay]:
        return self.rights_of_way


def test_merged_loader_keeps_primary_and_drops_secondary_duplicates():
    primary_path = right_of_way("BA|Town|1", straight_line(0, 100))
    duplicate = right_of_way("BA|Town|1", straight_line(0, 100, north_m=1))
    new_path = right_of_way("BA|Town|2", straight_line(0, 100))
    loader = MergedRightOfWayLoader(
        primary=FixedRightOfWayLoader([primary_path]),
        secondary=FixedRightOfWayLoader([duplicate, new_path]),
    )

    assert loader.get_rights_of_way() == [primary_path, new_path]


def test_merged_loader_keeps_same_name_with_different_way_type():
    footpath = right_of_way("BA|Town|1", straight_line(0, 100))
    bridleway = footpath.model_copy(update={"way_type": WayType.BRIDLEWAY})
    loader = MergedRightOfWayLoader(
        primary=FixedRightOfWayLoader([footpath]),
        secondary=FixedRightOfWayLoader([bridleway]),
    )

    assert loader.get_rights_of_way() == [footpath, bridleway]

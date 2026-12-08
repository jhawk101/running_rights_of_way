from pathlib import Path

import geopandas as gpd
import pandas as pd
import shapely
from shapely.geometry.base import BaseGeometry

from running_rights_of_way.domain import LegalStatus, RightOfWay, TrackPoint, WayType
from running_rights_of_way.ports import RightOfWayLoader

WAY_TYPE_BY_FILE_SUFFIX = {
    "fo": WayType.FOOTPATH,
    "br": WayType.BRIDLEWAY,
    "bo": WayType.BYWAY_OPEN_TO_ALL_TRAFFIC,
    "rb": WayType.RESTRICTED_BYWAY,
}
PART_SUFFIX = r"#\d+$"
ROWMAPS_AREA_PREFIX = "BA"
LEGAL_STATUS_BY_LEG_STAT = {
    "definitive": LegalStatus.DEFINITIVE,
    "non-definitive": LegalStatus.NON_DEFINITIVE,
}
WGS84 = 4326


class GpxRightOfWayLoader:
    def __init__(self, directory: Path):
        self.directory = directory

    def get_rights_of_way(self) -> list[RightOfWay]:
        tracks = pd.concat([self._read_tracks(path) for path in sorted(self.directory.glob("*.gpx"))])
        return _group_into_rights_of_way(tracks)

    @staticmethod
    def _read_tracks(path: Path) -> pd.DataFrame:
        tracks = gpd.read_file(path, layer="tracks")
        return pd.DataFrame(
            {
                "path_name": tracks["name"].str.replace(PART_SUFFIX, "", regex=True),
                "way_type": WAY_TYPE_BY_FILE_SUFFIX[path.stem[-2:]],
                "legal_status": LegalStatus.DEFINITIVE,
                "geometry": tracks.geometry,
            }
        )


class GeoJsonRightOfWayLoader:
    def __init__(self, path: Path):
        self.path = path

    def get_rights_of_way(self) -> list[RightOfWay]:
        features = gpd.read_file(self.path).to_crs(WGS84)
        paths = pd.DataFrame(
            {
                "path_name": f"{ROWMAPS_AREA_PREFIX}|" + features["PARISH"] + "|" + features["PATHID"].astype(str),
                "way_type": features["TYPE"].map(WayType),
                "legal_status": features["LEG_STAT"].map(LEGAL_STATUS_BY_LEG_STAT.__getitem__),
                "geometry": features.geometry,
            }
        )
        return _group_into_rights_of_way(paths)


class MergedRightOfWayLoader:
    def __init__(self, primary: RightOfWayLoader, secondary: RightOfWayLoader):
        self.primary = primary
        self.secondary = secondary

    def get_rights_of_way(self) -> list[RightOfWay]:
        primary = self.primary.get_rights_of_way()
        primary_keys = {(r.name, r.way_type) for r in primary}
        return primary + [r for r in self.secondary.get_rights_of_way() if (r.name, r.way_type) not in primary_keys]


def _group_into_rights_of_way(paths: pd.DataFrame) -> list[RightOfWay]:
    return [
        RightOfWay(
            name=name,
            way_type=way_type,
            legal_status=legal_status,
            lines=[line for geometry in parts for line in _lines(geometry)],
        )
        for (name, way_type, legal_status), parts in paths.groupby(["path_name", "way_type", "legal_status"])[
            "geometry"
        ]
    ]


def _lines(geometry: BaseGeometry) -> list[list[TrackPoint]]:
    return [[TrackPoint(lat=lat, lon=lon) for lon, lat in line.coords] for line in shapely.get_parts(geometry)]

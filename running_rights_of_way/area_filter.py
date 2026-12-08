import geopandas as gpd
from shapely.geometry import Point

from running_rights_of_way.domain import RightOfWay, SearchArea
from running_rights_of_way.geometry import BRITISH_NATIONAL_GRID, WGS84, to_multi_line


class BufferedAreaFilter:
    def within(self, rights_of_way: list[RightOfWay], area: SearchArea) -> list[RightOfWay]:
        paths = gpd.GeoSeries([to_multi_line(r) for r in rights_of_way], crs=WGS84).to_crs(BRITISH_NATIONAL_GRID)
        circle = (
            gpd.GeoSeries([Point(area.centre.lon, area.centre.lat)], crs=WGS84)
            .to_crs(BRITISH_NATIONAL_GRID)
            .buffer(area.radius_km * 1000)
            .item()
        )
        return [r for r, inside in zip(rights_of_way, paths.intersects(circle), strict=True) if inside]

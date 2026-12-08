from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel, Field


class TrackPoint(BaseModel):
    lat: float = Field(ge=-90, le=90)
    lon: float = Field(ge=-180, le=180)


class ActivitySummary(BaseModel):
    id: str
    name: str
    sport_type: str
    start_date: datetime
    has_gps: bool


class Activity(BaseModel):
    summary: ActivitySummary
    track: list[TrackPoint]


class WayType(StrEnum):
    FOOTPATH = "Footpath"
    BRIDLEWAY = "Bridleway"
    BYWAY_OPEN_TO_ALL_TRAFFIC = "Byway Open to All Traffic"
    RESTRICTED_BYWAY = "Restricted Byway"


class LegalStatus(StrEnum):
    DEFINITIVE = "Definitive"
    NON_DEFINITIVE = "Non-definitive"


class RightOfWay(BaseModel):
    name: str
    way_type: WayType
    legal_status: LegalStatus
    lines: list[list[TrackPoint]]


class OAuthToken(BaseModel):
    access_token: str
    refresh_token: str
    expires_at: datetime


class SearchArea(BaseModel):
    centre: TrackPoint
    radius_km: float = Field(gt=0)


class CoverageStatus(StrEnum):
    DONE = "Done"
    PARTIAL = "Partial"
    NOT_DONE = "Not done"
    INACCESSIBLE = "Inaccessible"


class PathCoverage(BaseModel):
    right_of_way: RightOfWay
    covered_fraction: float = Field(ge=0, le=1)
    status: CoverageStatus
    activity_ids: list[str]


class AreaCompletion(BaseModel):
    fraction: float = Field(ge=0, le=1)
    path_count: int = Field(ge=0)
    inaccessible_count: int = Field(ge=0)


class RadiusCompletion(BaseModel):
    radius_km: float = Field(gt=0)
    completion: AreaCompletion


class InaccessibleRightOfWay(BaseModel):
    name: str
    way_type: WayType
    reason: str

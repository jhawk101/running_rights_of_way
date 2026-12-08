from datetime import UTC, datetime

from running_rights_of_way.domain import (
    Activity,
    ActivitySummary,
    LegalStatus,
    RightOfWay,
    TrackPoint,
    WayType,
)

BASE_LAT = 53.80
BASE_LON = -1.90


def point(north_m: float, east_m: float) -> TrackPoint:
    return TrackPoint(lat=BASE_LAT + north_m / 111_320, lon=BASE_LON + east_m / 65_800)


def straight_line(start_east_m: float, end_east_m: float, north_m: float = 0.0, steps: int = 20) -> list[TrackPoint]:
    step = (end_east_m - start_east_m) / steps
    return [point(north_m, start_east_m + i * step) for i in range(steps + 1)]


def summary(activity_id: str, sport_type: str = "RUNNING", day: int = 1) -> ActivitySummary:
    return ActivitySummary(
        id=activity_id,
        name=f"activity {activity_id}",
        sport_type=sport_type,
        start_date=datetime(2026, 1, day, tzinfo=UTC),
        has_gps=True,
    )


def activity(activity_id: str, track: list[TrackPoint]) -> Activity:
    return Activity(summary=summary(activity_id), track=track)


def right_of_way(name: str, *lines: list[TrackPoint]) -> RightOfWay:
    return RightOfWay(name=name, way_type=WayType.FOOTPATH, legal_status=LegalStatus.DEFINITIVE, lines=list(lines))


class InMemoryActivityCache:
    def __init__(self, activities: list[Activity]):
        self.activities = {a.summary.id: a for a in activities}

    def save(self, activity: Activity) -> None:
        self.activities[activity.summary.id] = activity

    def get_activities(self) -> list[Activity]:
        return list(self.activities.values())

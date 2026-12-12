from datetime import datetime, time, timedelta, timezone
from functools import cached_property

import httpx
from loguru import logger
from pydantic import BaseModel, ConfigDict, Field, TypeAdapter
from pydantic.alias_generators import to_camel

from running_rights_of_way.domain import ActivitySummary, TrackPoint
from running_rights_of_way.errors import RateLimitExceeded
from running_rights_of_way.ports import AccessTokenProvider, ApiReader, SportCatalogue

API_BASE_URL = "https://www.polaraccesslink.com/v4/data"
MAX_LIST_WINDOW = timedelta(days=90)
LIST_OVERLAP = timedelta(days=1)
LOCAL_TIMESTAMP_FORMAT = "%Y-%m-%dT%H:%M:%S"


class PolarModel(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel)


class Reference(PolarModel):
    id: str


class WayPoint(PolarModel):
    latitude: float
    longitude: float


class Route(PolarModel):
    way_points: list[WayPoint] = Field(default_factory=list)


class Routes(PolarModel):
    route: Route | None = None


class Exercise(PolarModel):
    identifier: Reference
    sport: Reference
    start_time: datetime
    timezone_offset_minutes: int | None = None
    latitude: float | None = None
    routes: Routes | None = None

    def local_start(self, offset_minutes: int) -> datetime:
        return self.start_time.replace(tzinfo=timezone(timedelta(minutes=offset_minutes)))

    def track(self) -> list[TrackPoint]:
        if self.routes is None or self.routes.route is None:
            return []
        return [TrackPoint(lat=p.latitude, lon=p.longitude) for p in self.routes.route.way_points]


class TrainingSession(PolarModel):
    name: str = ""
    timezone_offset_minutes: int | None = None
    exercises: list[Exercise] = Field(default_factory=list)

    def offset_minutes(self, exercise: Exercise) -> int | None:
        if exercise.timezone_offset_minutes is not None:
            return exercise.timezone_offset_minutes
        return self.timezone_offset_minutes


class TrainingSessionList(PolarModel):
    training_sessions: list[TrainingSession] = Field(default_factory=list)


class SportId(PolarModel):
    id: int


class Sport(PolarModel):
    id: SportId
    name: str


SPORT_LIST = TypeAdapter(list[Sport])


class PolarHttpClient:
    def __init__(self, http: httpx.Client, token_provider: AccessTokenProvider):
        self.http = http
        self.token_provider = token_provider

    def get(self, path: str, params: dict[str, str]) -> str:
        response = self.http.get(
            f"{API_BASE_URL}{path}",
            params=params,
            headers={"Authorization": f"Bearer {self.token_provider.access_token()}", "Accept": "application/json"},
        )
        if response.status_code == httpx.codes.TOO_MANY_REQUESTS:
            raise RateLimitExceeded(response.text)
        response.raise_for_status()
        return response.text


class PolarSportCatalogue:
    def __init__(self, client: ApiReader):
        self.client = client

    def sport_name(self, sport_id: str) -> str:
        return self._names_by_id[sport_id]

    @cached_property
    def _names_by_id(self) -> dict[str, str]:
        sports = SPORT_LIST.validate_json(self.client.get("/sports/list", {}))
        return {str(sport.id.id): sport.name for sport in sports}


class PolarApiClient:
    def __init__(self, client: ApiReader, sports: SportCatalogue):
        self.client = client
        self.sports = sports

    def list_activity_summaries(self, after: datetime) -> list[ActivitySummary]:
        start = after - LIST_OVERLAP
        end = datetime.now(after.tzinfo) + LIST_OVERLAP
        summaries: list[ActivitySummary] = []
        while start < end:
            window_end = min(start + MAX_LIST_WINDOW, end)
            sessions = self._sessions({"from": _local(start), "to": _local(window_end)})
            summaries.extend(self._summaries(sessions))
            start = window_end
        return summaries

    def get_track(self, summary: ActivitySummary) -> list[TrackPoint]:
        day_start = datetime.combine(summary.start_date.date(), time())
        sessions = self._sessions(
            {"from": _local(day_start), "to": _local(day_start + timedelta(days=1)), "features": "routes"}
        )
        exercises = {e.identifier.id: e for s in sessions for e in s.exercises}
        return exercises[summary.id].track()

    def _sessions(self, params: dict[str, str]) -> list[TrainingSession]:
        return TrainingSessionList.model_validate_json(
            self.client.get("/training-sessions/list", params)
        ).training_sessions

    def _summaries(self, sessions: list[TrainingSession]) -> list[ActivitySummary]:
        summaries: list[ActivitySummary] = []
        for session in sessions:
            for exercise in session.exercises:
                offset_minutes = session.offset_minutes(exercise)
                if offset_minutes is None:
                    logger.warning(f"Skipping Polar exercise {exercise.identifier.id}: no timezone offset")
                    continue
                summaries.append(self._summary(session, exercise, offset_minutes))
        return summaries

    def _summary(self, session: TrainingSession, exercise: Exercise, offset_minutes: int) -> ActivitySummary:
        sport_name = self.sports.sport_name(exercise.sport.id)
        start = exercise.local_start(offset_minutes)
        return ActivitySummary(
            id=exercise.identifier.id,
            name=session.name or f"{sport_name} {start:%Y-%m-%d}",
            sport_type=sport_name,
            start_date=start,
            has_gps=exercise.latitude is not None,
        )


def _local(moment: datetime) -> str:
    return moment.strftime(LOCAL_TIMESTAMP_FORMAT)

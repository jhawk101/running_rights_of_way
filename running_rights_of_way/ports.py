from datetime import datetime
from typing import Protocol

from running_rights_of_way.domain import (
    Activity,
    ActivitySummary,
    AreaCompletion,
    DateRange,
    InaccessibleRightOfWay,
    OAuthToken,
    PathCoverage,
    RightOfWay,
    SearchArea,
    TrackPoint,
    TrigPoint,
)


class TokenStore(Protocol):
    def load(self) -> OAuthToken: ...

    def save(self, token: OAuthToken) -> None: ...


class TokenRefresher(Protocol):
    def refresh(self, token: OAuthToken) -> OAuthToken: ...


class AccessTokenProvider(Protocol):
    def access_token(self) -> str: ...


class ActivitySource(Protocol):
    def list_activity_summaries(self, after: datetime) -> list[ActivitySummary]: ...

    def get_track(self, summary: ActivitySummary) -> list[TrackPoint]: ...


class ActivityLoader(Protocol):
    def get_activities(self) -> list[Activity]: ...


class ActivityCache(ActivityLoader, Protocol):
    def save(self, activity: Activity) -> None: ...


class ApiReader(Protocol):
    def get(self, path: str, params: dict[str, str]) -> str: ...


class SportCatalogue(Protocol):
    def sport_name(self, sport_id: str) -> str: ...


class RightOfWayLoader(Protocol):
    def get_rights_of_way(self) -> list[RightOfWay]: ...


class InaccessibleRightOfWayLoader(Protocol):
    def get_inaccessible(self) -> list[InaccessibleRightOfWay]: ...


class CoverageCalculator(Protocol):
    def calculate(self, rights_of_way: list[RightOfWay], activities: list[Activity]) -> list[PathCoverage]: ...


class CoverageProvider(Protocol):
    def coverage(self, area: SearchArea) -> list[PathCoverage]: ...


class CompletionScorer(Protocol):
    def score(self, coverages: list[PathCoverage]) -> AreaCompletion: ...


class AreaFilter(Protocol):
    def within(self, rights_of_way: list[RightOfWay], area: SearchArea) -> list[RightOfWay]: ...


class Authenticator(Protocol):
    def authorise_url(self) -> str: ...

    def exchange_code(self, code: str) -> OAuthToken: ...


class ActivitySyncer(Protocol):
    def sync(self) -> list[ActivitySummary]: ...


class VisitDetector(Protocol):
    def visited(self, activity: Activity, trig_point: TrigPoint) -> bool: ...


class TrigVisitProvider(Protocol):
    def visits(self, trig_point: TrigPoint, date_range: DateRange) -> list[Activity]: ...

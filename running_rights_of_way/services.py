from collections import Counter
from datetime import date, timedelta

from running_rights_of_way.domain import (
    Activity,
    Aggregation,
    CoverageStatus,
    CumulativeVisits,
    DateRange,
    PathCoverage,
    PeriodVisits,
    RadiusCompletion,
    RightOfWay,
    SearchArea,
    TrackPoint,
    TrigPoint,
    WayType,
)
from running_rights_of_way.errors import UnknownRightOfWay
from running_rights_of_way.ports import (
    ActivityLoader,
    AreaFilter,
    Authenticator,
    CompletionScorer,
    CoverageCalculator,
    CoverageProvider,
    InaccessibleRightOfWayLoader,
    RightOfWayLoader,
    TokenStore,
    VisitDetector,
)


class RightOfWayCoverageService:
    def __init__(
        self,
        rights_of_way_loader: RightOfWayLoader,
        activity_loader: ActivityLoader,
        area_filter: AreaFilter,
        calculator: CoverageCalculator,
        inaccessible_loader: InaccessibleRightOfWayLoader,
    ):
        self.rights_of_way_loader = rights_of_way_loader
        self.activity_loader = activity_loader
        self.area_filter = area_filter
        self.calculator = calculator
        self.inaccessible_loader = inaccessible_loader

    def coverage(self, area: SearchArea) -> list[PathCoverage]:
        rights_of_way = self.rights_of_way_loader.get_rights_of_way()
        inaccessible = self._inaccessible_keys(rights_of_way)
        nearby = self.area_filter.within(rights_of_way, area)
        coverages = self.calculator.calculate(nearby, self.activity_loader.get_activities())
        return [
            c.model_copy(update={"status": CoverageStatus.INACCESSIBLE}) if _key(c.right_of_way) in inaccessible else c
            for c in coverages
        ]

    def _inaccessible_keys(self, rights_of_way: list[RightOfWay]) -> set[tuple[str, WayType]]:
        listed = {(i.name, i.way_type) for i in self.inaccessible_loader.get_inaccessible()}
        unknown = listed - {_key(r) for r in rights_of_way}
        if unknown:
            raise UnknownRightOfWay(f"Inaccessible rights of way not found: {sorted(unknown)}")
        return listed


class CompletionByRadiusService:
    def __init__(self, coverage: CoverageProvider, area_filter: AreaFilter, scorer: CompletionScorer):
        self.coverage = coverage
        self.area_filter = area_filter
        self.scorer = scorer

    def completion_by_radius(self, centre: TrackPoint, radii_km: list[float]) -> list[RadiusCompletion]:
        widest = self.coverage.coverage(SearchArea(centre=centre, radius_km=max(radii_km)))
        return [
            RadiusCompletion(radius_km=radius_km, completion=self.scorer.score(self._within(widest, centre, radius_km)))
            for radius_km in radii_km
        ]

    def _within(self, coverages: list[PathCoverage], centre: TrackPoint, radius_km: float) -> list[PathCoverage]:
        area = SearchArea(centre=centre, radius_km=radius_km)
        kept = {_key(r) for r in self.area_filter.within([c.right_of_way for c in coverages], area)}
        return [c for c in coverages if _key(c.right_of_way) in kept]


def _key(right_of_way: RightOfWay) -> tuple[str, WayType]:
    return right_of_way.name, right_of_way.way_type


class AuthorisationService:
    def __init__(self, authenticator: Authenticator, token_store: TokenStore):
        self.authenticator = authenticator
        self.token_store = token_store

    def authorise_url(self) -> str:
        return self.authenticator.authorise_url()

    def complete(self, code: str) -> None:
        self.token_store.save(self.authenticator.exchange_code(code))


class TrigVisitService:
    def __init__(self, activity_loader: ActivityLoader, detector: VisitDetector, sport_types: frozenset[str]):
        self.activity_loader = activity_loader
        self.detector = detector
        self.sport_types = sport_types

    def visits(self, trig_point: TrigPoint, date_range: DateRange) -> list[Activity]:
        candidates = [
            a
            for a in self.activity_loader.get_activities()
            if a.summary.sport_type in self.sport_types and date_range.contains(a.summary.start_date.date())
        ]
        visiting = [a for a in candidates if self.detector.visited(a, trig_point)]
        return sorted(visiting, key=lambda a: a.summary.start_date)


class VisitTimelineService:
    def by_period(self, visits: list[Activity], date_range: DateRange, aggregation: Aggregation) -> list[PeriodVisits]:
        counts = Counter(_period_start(day, aggregation) for day in _visit_days(visits) if date_range.contains(day))
        periods: list[PeriodVisits] = []
        start = _period_start(date_range.start, aggregation)
        while start <= date_range.end:
            end = _next_period_start(start, aggregation)
            periods.append(PeriodVisits(period_start=start, period_end=end, visits=counts[start]))
            start = end
        return periods

    def cumulative_by_year(self, visits: list[Activity], first_year: int, until: date) -> list[CumulativeVisits]:
        counts = Counter(_visit_days(visits))
        return [point for year in range(first_year, until.year + 1) for point in _year_to_date(year, until, counts)]


def _visit_days(visits: list[Activity]) -> list[date]:
    return [a.summary.start_date.date() for a in visits]


def _year_to_date(year: int, until: date, counts: Counter[date]) -> list[CumulativeVisits]:
    last_day = min(date(year, 12, 31), until)
    points: list[CumulativeVisits] = []
    visits_to_date = 0
    for offset in range((last_day - date(year, 1, 1)).days + 1):
        day = date(year, 1, 1) + timedelta(days=offset)
        visits_to_date += counts[day]
        points.append(CumulativeVisits(day=day, year=year, day_of_year=offset + 1, visits_to_date=visits_to_date))
    return points


def _period_start(day: date, aggregation: Aggregation) -> date:
    match aggregation:
        case Aggregation.WEEK:
            return day - timedelta(days=day.weekday())
        case Aggregation.MONTH:
            return day.replace(day=1)
        case Aggregation.QUARTER:
            return date(day.year, (day.month - 1) // 3 * 3 + 1, 1)
        case Aggregation.YEAR:
            return date(day.year, 1, 1)


def _next_period_start(start: date, aggregation: Aggregation) -> date:
    match aggregation:
        case Aggregation.WEEK:
            return start + timedelta(days=7)
        case Aggregation.MONTH:
            return _add_months(start, 1)
        case Aggregation.QUARTER:
            return _add_months(start, 3)
        case Aggregation.YEAR:
            return date(start.year + 1, 1, 1)


def _add_months(first_of_month: date, months: int) -> date:
    month_index = first_of_month.month - 1 + months
    return date(first_of_month.year + month_index // 12, month_index % 12 + 1, 1)

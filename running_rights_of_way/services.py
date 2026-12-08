from running_rights_of_way.domain import (
    CoverageStatus,
    PathCoverage,
    RadiusCompletion,
    RightOfWay,
    SearchArea,
    TrackPoint,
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

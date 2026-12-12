import httpx

from running_rights_of_way.activity_syncer import CachedActivitySyncer
from running_rights_of_way.area_filter import BufferedAreaFilter
from running_rights_of_way.auth import JsonTokenStore, RefreshingTokenProvider
from running_rights_of_way.cache import JsonActivityCache
from running_rights_of_way.completion import StatusWeightedCompletionScorer
from running_rights_of_way.coverage import SegmentProximityCoverageCalculator
from running_rights_of_way.inaccessible_loader import TomlInaccessibleRightOfWayLoader
from running_rights_of_way.polar_api import PolarApiClient, PolarHttpClient, PolarSportCatalogue
from running_rights_of_way.polar_auth import PolarAuthenticator
from running_rights_of_way.ports import ActivitySyncer, CompletionScorer, TrigVisitProvider
from running_rights_of_way.rights_of_way_loader import (
    GeoJsonRightOfWayLoader,
    GpxRightOfWayLoader,
    MergedRightOfWayLoader,
)
from running_rights_of_way.services import (
    AuthorisationService,
    CompletionByRadiusService,
    RightOfWayCoverageService,
    TrigVisitService,
    VisitTimelineService,
)
from running_rights_of_way.settings import AppSettings
from running_rights_of_way.visit_detector import ProximityVisitDetector

HTTP_TIMEOUT_SECONDS = 30.0


class AppState:
    def __init__(
        self,
        authorisation: AuthorisationService,
        activity_syncer: ActivitySyncer,
        coverage: RightOfWayCoverageService,
        completion: CompletionScorer,
        completion_by_radius: CompletionByRadiusService,
        trig_visits: TrigVisitProvider,
        visit_timeline: VisitTimelineService,
    ):
        self.authorisation = authorisation
        self.activity_syncer = activity_syncer
        self.coverage = coverage
        self.completion = completion
        self.completion_by_radius = completion_by_radius
        self.trig_visits = trig_visits
        self.visit_timeline = visit_timeline


def build_app(settings: AppSettings) -> AppState:
    http = httpx.Client(timeout=HTTP_TIMEOUT_SECONDS)
    token_store = JsonTokenStore(settings.polar_token_path)
    authenticator = PolarAuthenticator(settings.polar_client_id, settings.polar_client_secret, http)
    polar = PolarHttpClient(http, RefreshingTokenProvider(token_store, authenticator))
    activity_cache = JsonActivityCache(settings.activity_cache_dir)
    activity_syncer = CachedActivitySyncer(
        source=PolarApiClient(polar, PolarSportCatalogue(polar)),
        cache=activity_cache,
        sport_types=settings.polar_sport_names,
        earliest=settings.activity_history_start,
    )
    area_filter = BufferedAreaFilter()
    completion = StatusWeightedCompletionScorer(settings.partial_completion_weight)
    coverage = RightOfWayCoverageService(
        rights_of_way_loader=MergedRightOfWayLoader(
            primary=GpxRightOfWayLoader(settings.rights_of_way_dir),
            secondary=GeoJsonRightOfWayLoader(settings.bradford_public_paths_path),
        ),
        activity_loader=activity_cache,
        area_filter=area_filter,
        calculator=SegmentProximityCoverageCalculator(
            max_distance_m=settings.coverage_max_distance_m,
            done_threshold=settings.done_threshold,
            partial_threshold=settings.partial_threshold,
        ),
        inaccessible_loader=TomlInaccessibleRightOfWayLoader(settings.inaccessible_rights_of_way_path),
    )
    trig_visits = TrigVisitService(
        activity_loader=activity_cache,
        detector=ProximityVisitDetector(settings.trig_visit_radius_m),
        sport_types=settings.running_sport_names,
    )
    return AppState(
        authorisation=AuthorisationService(authenticator, token_store),
        activity_syncer=activity_syncer,
        coverage=coverage,
        completion=completion,
        completion_by_radius=CompletionByRadiusService(coverage, area_filter, completion),
        trig_visits=trig_visits,
        visit_timeline=VisitTimelineService(),
    )

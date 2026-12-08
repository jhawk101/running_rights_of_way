from datetime import UTC, datetime
from pathlib import Path

import pytest
from builders import activity, point, right_of_way, straight_line

from running_rights_of_way.area_filter import BufferedAreaFilter
from running_rights_of_way.completion import StatusWeightedCompletionScorer
from running_rights_of_way.domain import (
    Activity,
    CoverageStatus,
    InaccessibleRightOfWay,
    LegalStatus,
    OAuthToken,
    PathCoverage,
    RightOfWay,
    SearchArea,
    WayType,
)
from running_rights_of_way.errors import UnknownRightOfWay
from running_rights_of_way.inaccessible_loader import TomlInaccessibleRightOfWayLoader
from running_rights_of_way.rights_of_way_loader import GpxRightOfWayLoader
from running_rights_of_way.services import (
    AuthorisationService,
    CompletionByRadiusService,
    RightOfWayCoverageService,
)

NEAR = right_of_way("near", straight_line(0, 100))
FAR = right_of_way("far", straight_line(0, 100, north_m=5000))
PART_INSIDE = right_of_way("part inside", straight_line(900, 1500))


class FakeRightOfWayLoader:
    def get_rights_of_way(self) -> list[RightOfWay]:
        return [NEAR, FAR, PART_INSIDE]


class FakeActivityLoader:
    def get_activities(self) -> list[Activity]:
        return [activity("1", straight_line(0, 100))]


class KeepNamedFilter:
    def within(self, rights_of_way: list[RightOfWay], area: SearchArea) -> list[RightOfWay]:
        return [r for r in rights_of_way if r.name == "near"]


class RecordingCalculator:
    def calculate(self, rights_of_way: list[RightOfWay], activities: list[Activity]) -> list[PathCoverage]:
        return [
            PathCoverage(
                right_of_way=r,
                covered_fraction=1.0,
                status=CoverageStatus.DONE,
                activity_ids=[a.summary.id for a in activities],
            )
            for r in rights_of_way
        ]


class FakeInaccessibleLoader:
    def __init__(self, inaccessible: list[InaccessibleRightOfWay]):
        self.inaccessible = inaccessible

    def get_inaccessible(self) -> list[InaccessibleRightOfWay]:
        return self.inaccessible


def coverage_service(inaccessible: list[InaccessibleRightOfWay]) -> RightOfWayCoverageService:
    return RightOfWayCoverageService(
        FakeRightOfWayLoader(),
        FakeActivityLoader(),
        KeepNamedFilter(),
        RecordingCalculator(),
        FakeInaccessibleLoader(inaccessible),
    )


def test_coverage_service_filters_to_area_then_calculates_against_activities():
    coverages = coverage_service([]).coverage(SearchArea(centre=point(0, 0), radius_km=1))

    assert [(c.right_of_way.name, c.activity_ids, c.status) for c in coverages] == [
        ("near", ["1"], CoverageStatus.DONE)
    ]


def test_coverage_service_marks_listed_paths_inaccessible():
    blocked = InaccessibleRightOfWay(name="near", way_type=WayType.FOOTPATH, reason="locked gate")

    [coverage] = coverage_service([blocked]).coverage(SearchArea(centre=point(0, 0), radius_km=1))

    assert coverage.status == CoverageStatus.INACCESSIBLE


def test_coverage_service_matches_inaccessible_paths_on_way_type_too():
    other_type = InaccessibleRightOfWay(name="near", way_type=WayType.BRIDLEWAY, reason="wrong type")

    with pytest.raises(UnknownRightOfWay):
        coverage_service([other_type]).coverage(SearchArea(centre=point(0, 0), radius_km=1))


def test_coverage_service_rejects_unknown_inaccessible_paths():
    typo = InaccessibleRightOfWay(name="nera", way_type=WayType.FOOTPATH, reason="typo")

    with pytest.raises(UnknownRightOfWay):
        coverage_service([typo]).coverage(SearchArea(centre=point(0, 0), radius_km=1))


def test_area_filter_keeps_whole_paths_that_reach_inside_the_circle():
    kept = BufferedAreaFilter().within([NEAR, FAR, PART_INSIDE], SearchArea(centre=point(0, 0), radius_km=1))

    assert kept == [NEAR, PART_INSIDE]


class FakeAuthenticator:
    def authorise_url(self) -> str:
        return "https://example.test/authorise"

    def exchange_code(self, code: str) -> OAuthToken:
        return OAuthToken(access_token=f"access-{code}", refresh_token="refresh", expires_at=datetime.now(UTC))


class InMemoryTokenStore:
    def __init__(self):
        self.token: list[OAuthToken] = []

    def load(self) -> OAuthToken:
        return self.token[-1]

    def save(self, token: OAuthToken) -> None:
        self.token.append(token)


def test_authorisation_service_saves_the_exchanged_token():
    store = InMemoryTokenStore()

    AuthorisationService(FakeAuthenticator(), store).complete("abc")

    assert store.load().access_token == "access-abc"


GPX_TRACKS = """<?xml version="1.0" encoding="UTF-8"?>
<gpx version="1.0" xmlns="http://www.topografix.com/GPX/1/0">
  <trk><name>BA|Town|1#1</name><trkseg>
    <trkpt lat="53.80" lon="-1.90"/><trkpt lat="53.81" lon="-1.91"/>
  </trkseg></trk>
  <trk><name>BA|Town|1#2</name><trkseg>
    <trkpt lat="53.82" lon="-1.92"/><trkpt lat="53.83" lon="-1.93"/>
  </trkseg></trk>
  <trk><name>BA|Town|2</name><trkseg>
    <trkpt lat="53.84" lon="-1.94"/><trkpt lat="53.85" lon="-1.95"/>
  </trkseg></trk>
</gpx>"""


def test_gpx_loader_merges_numbered_parts_and_types_by_file_suffix(tmp_path: Path):
    (tmp_path / "rowmapsBAbr.gpx").write_text(GPX_TRACKS)

    paths = {r.name: r for r in GpxRightOfWayLoader(tmp_path).get_rights_of_way()}

    assert sorted(paths) == ["BA|Town|1", "BA|Town|2"]
    assert len(paths["BA|Town|1"].lines) == 2
    assert paths["BA|Town|1"].lines[1][0].lat == 53.82
    assert {r.way_type for r in paths.values()} == {WayType.BRIDLEWAY}
    assert {r.legal_status for r in paths.values()} == {LegalStatus.DEFINITIVE}


def test_toml_loader_reads_inaccessible_entries(tmp_path: Path):
    config = tmp_path / "inaccessible.toml"
    config.write_text('inaccessible = [\n  { name = "BA|Town|1", way_type = "Bridleway", reason = "Flooded" },\n]\n')

    assert TomlInaccessibleRightOfWayLoader(config).get_inaccessible() == [
        InaccessibleRightOfWay(name="BA|Town|1", way_type=WayType.BRIDLEWAY, reason="Flooded")
    ]


def test_committed_inaccessible_config_parses():
    config = Path(__file__).parents[1] / "config" / "inaccessible_rights_of_way.toml"

    assert isinstance(TomlInaccessibleRightOfWayLoader(config).get_inaccessible(), list)


class FixedCoverage:
    def __init__(self, coverages: list[PathCoverage]):
        self.coverages = coverages
        self.areas: list[SearchArea] = []

    def coverage(self, area: SearchArea) -> list[PathCoverage]:
        self.areas.append(area)
        return self.coverages


def path_coverage(right_of_way: RightOfWay, status: CoverageStatus) -> PathCoverage:
    return PathCoverage(right_of_way=right_of_way, covered_fraction=0.0, status=status, activity_ids=[])


def test_completion_by_radius_calculates_coverage_once_at_the_widest_radius():
    provider = FixedCoverage([path_coverage(NEAR, CoverageStatus.DONE)])

    CompletionByRadiusService(provider, BufferedAreaFilter(), StatusWeightedCompletionScorer(0.5)).completion_by_radius(
        point(0, 0), [1.0, 3.0, 2.0]
    )

    assert provider.areas == [SearchArea(centre=point(0, 0), radius_km=3.0)]


def test_completion_by_radius_scores_only_the_paths_inside_each_radius():
    provider = FixedCoverage([path_coverage(NEAR, CoverageStatus.DONE), path_coverage(FAR, CoverageStatus.NOT_DONE)])
    service = CompletionByRadiusService(provider, BufferedAreaFilter(), StatusWeightedCompletionScorer(0.5))

    results = service.completion_by_radius(point(0, 0), [1.0, 6.0])

    assert [(r.radius_km, r.completion.path_count, r.completion.fraction) for r in results] == [
        (1.0, 1, 1.0),
        (6.0, 2, 0.5),
    ]

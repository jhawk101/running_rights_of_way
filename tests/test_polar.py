import base64
from datetime import UTC, datetime, timedelta, timezone
from urllib.parse import parse_qs, urlparse

import httpx
import pytest
from builders import summary
from pydantic import SecretStr

from running_rights_of_way.domain import OAuthToken, TrackPoint
from running_rights_of_way.errors import RateLimitExceeded
from running_rights_of_way.polar_api import PolarApiClient, PolarHttpClient, PolarSportCatalogue
from running_rights_of_way.polar_auth import PolarAuthenticator

BST = timezone(timedelta(minutes=60))


class StaticTokenProvider:
    def access_token(self) -> str:
        return "token"


class StaticSportCatalogue:
    def sport_name(self, sport_id: str) -> str:
        return {"1": "RUNNING", "2": "CYCLING"}[sport_id]


def exercise(
    exercise_id: str,
    sport_id: str = "1",
    with_gps: bool = True,
    routes: dict | None = None,
    offset_minutes: int | None = 60,
) -> dict:
    body = {
        "identifier": {"id": exercise_id},
        "sport": {"id": sport_id},
        "startTime": "2026-06-01T07:30:00.000",
    }
    if offset_minutes is not None:
        body["timezoneOffsetMinutes"] = offset_minutes
    if with_gps:
        body |= {"latitude": 53.8, "longitude": -1.9}
    if routes:
        body["routes"] = routes
    return body


def polar_http(handler) -> PolarHttpClient:
    return PolarHttpClient(httpx.Client(transport=httpx.MockTransport(handler)), StaticTokenProvider())


def api_client(handler) -> PolarApiClient:
    return PolarApiClient(polar_http(handler), StaticSportCatalogue())


def test_list_splits_sessions_into_one_summary_per_exercise():
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.headers["Authorization"] == "Bearer token"
        assert "features" not in request.url.params
        session = {"name": "", "exercises": [exercise("a"), exercise("b", sport_id="2", with_gps=False)]}
        return httpx.Response(200, json={"trainingSessions": [session]})

    after = datetime.now(UTC) - timedelta(days=10)
    [run, ride] = api_client(handler).list_activity_summaries(after)

    assert (run.id, run.sport_type, run.has_gps) == ("a", "RUNNING", True)
    assert (ride.id, ride.sport_type, ride.has_gps) == ("b", "CYCLING", False)
    assert run.name == "RUNNING 2026-06-01"
    assert run.start_date == datetime(2026, 6, 1, 7, 30, tzinfo=BST)


def test_list_keeps_a_named_session_name():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"trainingSessions": [{"name": "Parkrun", "exercises": [exercise("a")]}]})

    [run] = api_client(handler).list_activity_summaries(datetime.now(UTC) - timedelta(days=1))

    assert run.name == "Parkrun"


def test_list_uses_the_session_offset_when_the_exercise_has_none():
    """An exercise without its own offset takes the session's, so its local start is still correct."""

    def handler(request: httpx.Request) -> httpx.Response:
        session = {"name": "", "timezoneOffsetMinutes": 120, "exercises": [exercise("a", offset_minutes=None)]}
        return httpx.Response(200, json={"trainingSessions": [session]})

    [run] = api_client(handler).list_activity_summaries(datetime.now(UTC) - timedelta(days=1))

    assert run.start_date == datetime(2026, 6, 1, 7, 30, tzinfo=timezone(timedelta(minutes=120)))


def test_list_skips_exercises_with_no_offset_anywhere():
    """An exercise whose local time cannot be placed is dropped rather than failing the whole sync."""

    def handler(request: httpx.Request) -> httpx.Response:
        session = {"name": "", "exercises": [exercise("a", offset_minutes=None), exercise("b")]}
        return httpx.Response(200, json={"trainingSessions": [session]})

    summaries = api_client(handler).list_activity_summaries(datetime.now(UTC) - timedelta(days=1))

    assert [s.id for s in summaries] == ["b"]


def test_list_walks_90_day_windows_in_local_timestamps():
    windows: list[tuple[str, str]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        windows.append((request.url.params["from"], request.url.params["to"]))
        return httpx.Response(200, json={})

    after = datetime.now(UTC) - timedelta(days=200)
    assert api_client(handler).list_activity_summaries(after) == []

    assert len(windows) == 3
    assert windows[0][0] == (after - timedelta(days=1)).strftime("%Y-%m-%dT%H:%M:%S")
    assert all(previous[1] == following[0] for previous, following in zip(windows, windows[1:], strict=False))


def test_get_track_fetches_the_local_day_with_routes_and_picks_the_exercise():
    requests: list[httpx.Request] = []
    routes = {
        "route": {
            "startTime": "2026-06-01T07:30:00",
            "wayPoints": [
                {"latitude": 53.8, "longitude": -1.9, "altitude": 100.0, "elapsedMillis": 0},
                {"latitude": 53.81, "longitude": -1.91, "altitude": 101.0, "elapsedMillis": 1000},
            ],
        }
    }

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        session = {"exercises": [exercise("other", routes=None), exercise("a", routes=routes)]}
        return httpx.Response(200, json={"trainingSessions": [session]})

    wanted = summary("a").model_copy(update={"start_date": datetime(2026, 6, 1, 0, 30, tzinfo=BST)})
    track = api_client(handler).get_track(wanted)

    assert track == [TrackPoint(lat=53.8, lon=-1.9), TrackPoint(lat=53.81, lon=-1.91)]
    assert dict(requests[0].url.params) == {
        "from": "2026-06-01T00:00:00",
        "to": "2026-06-02T00:00:00",
        "features": "routes",
    }


def test_get_track_is_empty_when_routes_has_no_route():
    def handler(request: httpx.Request) -> httpx.Response:
        session = {"exercises": [exercise("a") | {"routes": {}}]}
        return httpx.Response(200, json={"trainingSessions": [session]})

    assert api_client(handler).get_track(summary("a")) == []


def test_api_raises_rate_limit_on_429():
    with pytest.raises(RateLimitExceeded):
        api_client(lambda request: httpx.Response(429, text="Too Many Requests")).get_track(summary("a"))


def test_sport_catalogue_maps_nested_ids_and_fetches_once():
    calls: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request.url.path)
        return httpx.Response(200, json=[{"id": {"id": 1}, "name": "RUNNING"}])

    catalogue = PolarSportCatalogue(polar_http(handler))

    assert catalogue.sport_name("1") == "RUNNING"
    assert catalogue.sport_name("1") == "RUNNING"
    assert calls == ["/v4/data/sports/list"]


def token_transport(requests: list[httpx.Request]) -> httpx.MockTransport:
    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(200, json={"access_token": "new", "refresh_token": "refresh-2", "expires_in": 43199})

    return httpx.MockTransport(handler)


def authenticator(requests: list[httpx.Request]) -> PolarAuthenticator:
    return PolarAuthenticator("client", SecretStr("secret"), httpx.Client(transport=token_transport(requests)))


def test_authenticator_exchanges_code_with_basic_auth_and_computes_expiry():
    requests: list[httpx.Request] = []
    before = datetime.now(UTC)

    token = authenticator(requests).exchange_code("abc")

    form = parse_qs(requests[0].content.decode())
    assert requests[0].headers["Authorization"] == "Basic " + base64.b64encode(b"client:secret").decode()
    assert form == {"grant_type": ["authorization_code"], "code": ["abc"], "redirect_uri": ["http://localhost"]}
    assert token.refresh_token == "refresh-2"
    assert before + timedelta(seconds=43199) <= token.expires_at <= datetime.now(UTC) + timedelta(seconds=43199)


def test_authenticator_refreshes_with_the_stored_refresh_token():
    requests: list[httpx.Request] = []
    stored = OAuthToken(access_token="old", refresh_token="refresh-1", expires_at=datetime.now(UTC))

    assert authenticator(requests).refresh(stored).access_token == "new"
    assert parse_qs(requests[0].content.decode()) == {
        "grant_type": ["refresh_token"],
        "refresh_token": ["refresh-1"],
    }


def test_authorise_url_requests_the_needed_scopes():
    query = parse_qs(urlparse(authenticator([]).authorise_url()).query)

    assert query["scope"] == ["training_sessions:read sports:read"]
    assert query["client_id"] == ["client"]
    assert query["redirect_uri"] == ["http://localhost"]

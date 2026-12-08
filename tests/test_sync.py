from datetime import UTC, datetime, timedelta

import pytest
from builders import InMemoryActivityCache, activity, point, summary

from running_rights_of_way.activity_syncer import CachedActivitySyncer
from running_rights_of_way.auth import RefreshingTokenProvider
from running_rights_of_way.domain import ActivitySummary, OAuthToken, TrackPoint
from running_rights_of_way.errors import RateLimitExceeded

EARLIEST = datetime(2010, 1, 1, tzinfo=UTC)


class FakeActivitySource:
    def __init__(self, summaries: list[ActivitySummary], rate_limited_ids: set[str]):
        self.summaries = summaries
        self.rate_limited_ids = rate_limited_ids
        self.listed_after: list[datetime] = []
        self.fetched_ids: list[str] = []

    def list_activity_summaries(self, after: datetime) -> list[ActivitySummary]:
        self.listed_after.append(after)
        return [s for s in self.summaries if s.start_date >= after]

    def get_track(self, summary: ActivitySummary) -> list[TrackPoint]:
        if summary.id in self.rate_limited_ids:
            raise RateLimitExceeded("limit")
        self.fetched_ids.append(summary.id)
        return [point(0, 0), point(0, 10)]


def syncer(source: FakeActivitySource, cache: InMemoryActivityCache) -> CachedActivitySyncer:
    return CachedActivitySyncer(source, cache, frozenset({"RUNNING"}), EARLIEST)


def test_sync_fetches_wanted_activities_oldest_first():
    summaries = [
        summary("3", day=3),
        summary("1", day=1),
        summary("2", sport_type="CYCLING", day=2),
        summary("4", day=4).model_copy(update={"has_gps": False}),
    ]
    source = FakeActivitySource(summaries, rate_limited_ids=set())

    synced = syncer(source, InMemoryActivityCache([])).sync()

    assert [s.id for s in synced] == ["1", "3"]
    assert source.fetched_ids == ["1", "3"]


def test_sync_keeps_progress_on_rate_limit_and_resumes_without_refetching():
    source = FakeActivitySource([summary("1", day=1), summary("2", day=2)], rate_limited_ids={"2"})
    cache = InMemoryActivityCache([])

    with pytest.raises(RateLimitExceeded):
        syncer(source, cache).sync()
    assert [a.summary.id for a in cache.get_activities()] == ["1"]

    source.rate_limited_ids.clear()
    assert [s.id for s in syncer(source, cache).sync()] == ["2"]
    assert source.fetched_ids == ["1", "2"]
    assert source.listed_after[-1] == summary("1", day=1).start_date


def test_sync_lists_from_newest_cached_activity():
    source = FakeActivitySource([], rate_limited_ids=set())
    cached = activity("9", [point(0, 0)]).model_copy(update={"summary": summary("9", day=5)})

    syncer(source, InMemoryActivityCache([cached])).sync()

    assert source.listed_after == [summary("9", day=5).start_date]


def test_sync_lists_from_earliest_when_cache_is_empty():
    source = FakeActivitySource([], rate_limited_ids=set())

    syncer(source, InMemoryActivityCache([])).sync()

    assert source.listed_after == [EARLIEST]


class InMemoryTokenStore:
    def __init__(self, token: OAuthToken):
        self.token = token

    def load(self) -> OAuthToken:
        return self.token

    def save(self, token: OAuthToken) -> None:
        self.token = token


class FakeRefresher:
    def __init__(self):
        self.refreshed: list[OAuthToken] = []

    def refresh(self, token: OAuthToken) -> OAuthToken:
        self.refreshed.append(token)
        return OAuthToken(
            access_token="new", refresh_token="refresh-2", expires_at=datetime.now(UTC) + timedelta(hours=12)
        )


def token(expires_in: timedelta) -> OAuthToken:
    return OAuthToken(access_token="old", refresh_token="refresh-1", expires_at=datetime.now(UTC) + expires_in)


def test_token_provider_refreshes_and_saves_an_expiring_token():
    store = InMemoryTokenStore(token(timedelta(minutes=1)))
    refresher = FakeRefresher()

    assert RefreshingTokenProvider(store, refresher).access_token() == "new"
    assert store.token.refresh_token == "refresh-2"
    assert refresher.refreshed[0].refresh_token == "refresh-1"


def test_token_provider_reuses_a_valid_token():
    store = InMemoryTokenStore(token(timedelta(hours=1)))
    refresher = FakeRefresher()

    assert RefreshingTokenProvider(store, refresher).access_token() == "old"
    assert refresher.refreshed == []

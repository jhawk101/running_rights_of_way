from datetime import datetime

from loguru import logger

from running_rights_of_way.domain import Activity, ActivitySummary
from running_rights_of_way.ports import ActivityCache, ActivitySource


class CachedActivitySyncer:
    def __init__(self, source: ActivitySource, cache: ActivityCache, sport_types: frozenset[str], earliest: datetime):
        self.source = source
        self.cache = cache
        self.sport_types = sport_types
        self.earliest = earliest

    def sync(self) -> list[ActivitySummary]:
        cached = [activity.summary for activity in self.cache.get_activities()]
        listed = self.source.list_activity_summaries(after=self._latest_start(cached))
        wanted = self._wanted(listed, cached_ids={summary.id for summary in cached})
        logger.info(f"{len(wanted)} new activities to fetch")
        for position, summary in enumerate(wanted, start=1):
            self.cache.save(Activity(summary=summary, track=self.source.get_track(summary)))
            logger.info(f"[{position}/{len(wanted)}] cached {summary.start_date:%Y-%m-%d} {summary.name}")
        return wanted

    def _latest_start(self, cached: list[ActivitySummary]) -> datetime:
        return max((summary.start_date for summary in cached), default=self.earliest)

    def _wanted(self, summaries: list[ActivitySummary], cached_ids: set[str]) -> list[ActivitySummary]:
        matching = [s for s in summaries if s.has_gps and s.sport_type in self.sport_types and s.id not in cached_ids]
        return sorted(matching, key=lambda s: s.start_date)

from pathlib import Path

from running_rights_of_way.domain import Activity


class JsonActivityCache:
    def __init__(self, directory: Path):
        self.directory = directory

    def save(self, activity: Activity) -> None:
        self.directory.mkdir(parents=True, exist_ok=True)
        (self.directory / f"{activity.summary.id}.json").write_text(activity.model_dump_json())

    def get_activities(self) -> list[Activity]:
        return [Activity.model_validate_json(path.read_text()) for path in sorted(self.directory.glob("*.json"))]

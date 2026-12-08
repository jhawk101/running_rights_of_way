import tomllib
from pathlib import Path

from pydantic import BaseModel

from running_rights_of_way.domain import InaccessibleRightOfWay


class InaccessibleConfig(BaseModel):
    inaccessible: list[InaccessibleRightOfWay]


class TomlInaccessibleRightOfWayLoader:
    def __init__(self, path: Path):
        self.path = path

    def get_inaccessible(self) -> list[InaccessibleRightOfWay]:
        return InaccessibleConfig.model_validate(tomllib.loads(self.path.read_text())).inaccessible

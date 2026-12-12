from datetime import UTC, datetime
from pathlib import Path

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJ_ROOT = Path(__file__).resolve().parents[1]
RAW_DATA_DIR = PROJ_ROOT / "data" / "raw"
EXTERNAL_DATA_DIR = PROJ_ROOT / "data" / "external"


class AppSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=PROJ_ROOT / ".env", extra="ignore")

    polar_client_id: str
    polar_client_secret: SecretStr
    polar_token_path: Path = RAW_DATA_DIR / "polar" / "token.json"
    polar_sport_names: frozenset[str] = frozenset(
        {
            "RUNNING",
            "ROAD_RUNNING",
            "TRAIL_RUNNING",
            "CROSS_COUNTRY_RUNNING",
            "ULTRARUNNING_RUNNING",
            "WALKING",
            "NORDIC_WALKING",
            "HIKING",
            "OFFROADTRIATHLON_RUNNING",
            "OFFROADDUATHLON_RUNNING",
        }
    )
    running_sport_names: frozenset[str] = frozenset(
        {
            "RUNNING",
            "ROAD_RUNNING",
            "TRAIL_RUNNING",
            "CROSS_COUNTRY_RUNNING",
            "ULTRARUNNING_RUNNING",
            "OFFROADTRIATHLON_RUNNING",
            "OFFROADDUATHLON_RUNNING",
        }
    )
    trig_visit_radius_m: float = Field(default=25.0, gt=0)
    activity_cache_dir: Path = RAW_DATA_DIR / "polar" / "activities"
    activity_history_start: datetime = datetime(2010, 1, 1, tzinfo=UTC)
    rights_of_way_dir: Path = EXTERNAL_DATA_DIR / "rights-of-way"
    bradford_public_paths_path: Path = EXTERNAL_DATA_DIR / "rights-of-way" / "Bradford_Public_Paths.geojson"
    inaccessible_rights_of_way_path: Path = PROJ_ROOT / "config" / "inaccessible_rights_of_way.toml"
    coverage_max_distance_m: float = Field(default=20.0, gt=0)
    done_threshold: float = Field(default=0.8, gt=0, le=1)
    partial_threshold: float = Field(default=0.2, gt=0, le=1)
    partial_completion_weight: float = Field(default=0.5, ge=0, le=1)

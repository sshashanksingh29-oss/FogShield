"""Centralized runtime configuration loaded from environment variables."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Settings:
    """Application settings with safe local-development defaults."""

    env: str
    aws_region: str
    allowed_origin: str
    open_meteo_base_url: str
    weather_cache_ttl_minutes: int
    weather_stale_max_hours: int
    users_table: str
    journeys_table: str
    hazards_table: str
    weather_cache_table: str
    hazards_bucket: str
    alerts_sns_topic_arn: str
    location_place_index: str
    location_route_calculator: str
    local_data_dir: Path
    local_uploads_dir: Path

    @property
    def is_local(self) -> bool:
        return self.env.lower() == "local"


def get_settings() -> Settings:
    """Build Settings from current environment variables."""
    import tempfile
    backend_root = Path(tempfile.gettempdir()) / "fogshield-sam-demo"
    return Settings(
        env=os.getenv("FOGSHIELD_ENV", "local"),
        aws_region=os.getenv("AWS_REGION", "ap-south-1"),
        allowed_origin=os.getenv("ALLOWED_ORIGIN", "*"),
        open_meteo_base_url=os.getenv(
            "OPEN_METEO_BASE_URL", "https://api.open-meteo.com/v1/forecast"
        ),
        weather_cache_ttl_minutes=int(os.getenv("WEATHER_CACHE_TTL_MINUTES", "45")),
        weather_stale_max_hours=int(os.getenv("WEATHER_STALE_MAX_HOURS", "3")),
        users_table=os.getenv("DYNAMODB_USERS_TABLE", "FogShield_Users"),
        journeys_table=os.getenv("DYNAMODB_JOURNEYS_TABLE", "FogShield_Journeys"),
        hazards_table=os.getenv("DYNAMODB_HAZARDS_TABLE", "FogShield_Hazards"),
        weather_cache_table=os.getenv(
            "DYNAMODB_WEATHER_CACHE_TABLE", "FogShield_WeatherCache"
        ),
        hazards_bucket=os.getenv("HAZARDS_BUCKET_NAME", ""),
        alerts_sns_topic_arn=os.getenv("ALERTS_SNS_TOPIC_ARN", ""),
        location_place_index=os.getenv("LOCATION_PLACE_INDEX", "FogShieldPlaceIndex"),
        location_route_calculator=os.getenv(
            "LOCATION_ROUTE_CALCULATOR", "FogShieldRouteCalculator"
        ),
        local_data_dir=backend_root / ".local_data",
        local_uploads_dir=backend_root / ".local_uploads",
    )

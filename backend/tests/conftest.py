"""Shared pytest fixtures for isolated local backend testing."""

from __future__ import annotations

import pytest


@pytest.fixture(autouse=True)
def isolated_local_env(tmp_path, monkeypatch):
    """Point local data & uploads to pytest tmp_path so tests never touch dev state."""
    monkeypatch.setenv("FOGSHIELD_ENV", "local")
    monkeypatch.setenv("AWS_REGION", "ap-south-1")
    from src.common import config

    orig_get_settings = config.get_settings

    def _test_settings():
        s = orig_get_settings()
        return config.Settings(
            **{
                **s.__dict__,
                "local_data_dir": tmp_path / "local_data",
                "local_uploads_dir": tmp_path / "local_uploads",
            }
        )

    monkeypatch.setattr(config, "get_settings", _test_settings)
    from src.providers import dynamo_repo, storage_alerts
    from src.handlers import analyze_route, journeys, hazards, preferences, alert_scheduler

    monkeypatch.setattr(dynamo_repo, "get_settings", _test_settings)
    monkeypatch.setattr(storage_alerts, "get_settings", _test_settings)
    # Clear shared weather cache between tests
    dynamo_repo._SHARED_LOCAL_WEATHER_CACHE._store.clear()
    yield

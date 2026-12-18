"""DynamoDB repository and persistent local JSON store for zero-cost development."""

from __future__ import annotations

import json
import threading
import time
import uuid
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any

import boto3
from boto3.dynamodb.conditions import Key

from src.common.config import get_settings
from src.engine.weather_client import WeatherCacheBackend

_LOCAL_LOCK = threading.Lock()


def _to_dynamo_safe(obj: Any) -> Any:
    if isinstance(obj, float):
        return Decimal(str(obj))
    if isinstance(obj, dict):
        return {k: _to_dynamo_safe(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_to_dynamo_safe(v) for v in obj]
    return obj


def _region_cell(lat: float, lng: float) -> str:
    return f"{round(lat, 1):.1f}_{round(lng, 1):.1f}"


def _neighbor_cells(min_lat: float, max_lat: float, min_lng: float, max_lng: float) -> list[str]:
    cells: list[str] = []
    lat = round(min_lat - 0.1, 1)
    while lat <= round(max_lat + 0.1, 1):
        lng = round(min_lng - 0.1, 1)
        while lng <= round(max_lng + 0.1, 1):
            cells.append(f"{lat:.1f}_{lng:.1f}")
            lng = round(lng + 0.1, 1)
        lat = round(lat + 0.1, 1)
        if len(cells) > 120:
            break
    return cells


class LocalWeatherCache(WeatherCacheBackend):
    """In-memory weather cache for local runs."""

    def __init__(self) -> None:
        self._store: dict[tuple[str, str], dict[str, Any]] = {}

    def get(self, coord_key: str, forecast_date: str) -> dict[str, Any] | None:
        return self._store.get((coord_key, forecast_date))

    def put(self, coord_key: str, forecast_date: str, payload: dict[str, Any], ttl_epoch: int) -> None:
        self._store[(coord_key, forecast_date)] = payload


class DynamoWeatherCache(WeatherCacheBackend):
    """DynamoDB-backed weather cache using FogShield_WeatherCache with TTL."""

    def __init__(self, table_name: str, region_name: str) -> None:
        self.table = boto3.resource("dynamodb", region_name=region_name).Table(table_name)

    def get(self, coord_key: str, forecast_date: str) -> dict[str, Any] | None:
        resp = self.table.get_item(Key={"coordKey": coord_key, "forecastDate": forecast_date})
        item = resp.get("Item")
        if not item:
            return None
        return {
            "hourly": json.loads(item["hourlyPayload"]),
            "fetchedAtIso": item["fetchedAtIso"],
            "fetchedEpoch": int(item["fetchedEpoch"]),
            "ttlEpoch": int(item["ttlEpoch"]),
        }

    def put(self, coord_key: str, forecast_date: str, payload: dict[str, Any], ttl_epoch: int) -> None:
        self.table.put_item(
            Item={
                "coordKey": coord_key,
                "forecastDate": forecast_date,
                "hourlyPayload": json.dumps(payload["hourly"]),
                "fetchedAtIso": payload["fetchedAtIso"],
                "fetchedEpoch": int(payload["fetchedEpoch"]),
                "ttlEpoch": int(ttl_epoch),
            }
        )


class LocalRepository:
    """Thread-safe JSON-file repository mirroring DynamoDB tables for local development."""

    def __init__(self, data_dir: Path) -> None:
        self.data_dir = data_dir
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.file_path = self.data_dir / "store.json"
        if not self.file_path.exists():
            now_epoch = int(time.time())
            now_iso = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
            seed = {
                "users": {},
                "journeys": {},
                "hazards": [
                    {
                        "hazardId": "mock-hazard-1",
                        "regionCell": "27.8_77.7",
                        "sortKey": f"{now_iso}#mock-hazard-1",
                        "userId": "demo-community",
                        "lat": 27.825,
                        "lng": 77.675,
                        "hazardType": "DENSE_FOG",
                        "severity": "HIGH",
                        "description": "[Sample Mock Hazard] Thick ground fog patch near Yamuna Expressway KM 95.",
                        "imageKey": None,
                        "createdAt": now_iso,
                        "ttlEpoch": now_epoch + 43200,
                        "isMockData": True,
                    },
                    {
                        "hazardId": "mock-hazard-2",
                        "regionCell": "29.7_77.0",
                        "sortKey": f"{now_iso}#mock-hazard-2",
                        "userId": "demo-community",
                        "lat": 29.686,
                        "lng": 76.991,
                        "hazardType": "ROADWORK",
                        "severity": "MEDIUM",
                        "description": "[Sample Mock Hazard] Single-lane diversion near Karnal flyover.",
                        "imageKey": None,
                        "createdAt": now_iso,
                        "ttlEpoch": now_epoch + 43200,
                        "isMockData": True,
                    },
                ],
            }
            self.file_path.write_text(json.dumps(seed, indent=2), encoding="utf-8")

    def _read(self) -> dict[str, Any]:
        return json.loads(self.file_path.read_text(encoding="utf-8"))

    def _write(self, data: dict[str, Any]) -> None:
        self.file_path.write_text(json.dumps(data, indent=2), encoding="utf-8")

    def get_preferences(self, user_id: str, email: str) -> dict[str, Any]:
        with _LOCAL_LOCK:
            data = self._read()
            user = data["users"].get(user_id)
            if not user:
                user = {
                    "userId": user_id,
                    "email": email,
                    "preferredLanguage": "en",
                    "theme": "light",
                    "riskThreshold": "HIGH",
                    "alertsOptIn": False,
                    "snsSubscriptionArn": None,
                    "updatedAt": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
                }
                data["users"][user_id] = user
                self._write(data)
            return user

    def put_preferences(self, user_id: str, prefs: dict[str, Any]) -> dict[str, Any]:
        with _LOCAL_LOCK:
            data = self._read()
            existing = data["users"].get(user_id, {"userId": user_id})
            updated = {
                **existing,
                **prefs,
                "userId": user_id,
                "updatedAt": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
            }
            data["users"][user_id] = updated
            self._write(data)
            return updated

    def list_journeys(self, user_id: str) -> list[dict[str, Any]]:
        with _LOCAL_LOCK:
            data = self._read()
            items = list(data["journeys"].get(user_id, {}).values())
            return sorted(items, key=lambda x: x.get("createdAt", ""), reverse=True)

    def create_journey(self, user_id: str, item: dict[str, Any]) -> dict[str, Any]:
        with _LOCAL_LOCK:
            data = self._read()
            journey_id = item.get("journeyId") or str(uuid.uuid4())
            record = {**item, "userId": user_id, "journeyId": journey_id}
            data["journeys"].setdefault(user_id, {})[journey_id] = record
            self._write(data)
            return record

    def update_journey(self, user_id: str, journey_id: str, updates: dict[str, Any]) -> dict[str, Any] | None:
        with _LOCAL_LOCK:
            data = self._read()
            user_map = data["journeys"].get(user_id, {})
            if journey_id not in user_map:
                return None
            user_map[journey_id] = {**user_map[journey_id], **updates}
            self._write(data)
            return user_map[journey_id]

    def delete_journey(self, user_id: str, journey_id: str) -> bool:
        with _LOCAL_LOCK:
            data = self._read()
            user_map = data["journeys"].get(user_id, {})
            if journey_id not in user_map:
                return False
            del user_map[journey_id]
            self._write(data)
            return True

    def list_active_alert_journeys(self, max_epoch: int) -> list[dict[str, Any]]:
        with _LOCAL_LOCK:
            data = self._read()
            now_epoch = int(time.time())
            matches: list[dict[str, Any]] = []
            for user_journeys in data["journeys"].values():
                for j in user_journeys.values():
                    dep_epoch = int(j.get("departureEpoch", 0))
                    if j.get("alertStatus") == "ACTIVE" and now_epoch <= dep_epoch <= max_epoch:
                        matches.append(j)
            return matches

    def list_hazards(
        self,
        min_lat: float | None = None,
        max_lat: float | None = None,
        min_lng: float | None = None,
        max_lng: float | None = None,
    ) -> list[dict[str, Any]]:
        with _LOCAL_LOCK:
            data = self._read()
            now_epoch = int(time.time())
            active = [h for h in data["hazards"] if int(h.get("ttlEpoch", 0)) > now_epoch]
            if None not in (min_lat, max_lat, min_lng, max_lng):
                active = [
                    h
                    for h in active
                    if min_lat <= float(h["lat"]) <= max_lat
                    and min_lng <= float(h["lng"]) <= max_lng
                ]
            return sorted(active, key=lambda h: h.get("createdAt", ""), reverse=True)

    def create_hazard(self, hazard: dict[str, Any]) -> dict[str, Any]:
        with _LOCAL_LOCK:
            data = self._read()
            data["hazards"].append(hazard)
            self._write(data)
            return hazard


class DynamoRepository:
    """AWS DynamoDB-backed repository."""

    def __init__(self) -> None:
        settings = get_settings()
        ddb = boto3.resource("dynamodb", region_name=settings.aws_region)
        self.users_table = ddb.Table(settings.users_table)
        self.journeys_table = ddb.Table(settings.journeys_table)
        self.hazards_table = ddb.Table(settings.hazards_table)

    def get_preferences(self, user_id: str, email: str) -> dict[str, Any]:
        resp = self.users_table.get_item(Key={"userId": user_id})
        item = resp.get("Item")
        if item:
            return item
        default_item = {
            "userId": user_id,
            "email": email,
            "preferredLanguage": "en",
            "theme": "light",
            "riskThreshold": "HIGH",
            "alertsOptIn": False,
            "snsSubscriptionArn": None,
            "updatedAt": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        }
        self.users_table.put_item(Item=_to_dynamo_safe(default_item))
        return default_item

    def put_preferences(self, user_id: str, prefs: dict[str, Any]) -> dict[str, Any]:
        existing = self.get_preferences(user_id, prefs.get("email", ""))
        updated = {
            **existing,
            **prefs,
            "userId": user_id,
            "updatedAt": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        }
        self.users_table.put_item(Item=_to_dynamo_safe(updated))
        return updated

    def list_journeys(self, user_id: str) -> list[dict[str, Any]]:
        resp = self.journeys_table.query(KeyConditionExpression=Key("userId").eq(user_id))
        items = resp.get("Items", [])
        return sorted(items, key=lambda x: x.get("createdAt", ""), reverse=True)

    def create_journey(self, user_id: str, item: dict[str, Any]) -> dict[str, Any]:
        journey_id = item.get("journeyId") or str(uuid.uuid4())
        record = {**item, "userId": user_id, "journeyId": journey_id}
        self.journeys_table.put_item(Item=_to_dynamo_safe(record))
        return record

    def update_journey(self, user_id: str, journey_id: str, updates: dict[str, Any]) -> dict[str, Any] | None:
        resp = self.journeys_table.get_item(Key={"userId": user_id, "journeyId": journey_id})
        existing = resp.get("Item")
        if not existing:
            return None
        updated = {**existing, **updates}
        self.journeys_table.put_item(Item=_to_dynamo_safe(updated))
        return updated

    def delete_journey(self, user_id: str, journey_id: str) -> bool:
        resp = self.journeys_table.delete_item(
            Key={"userId": user_id, "journeyId": journey_id},
            ReturnValues="ALL_OLD",
        )
        return "Attributes" in resp

    def list_active_alert_journeys(self, max_epoch: int) -> list[dict[str, Any]]:
        now_epoch = int(time.time())
        resp = self.journeys_table.query(
            IndexName="AlertsEnabledIndex",
            KeyConditionExpression=Key("alertStatus").eq("ACTIVE")
            & Key("departureEpoch").between(now_epoch, max_epoch),
        )
        return resp.get("Items", [])

    def list_hazards(
        self,
        min_lat: float | None = None,
        max_lat: float | None = None,
        min_lng: float | None = None,
        max_lng: float | None = None,
    ) -> list[dict[str, Any]]:
        now_epoch = int(time.time())
        if None in (min_lat, max_lat, min_lng, max_lng):
            resp = self.hazards_table.scan(Limit=50)
            items = resp.get("Items", [])
        else:
            items = []
            for cell in _neighbor_cells(min_lat, max_lat, min_lng, max_lng):
                resp = self.hazards_table.query(KeyConditionExpression=Key("regionCell").eq(cell))
                items.extend(resp.get("Items", []))
        active = [h for h in items if int(h.get("ttlEpoch", 0)) > now_epoch]
        return sorted(active, key=lambda h: h.get("createdAt", ""), reverse=True)

    def create_hazard(self, hazard: dict[str, Any]) -> dict[str, Any]:
        self.hazards_table.put_item(Item=_to_dynamo_safe(hazard))
        return hazard


_SHARED_LOCAL_WEATHER_CACHE = LocalWeatherCache()


def get_repository() -> LocalRepository | DynamoRepository:
    settings = get_settings()
    return LocalRepository(settings.local_data_dir) if settings.is_local else DynamoRepository()


def get_weather_cache() -> WeatherCacheBackend:
    settings = get_settings()
    if settings.is_local:
        return _SHARED_LOCAL_WEATHER_CACHE
    return DynamoWeatherCache(settings.weather_cache_table, settings.aws_region)

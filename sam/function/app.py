"""Local SAM demonstration. The sample route uses fixed synthetic inputs."""
import os
import json
from datetime import datetime, timezone, timedelta
from src.common.response import api_response
from src.common.mock_routes import get_mock_routes
from src.engine.fog_risk import analyze_routes
from src.handlers import analyze_route, geocode_search

class SampleWeather:
    def fetch_hourly_series(self, coordinates, start_dt, end_dt):
        result = []
        for i, _ in enumerate(coordinates):
            fraction = i / max(1,len(coordinates)-1)
            visibility = 120 if 0.35 <= fraction <= 0.55 else (350 if 0.24 <= fraction < 0.68 else (900 if 0.15 <= fraction < 0.8 else 5000))
            hourly = {"time":[(start_dt+timedelta(hours=h)).isoformat() for h in range(5)],
                      "visibility":[visibility]*5, "weather_code":[45 if visibility<500 else 0]*5,
                      "temperature_2m":[10]*5, "dew_point_2m":[9.8 if visibility<500 else 4]*5,
                      "relative_humidity_2m":[99 if visibility<500 else 65]*5,
                      "wind_speed_10m":[5]*5,"precipitation":[0]*5}
            result.append(dict(hourly=hourly, data_status="SIMULATED",fetched_at_iso=start_dt.isoformat()))
        return result

def sample():
    routes = get_mock_routes({"label":"Lucknow"},{"label":"Kanpur"},False)
    dep = datetime(2026,12,20,0,30,tzinfo=timezone.utc)
    route = analyze_routes(routes,dep,SampleWeather(),departure_offsets=(0,))["routes"][0]
    return api_response(200,{"demo":"SIMULATED ONLY - NOT A WEATHER FORECAST",
        "route":"Lucknow to Kanpur", "peakBand":route["summary"]["band"],
        "checkpoints":[{"km":p["distanceKm"],"visibility_m":p["visibilityMeters"],"risk":p["band"]}
                       for p in route["points"]]})

def handler(event,context=None):
    if os.environ.get("FOGSHIELD_ENV","local")!="local" or (
        os.environ.get("AWS_LAMBDA_FUNCTION_NAME") and os.getenv("AWS_SAM_LOCAL")!="true"):
        return api_response(403,{"error":"Local demo only"})
    path=event.get("path")
    if path=="/api/sam-demo":
        response=sample()
    elif path=="/api/routes/analyze":
        response=analyze_route.lambda_handler(event,context)
    elif path=="/api/locations/search":
        response=geocode_search.lambda_handler(event,context)
    else:
        return api_response(404,{"error":"Unknown demo path"})
    response["headers"]["X-FogShield-Handler"]="FogShieldPlanner"
    return response

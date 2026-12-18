from pathlib import Path
import json,sys,os
os.environ["FOGSHIELD_ENV"]="local"
root=Path(__file__).resolve().parent
sys.path.insert(0,str(root / (".aws-sam/build/FogShieldPlanner" if "--built" in sys.argv else "function")))
import app
result=json.loads(app.handler(json.loads((root/"event.json").read_text()))["body"])
print(result["demo"], result["route"])
for p in result["checkpoints"]:
    print(f"{p['km']:>6} km   {p['visibility_m']:>7} m    {p['risk']}")
assert {"LOW","MODERATE","HIGH","SEVERE"} <= {p["risk"] for p in result["checkpoints"]}
assert result["peakBand"]=="SEVERE"
r=app.handler({"path":"/api/locations/search","queryStringParameters":{"q":"Kanpur"}})
assert "Kanpur" in r["body"]
assert app.handler({"path":"/api/routes/analyze","body":"{}"})["statusCode"]==400
print("PASS - planner, location search and input checks")

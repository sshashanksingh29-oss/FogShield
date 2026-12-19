# FogShield public planner demo

Copy Dockerfile, .dockerignore and render_demo beside Start.cmd in the existing FogShield repository. Commit the six added files and push to main.

## Render

1. Choose New → Web Service. Connect the FogShield GitHub repository. Grant access only to FogShield if asked.
2. Choose Docker, branch main, and the Free instance. Leave Root Directory blank. Use ./Dockerfile and the default build context at the repository root. Use /healthz for the health check. No secret, disk, database, payment or AWS account is required by this code. Stop if asked for payment.
3. Deploy only when Free is selected. Once live, open the generated onrender.com URL in a private browser window. Select two listed cities and a future departure, then click Analyze Fog Risk. Also test Train for tomorrow and refresh /planner. If an error occurs check Render's deploy and runtime logs. Avoid sharing credentials or personal information.

## Scope

This single-service preview runs the Python planner modules through FastAPI. The original local AWS SAM setup still runs separately via Start.cmd. Render does not run AWS Lambda or API Gateway. The preview has no login, saved routes, hazard submissions, dashboard or alerts. It uses the built-in city list and approximate train schedules. Route coordinates and times may be sent to external providers. Public routing, weather, map and warning services can throttle or fail. Verify with official sources. The preview handles one analysis at a time and can sleep when idle. Monitor shared bandwidth and build minutes in Billing.

## Optional local container check

From the repository root with Docker running, run these commands separately.

```powershell
docker build -t fogshield-preview .
docker run --rm -p 127.0.0.1:10000:10000 fogshield-preview
```

Visit http://127.0.0.1:10000/planner and press Ctrl+C in the terminal to stop the preview.

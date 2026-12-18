# FogShield demo recording

## Suggested 90-second walkthrough

**0–15 seconds · Show the planner.** “Imagine leaving New Delhi at five in the morning. A city forecast tells me very little about what I might encounter two hours down the road. FogShield checks the forecast along my journey.”

**15–35 seconds · Select a future morning and run the road search.** “I can compare routes and see the stretch with the highest forecast risk, its distance from the start and when I expect to reach it.” Read the actual result on screen. Allow for loading or trim the wait in editing.

**35–55 seconds · Click a marker and switch to visibility.** “Here I can check forecast visibility in metres. A dark ring signals that forecasts differ. I can compare departure times and check official warnings before deciding when to leave.”

**55–68 seconds · Open Train.** “For Kanpur Central and New Delhi, I can compare a small set of published schedules. This uses approximate arrival times along the corridor.”

**68–85 seconds · Show the SAM terminal and browser Network panel.** “AWS SAM CLI runs our Python Lambda handler locally in Docker. When I select Analyze, the website calls the route analysis endpoint.” Show the successful POST and X-FogShield-Handler response header. Hide personal tabs and request credentials.

**85–90 seconds · Return to the map.** “FogShield helps travellers plan around uncertainty. The forecast is an estimate, and conditions can change.”

## Submission description

FogShield helps winter travellers in India compare visibility along a journey. It combines road geometry or a scheduled rail corridor with arrival-time forecasts, highlights sections with higher estimated risk and shows where sources disagree. Users can compare departure times, inspect individual points and follow links to official warnings. The React interface supports English and Hindi. AWS SAM CLI runs the Python route handler locally in Docker, emulating Lambda and API Gateway without a cloud deployment.

**AWS technology selection** — SAM CLI under open source. Describe Lambda and API Gateway as locally emulated in the accompanying text.

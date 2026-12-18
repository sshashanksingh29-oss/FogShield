"""Static Kanpur–New Delhi timetable excerpts. See ConfirmTkt /train-schedule/{number}.
Coordinates approximate the railway corridor, not surveyed tracks or live train positions.
"""
from datetime import date, datetime, time, timedelta, timezone
from math import ceil
from src.engine.sampler import SampledPoint

IST = timezone(timedelta(hours=5, minutes=30))
# Intermediate anchors help follow the corridor even for non-stop services.
ANCHORS = [
    (0, "CNB", "Kanpur Central", 26.4539, 80.3512),
    (25, "", "", 26.49, 80.09),
    (84, "PHD", "Phaphund", 26.6324, 79.5544),
    (140, "ETW", "Etawah Jn", 26.7869, 79.0209),
    (196, "", "", 27.105, 78.58),
    (232, "TDL", "Tundla Jn", 27.2077, 78.2336),
    (270, "", "", 27.53, 78.06),
    (310, "ALJN", "Aligarh Jn", 27.88958, 78.07456),
    (353, "", "", 28.20, 77.84),
    (416, "GZB", "Ghaziabad", 28.653, 77.427),
    (439, "NDLS", "New Delhi", 28.6428, 77.21908),
]
# Departure at boarding, arrival/departure at intermediate stops, arrival at destination.
SERVICES = {
    "12033": "CNB 06:00 ETW 07:19/07:21 ALJN 09:05/09:07 GZB 10:33/10:35 NDLS 11:20",
    "12003": "CNB 16:53 PHD 17:47/17:48 ETW 18:18/18:20 TDL 19:26/19:28 ALJN 20:15/20:17 GZB 21:38/21:40 NDLS 22:25",
    "12004": "NDLS 06:10 GZB 06:40/06:42 ALJN 07:47/07:49 TDL 08:45/08:47 ETW 09:40/09:42 PHD 10:14/10:15 CNB 11:23",
    "12034": "NDLS 15:40 GZB 16:12/16:14 ALJN 17:18/17:20 ETW 19:05/19:07 CNB 20:50",
}


def train_route(number, day):
    if number not in SERVICES:
        raise ValueError("Unsupported train.")
    if day.weekday() == 6 and number in ("12033", "12034"):
        raise ValueError("This service does not run on Sundays.")
    fields = SERVICES[number].split()
    stops = dict(zip(fields[::2], fields[1::2]))
    anchors = ANCHORS if fields[0] == "CNB" else ANCHORS[::-1]
    def stamp(value):
        return datetime.combine(day, time.fromisoformat(value), IST).astimezone(timezone.utc)
    points, stations = [], []
    indices = [i for i,a in enumerate(anchors) if a[1] in stops]
    for pos,i in enumerate(indices):
        km,code,name,lat,lng = anchors[i]
        times = stops[code].split("/")
        arr, dep = stamp(times[0]), stamp(times[-1])
        if pos == 0:
            points.append(SampledPoint(0,lat,lng,0,dep))
        else:
            # Each leg starts after the previous station's dwell time.
            start = indices[pos-1]
            start_km = anchors[start][0]
            for j in range(start,i):
                d,_,_,y,x = anchors[j]
                end,_,_,y2,x2 = anchors[j+1]
                n = ceil(abs(end-d)/8)
                for step in range(1,n+1):
                    f = step/n
                    dist = d+(end-d)*f
                    eta = last_dep + (arr-last_dep)*((dist-start_km)/(km-start_km))
                    a,b = y+(y2-y)*f,x+(x2-x)*f
                    prev = points[-1]
                    points.append(SampledPoint(len(points),a,b,round(abs(dist-anchors[0][0]),1),
                                               eta,((prev.lng,prev.lat),(b,a))))
        stations.append(dict(code=code,name=name,index=len(points)-1,
                             arrival=times[0] if pos else None,
                             departure=times[-1] if pos<len(indices)-1 else None))
        last_dep = dep
    return dict(routeId=number,name=number+" Shatabdi",distanceKm=439,
                durationMinutes=int((points[-1].eta_dt-points[0].eta_dt).total_seconds()/60),
                coordinates=[(p.lat,p.lng) for p in points],railSamples=points,stations=stations)


def analyze_trains(body, client, secondary, warnings):
    from src.engine.fog_risk import analyze_routes
    try:
        day = date.fromisoformat(str(body.get("date")))
    except ValueError:
        raise ValueError("Choose a valid journey date.")
    now = datetime.now(IST)
    if not now.date() <= day <= now.date()+timedelta(days=6):
        raise ValueError("Choose a date within the next seven days.")
    origin = body.get("from")
    if origin not in ("CNB","NDLS"):
        raise ValueError("Select a supported station.")
    numbers = ("12033","12003") if origin=="CNB" else ("12004","12034")
    results = []
    for number in numbers:
        if day.weekday()==6 and number in ("12033","12034"):
            continue
        r = train_route(number,day)
        dep = r["railSamples"][0].eta_dt
        if dep <= now:
            continue
        names = ["Kanpur","New Delhi"] if origin=="CNB" else ["New Delhi","Kanpur"]
        result = analyze_routes([r],dep,client,departure_offsets=(0,),origin_label=names[0],
            destination_label=names[1],warning_provider=warnings,met_no_client=secondary)
        route = result["routes"][0]
        route.update(stations=r["stations"],mode="train")
        results.append(route)
    if not results:
        raise ValueError("No remaining departures today. Choose a later date.")
    return {"routes":results,"mode":"train","date":day.isoformat()}

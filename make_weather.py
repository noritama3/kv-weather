# make_weather.py - Kipfel Village weather (2026-12-15). Minakami town (Gunma) current weather from Open-Meteo -> minakami.json
# fields: t (UTC unix), snowing, depth_cm, raining, cloud (0 clear, 0.35 partly, 0.75 cloudy/fog), cloud_cover %, code, force (force.json)
import json, os, sys, urllib.request, time, calendar

LAT, LON = 36.6789, 138.9993
URL = ("https://api.open-meteo.com/v1/forecast?latitude=%.4f&longitude=%.4f"
       "&current=snowfall,rain,weather_code,snow_depth,cloud_cover&timezone=UTC" % (LAT, LON))
SNOW = {71, 73, 75, 77, 85, 86}
RAIN = {51, 53, 55, 56, 57, 61, 63, 65, 66, 67, 80, 81, 82, 95, 96, 99}
CLOUD = {0: 0.0, 1: 0.0, 2: 0.35, 3: 0.75, 45: 0.75, 48: 0.75}

def main():
    out = sys.argv[1] if len(sys.argv) > 1 else "site"
    os.makedirs(out, exist_ok=True)
    force = -1
    if os.path.exists("force.json"):
        try:
            force = int(json.load(open("force.json", encoding="utf-8")).get("force", -1))
        except Exception:
            force = -1
    data = None
    for i in range(3):
        try:
            with urllib.request.urlopen(URL, timeout=20) as r:
                data = json.load(r)
            break
        except Exception as e:
            print("fetch failed", i, e)
            time.sleep(10)
    if data is None:
        sys.exit("weather fetch failed")
    c = data.get("current", {})
    snowfall = float(c.get("snowfall") or 0.0)
    rain = float(c.get("rain") or 0.0)
    code = int(c.get("weather_code") or 0)
    cover = float(c.get("cloud_cover") or 0.0)
    d = c.get("snow_depth")
    depth = round(float(d) * 100.0, 1) if d is not None else 0.0
    cloud = CLOUD.get(code, 0.75 if code >= 51 else (0.75 if cover >= 85 else (0.35 if cover >= 50 else 0.0)))
    t = calendar.timegm(time.strptime(c["time"], "%Y-%m-%dT%H:%M")) if c.get("time") else int(time.time())
    j = {"v": 1, "loc": "minakami", "t": t, "snowing": 1 if (snowfall > 0 or code in SNOW) else 0, "depth_cm": depth,
         "code": code, "force": force, "raining": 1 if (rain > 0 or code in RAIN) else 0, "cloud": cloud, "cloud_cover": cover}
    s = json.dumps(j, separators=(",", ":"))
    open(os.path.join(out, "minakami.json"), "w", encoding="utf-8").write(s)
    open(os.path.join(out, "index.html"), "w", encoding="utf-8").write("<!doctype html><title>kv weather</title><pre>" + s + "</pre>")
    print(s)

if __name__ == "__main__":
    main()

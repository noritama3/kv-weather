# make_weather.py - Kipfel Village weather (2026-12-15, 2026-12-20). Minakami town (Gunma) current weather -> minakami.json
# fields: t (UTC unix), snowing, depth_cm, raining, cloud (0 clear, 0.35 partly, 0.75 cloudy/fog), cloud_cover %, code, force (force.json)
#         temp (C), src ("amedas" or "openmeteo")
# 2026-12-20 owner OK "A": snow vs rain is decided by the observed temperature (JMA AMeDAS Minakami 42091) instead of the model,
#   because Open-Meteo reported drizzle (code 55, snowfall 0, 0.4 C) while it was snowing. Precipitation = AMeDAS 1 h > 0 or model says so.
#   Snow if temp <= SNOW_TEMP_C, rain otherwise. Clouds and snow depth stay from Open-Meteo.
import json, os, sys, urllib.request, time, calendar

LAT, LON = 36.6789, 138.9993
URL = ("https://api.open-meteo.com/v1/forecast?latitude=%.4f&longitude=%.4f"
       "&current=snowfall,rain,precipitation,weather_code,snow_depth,cloud_cover,temperature_2m&timezone=UTC" % (LAT, LON))
AMEDAS_ID = "42091"   # JMA AMeDAS Minakami
AMEDAS_LATEST = "https://www.jma.go.jp/bosai/amedas/data/latest_time.txt"
AMEDAS_POINT = "https://www.jma.go.jp/bosai/amedas/data/point/%s/%s_%02d.json"
SNOW_TEMP_C = 2.0
SNOW = {71, 73, 75, 77, 85, 86}
RAIN = {51, 53, 55, 56, 57, 61, 63, 65, 66, 67, 80, 81, 82, 95, 96, 99}
CLOUD = {0: 0.0, 1: 0.0, 2: 0.35, 3: 0.75, 45: 0.75, 48: 0.75}
UA = {"User-Agent": "kv-weather/1.0"}

def fetch(url, as_json=True):
    last = None
    for tries in range(3):
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=20) as resp:
                body = resp.read().decode("utf-8")
            return json.loads(body) if as_json else body
        except Exception as err:
            last = err
            print("fetch failed", tries, url, err)
            time.sleep(5)
    raise RuntimeError("fetch failed %s %s" % (url, last))

def val(rec, key):
    item = rec.get(key)
    if isinstance(item, list) and item and item[0] is not None and (len(item) < 2 or item[1] == 0):
        return float(item[0])
    return None

def amedas():
    # latest record of Minakami: temp, precipitation1h, precipitation10m. None if unavailable or older than 1 h.
    latest = fetch(AMEDAS_LATEST, as_json=False).strip()          # e.g. 2026-12-20T16:40:00+09:00
    ymd, hms = latest[:10].replace("-", ""), latest[11:19]
    hour = int(hms[:2])
    data = fetch(AMEDAS_POINT % (AMEDAS_ID, ymd, hour // 3 * 3))
    keys = sorted(data)
    if not keys:
        return None
    key = keys[-1]                                                 # yyyymmddHHMMSS (JST)
    rec = data[key]
    obs = calendar.timegm(time.strptime(key, "%Y%m%d%H%M%S")) - 9 * 3600
    if time.time() - obs > 3600:
        print("amedas too old", key)
        return None
    return {"t": obs, "temp": val(rec, "temp"), "p1h": val(rec, "precipitation1h"), "p10m": val(rec, "precipitation10m"), "key": key}

def main():
    out = sys.argv[1] if len(sys.argv) > 1 else "site"
    os.makedirs(out, exist_ok=True)
    force = -1
    if os.path.exists("force.json"):
        try:
            force = int(json.load(open("force.json", encoding="utf-8")).get("force", -1))
        except Exception:
            force = -1
    try:
        data = fetch(URL)
    except Exception as err:
        sys.exit("weather fetch failed %s" % err)
    cur = data.get("current", {})
    snowfall = float(cur.get("snowfall") or 0.0)
    rain = float(cur.get("rain") or 0.0)
    code = int(cur.get("weather_code") or 0)
    cover = float(cur.get("cloud_cover") or 0.0)
    om_temp = cur.get("temperature_2m")
    dep = cur.get("snow_depth")
    depth = round(float(dep) * 100.0, 1) if dep is not None else 0.0
    cloud = CLOUD.get(code, 0.75 if code >= 51 else (0.75 if cover >= 85 else (0.35 if cover >= 50 else 0.0)))
    tim = calendar.timegm(time.strptime(cur["time"], "%Y-%m-%dT%H:%M")) if cur.get("time") else int(time.time())
    om_precip = snowfall > 0 or rain > 0 or code in SNOW or code in RAIN
    obs = None
    try:
        obs = amedas()
    except Exception as err:
        print("amedas failed", err)
    src = "openmeteo"
    temp = float(om_temp) if om_temp is not None else None
    precip = om_precip
    if obs is not None and obs["temp"] is not None:
        src = "amedas"
        temp = obs["temp"]
        precip = om_precip or (obs["p1h"] or 0.0) > 0 or (obs["p10m"] or 0.0) > 0
        tim = max(tim, obs["t"])
        print("amedas", obs)
    if precip and temp is not None:
        snowing = 1 if temp <= SNOW_TEMP_C else 0
        raining = 1 - snowing
    else:
        snowing = 1 if (snowfall > 0 or code in SNOW) else 0
        raining = 1 if (not snowing and (rain > 0 or code in RAIN)) else 0
    jout = {"v": 1, "loc": "minakami", "t": tim, "snowing": snowing, "depth_cm": depth,
            "code": code, "force": force, "raining": raining, "cloud": cloud, "cloud_cover": cover,
            "temp": round(temp, 1) if temp is not None else None, "src": src}
    txt = json.dumps(jout, separators=(",", ":"))
    open(os.path.join(out, "minakami.json"), "w", encoding="utf-8").write(txt)
    open(os.path.join(out, "index.html"), "w", encoding="utf-8").write("<!doctype html><title>kv weather</title><pre>" + txt + "</pre>")
    print(txt)

if __name__ == "__main__":
    main()

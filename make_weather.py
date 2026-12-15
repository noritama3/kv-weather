# make_weather.py（キプフェル開拓村の雪、2026-12-15）
# Open-Meteo の今の天気（みなかみ町）から、ワールドが読む小さな JSON を作る。
#   出力 <dir>/minakami.json の例:
#     {"v":1,"loc":"minakami","t":1765771200,"snowing":1,"depth_cm":12.0,"code":73,"force":-1}
#   t        : 天気の時刻（UNIX 秒、UTC）。ワールドは 6 時間より古い時は使わない
#   snowing  : 今降っているか（直近 1 時間の降雪量 > 0、または天気コード 71〜77・85・86）
#   depth_cm : 積雪の深さ（cm）
#   raining  : 今雨が降っているか（直近の雨量 > 0、または天気コードが霧雨・雨・にわか雨・雷雨）
#   force    : -1 = 天気どおり、1 = 必ず降らせる、0 = 降らせない（force.json があればその値。オーナーが手で書く）
# 使い方: python3 make_weather.py <出力フォルダー>
import json, os, sys, urllib.request, time

LAT, LON = 36.6789, 138.9993   # 群馬県みなかみ町（役場、後閑）。2026-12-15 オーナー「札幌は3月まで積雪が継続するので基準地点をみなかみ町に変更」
URL = ("https://api.open-meteo.com/v1/forecast?latitude=%.4f&longitude=%.4f"
       "&current=snowfall,rain,weather_code,snow_depth&timezone=UTC" % (LAT, LON))
SNOW_CODES = {71, 73, 75, 77, 85, 86}
RAIN_CODES = {51, 53, 55, 56, 57, 61, 63, 65, 66, 67, 80, 81, 82, 95, 96, 99}   # 2026-12-15 オーナー「雨の表現を追加」: 霧雨・雨・にわか雨・雷雨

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
    cur = data.get("current", {})
    snowfall = float(cur.get("snowfall") or 0.0)          # cm（直近の時間）
    code = int(cur.get("weather_code") or 0)
    rainmm = float(cur.get("rain") or 0.0)                 # mm（直近の時間）
    depth_m = cur.get("snow_depth")
    depth_cm = round(float(depth_m) * 100.0, 1) if depth_m is not None else 0.0
    import calendar
    t = calendar.timegm(time.strptime(cur["time"], "%Y-%m-%dT%H:%M")) if cur.get("time") else int(time.time())   # UTC の時刻
    j = {"v": 1, "loc": "minakami", "t": t, "snowing": 1 if (snowfall > 0.0 or code in SNOW_CODES) else 0,
         "depth_cm": depth_cm, "code": code, "force": force,
         "raining": 1 if (rainmm > 0.0 or code in RAIN_CODES) else 0}
    s = json.dumps(j, separators=(",", ":"))
    open(os.path.join(out, "minakami.json"), "w", encoding="utf-8").write(s)
    open(os.path.join(out, "index.html"), "w", encoding="utf-8").write("<!doctype html><meta charset=utf-8><title>kv weather</title><pre>" + s + "</pre>")
    print(s)

if __name__ == "__main__":
    main()

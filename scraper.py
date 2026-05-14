import os
import re
import json
import time
import html
import calendar
import requests
from datetime import datetime, timezone, timedelta

AIRPORTS = ["RCTP", "RCSS", "RCKH", "RCMQ", "RCBS", "RCNN", "RCYU", "RCQC"]
AOAWS_API_URL = "https://aoaws.anws.gov.tw/Report/get_metar_speci"
AOAWS_PAYLOAD = (
    "search_airports%5B%5D=RCSS&search_airports%5B%5D=RCTP&search_airports%5B%5D=RCMQ&"
    "search_airports%5B%5D=RCKU&search_airports%5B%5D=RCNN&search_airports%5B%5D=RCKH&"
    "search_airports%5B%5D=RCKW&search_airports%5B%5D=RCYU&search_airports%5B%5D=RCFN&"
    "search_airports%5B%5D=RCGI&search_airports%5B%5D=RCLY&search_airports%5B%5D=RCMT&"
    "search_airports%5B%5D=RCFG&search_airports%5B%5D=RCQC&search_airports%5B%5D=RCBS&"
    "search_airports%5B%5D=RCWA&search_airports%5B%5D=RCCM&search_airports%5B%5D=RCLM&"
    "time_item=recent_time&time_select=1"
)

def log(*args): print(*args, flush=True)

def parse_metar_obs_time(raw_report):
    try:
        m = re.search(r"\b(\d{2})(\d{2})(\d{2})Z\b", raw_report)
        if not m: return int(time.time())
        day, hour, minute = map(int, m.groups())
        now = datetime.now(timezone.utc)
        dt = datetime(now.year, now.month, day, hour, minute, tzinfo=timezone.utc)
        if dt - now > timedelta(days=1):
            month = now.month - 1 or 12
            year = now.year - 1 if month == 12 else now.year
            dt = datetime(year, month, day, hour, minute, tzinfo=timezone.utc)
        return int(dt.timestamp())
    except Exception:
        return int(time.time())

def parse_visibility_from_raw(raw):
    m = re.search(r"\s(\d{4})\s", raw)
    if not m: return ""
    meters = int(m.group(1))
    return "6.2" if meters == 9999 else str(round(meters / 1609.34, 2))

def normalize(raw):
    raw = html.unescape(str(raw or "")).replace("\\n", " ").replace("\\/", "/").replace("=", "")
    return re.sub(r"\s+", " ", raw).strip()

def valid(icao, raw):
    return bool(raw and re.search(rf"\b(?:METAR|SPECI)?\s*{icao}\s+\d{{6}}Z\b", raw) and "KT" in raw)

def make_item(icao, raw):
    raw = normalize(raw)
    return {"icaoId": icao, "obsTime": parse_metar_obs_time(raw), "rawOb": raw, "visib": parse_visibility_from_raw(raw), "status": "updated"}

def load_old():
    if not os.path.exists("local_weather.json"): return {}
    try:
        data = json.load(open("local_weather.json", encoding="utf-8"))
        return {x.get("icaoId"): x for x in data if x.get("icaoId")}
    except Exception:
        return {}

def collect(obj, out=None):
    out = out or []
    if isinstance(obj, list):
        for x in obj: collect(x, out)
    elif isinstance(obj, dict):
        if obj.get("content") and obj.get("station"): out.append(obj)
        for v in obj.values():
            if isinstance(v, (list, dict)): collect(v, out)
    return out

def fetch_aoaws():
    headers = {
        "User-Agent": "Mozilla/5.0 taiwan-airport-weather",
        "Accept": "application/json, text/javascript, */*; q=0.01",
        "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8",
        "Origin": "https://aoaws.anws.gov.tw",
        "Referer": "https://aoaws.anws.gov.tw/Report#gsc.tab=0",
        "X-Requested-With": "XMLHttpRequest",
    }
    result = {}
    try:
        r = requests.post(AOAWS_API_URL, headers=headers, data=AOAWS_PAYLOAD, timeout=(30, 30))
        r.raise_for_status()
        for item in collect(r.json()):
            icao = item.get("station")
            raw = normalize(item.get("content", ""))
            if icao in AIRPORTS and valid(icao, raw): result[icao] = make_item(icao, raw)
        log("AOAWS got", len(result), "stations")
    except Exception as e:
        log("AOAWS failed:", e)
    return result

def fetch_aviation():
    result = {}
    try:
        ids = ",".join(AIRPORTS)
        url = f"https://aviationweather.gov/api/data/metar?ids={ids}&format=json&taf=false&hours=6"
        r = requests.get(url, headers={"User-Agent": "taiwan-airport-weather/1.0"}, timeout=30)
        r.raise_for_status()
        for item in r.json():
            icao = item.get("icaoId")
            raw = normalize(item.get("rawOb", ""))
            if icao in AIRPORTS and raw:
                result[icao] = {"icaoId": icao, "obsTime": parse_metar_obs_time(raw), "rawOb": raw, "visib": str(item.get("visib", parse_visibility_from_raw(raw))).replace("+", ""), "status": "updated"}
        log("AviationWeather got", len(result), "stations")
    except Exception as e:
        log("AviationWeather failed:", e)
    return result

def fetch_aoaws_metar():
    old = load_old()
    aoaws = fetch_aoaws()
    aviation = fetch_aviation()
    data = []
    for icao in AIRPORTS:
        if icao in aoaws: data.append(aoaws[icao])
        elif icao in aviation: data.append(aviation[icao])
        elif icao in old and old[icao].get("rawOb"):
            item = old[icao]; item["status"] = "old_data_kept"; data.append(item)
        else: data.append({"icaoId": icao, "obsTime": 0, "rawOb": "", "visib": "", "status": "暫無最新報文，可能為非作業時段"})
    json.dump(data, open("local_weather.json", "w", encoding="utf-8"), ensure_ascii=False, indent=4)
    for x in data: log(x["icaoId"], "=>", x.get("rawOb", ""))

if __name__ == "__main__":
    fetch_aoaws_metar()

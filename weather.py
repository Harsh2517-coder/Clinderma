"""Local weather for a scan, from Open-Meteo (free, no key).  Used ONLY when the patient ticked the consent box on the health form.

Privacy: the geocoder receives only the city name typed by the patient; the weather service receives only latitude/longitude rounded to 2 decimals (about 1 km).  No name, email, photo or
health data is ever sent.  Results are cached on this machine (data/weather_cache.json) so each place and day is fetched once.  Every failure (offline, unknown city, service down) returns None and
the app carries on with the climate dropdown and the season, so a scan never fails because of the weather.
Days older than 10 come from the ERA5 reanalysis archive, the last 10 days from the forecast service's past days (the archive lags a few days); both give hourly temperature and humidity, averaged per day here."""
import json, os
from datetime import date, datetime, timedelta

import requests

HERE = os.path.dirname(os.path.abspath(__file__)); CACHE = os.path.join(os.environ.get("WELLNESS_DATA", os.path.join(HERE, "data")), "weather_cache.json")
GEO, ARCHIVE, FORECAST = "https://geocoding-api.open-meteo.com/v1/search", "https://archive-api.open-meteo.com/v1/archive", "https://api.open-meteo.com/v1/forecast"
TIMEOUT = 8
HOT, HUMID, COLD, DRY = 28.0, 65.0, 16.0, 50.0                 # 7-day mean temperature (deg C) and relative humidity (%) cut-offs; guidance values, not clinical thresholds


def _load():
    try: return json.load(open(CACHE))
    except Exception: return {}


def geocode(city):
    """Most populous match for a city name, or None.  Returns {'name','lat','lon'} with coordinates rounded to 2 decimals."""
    try:
        r = requests.get(GEO, params={"name": city.strip(), "count": 10, "language": "en", "format": "json"}, timeout=TIMEOUT).json().get("results") or []
    except Exception: return None
    if not r: return None
    g = max(r, key=lambda x: x.get("population") or 0)                       # ambiguous names (Kochi, Pune): the most populous match; the form shows the resolved place for the patient to confirm
    return {"name": ", ".join(x for x in (g.get("name"), g.get("admin1"), g.get("country")) if x), "lat": round(g["latitude"], 2), "lon": round(g["longitude"], 2)}


def _fetch(lat, lon, start, end, url):
    r = requests.get(url, params={"latitude": lat, "longitude": lon, "start_date": start, "end_date": end, "hourly": "temperature_2m,relative_humidity_2m", "timezone": "auto"}, timeout=TIMEOUT).json()["hourly"]
    days = {}
    for t, T, H in zip(r["time"], r["temperature_2m"], r["relative_humidity_2m"]):
        if T is not None and H is not None: days.setdefault(t[:10], []).append((T, H))
    return {d: {"t_mean": round(sum(x[0] for x in v) / len(v), 1), "t_max": round(max(x[0] for x in v), 1), "rh_mean": round(sum(x[1] for x in v) / len(v))} for d, v in days.items() if len(v) >= 20}


def daily(lat, lon, start, end):
    """{day: {'t_mean','t_max','rh_mean'}} for start..end (dates), from the cache or the service.  Missing days are simply absent."""
    cache = _load(); key = f"{lat:.2f},{lon:.2f}"; have = cache.get(key, {}); need = [start + timedelta(days=i) for i in range((end - start).days + 1)]; need = [d for d in need if d.isoformat() not in have and d <= date.today()]
    if need:
        cut = date.today() - timedelta(days=10)
        for lo, hi, url in ((min(need), min(max(need), cut), ARCHIVE), (max(min(need), cut + timedelta(days=1)), max(need), FORECAST)):
            if lo <= hi:
                try: have.update(_fetch(lat, lon, lo.isoformat(), hi.isoformat(), url))
                except Exception: pass
        cache[key] = have
        try: os.makedirs(os.path.dirname(CACHE), exist_ok=True); json.dump(cache, open(CACHE, "w"))
        except Exception: pass
    return {d: v for d, v in have.items() if start.isoformat() <= d <= end.isoformat()}


def window(geo, when=None, days=7):
    """Mean weather over the `days` days ending on the scan date, or None if it cannot be had."""
    if not geo: return None
    when = (when or datetime.now()).date(); d = daily(geo["lat"], geo["lon"], when - timedelta(days=days - 1), when)
    if len(d) < max(3, days // 2): return None
    n = len(d); return {"place": geo["name"], "days": n, "t_mean": round(sum(v["t_mean"] for v in d.values()) / n, 1), "t_max": round(max(v["t_max"] for v in d.values()), 1), "rh_mean": round(sum(v["rh_mean"] for v in d.values()) / n),
                        "source": "Open-Meteo (hourly temperature and humidity, averaged over the 7 days up to the scan)"}


def label(w):
    if not w: return None
    t = "hot" if w["t_mean"] >= HOT else "cold" if w["t_mean"] <= COLD else "mild"; h = "humid" if w["rh_mean"] >= HUMID else "dry" if w["rh_mean"] <= DRY else "moderate humidity"
    return f"{t}, {h}"

import json
import urllib.request
from pathlib import Path
import time
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

places = {
    "Vääksy": (61.173, 25.533), "Lahti": (60.983, 25.657),
    "Helsinki": (60.17, 24.94), "Tampere": (61.498, 23.76),
    "Turku": (60.451, 22.267), "Oulu": (65.012, 25.468),
    "Jyväskylä": (62.242, 25.747), "Vaasa": (63.096, 21.616),
    "Rovaniemi": (66.503, 25.729), "Kajaani": (64.227, 27.728),
    "Kuopio": (62.893, 27.678), "Kuhmo": (64.127, 29.518),
}
path = Path("weather-history.json")
history = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
today = datetime.now(ZoneInfo("Europe/Helsinki")).date()
# Tallennetaan viimeiset 7 valmistunutta päivää, jotta mahdolliset väliin jääneet ajot täydentyvät.
failed = []
for city, (lat, lon) in places.items():
    url = ("https://api.open-meteo.com/v1/forecast?"
           f"latitude={lat}&longitude={lon}&past_days=7&forecast_days=1"
           "&daily=temperature_2m_mean,weather_code,precipitation_sum,"
           "wind_speed_10m_max,relative_humidity_2m_mean,temperature_2m_min,temperature_2m_max,snowfall_sum"
           "&timezone=Europe%2FHelsinki")
    daily = None
    for attempt in range(3):
        try:
            with urllib.request.urlopen(url, timeout=30) as response:
                daily = json.load(response)["daily"]
            break
        except (OSError, ValueError, KeyError) as error:
            print(f"{city}: yritys {attempt + 1} epäonnistui: {error}")
            if attempt < 2:
                time.sleep(2 * (attempt + 1))
    if daily is None:
        failed.append(city)
        continue
    for i, day in enumerate(daily["time"]):
        date = datetime.strptime(day, "%Y-%m-%d").date()
        if not (today - timedelta(days=7) <= date < today):
            continue
        code = daily["weather_code"][i]
        condition = ("–" if code is None else "☀️ Selkeää" if code == 0
                     else "🌤️ Enimmäkseen selkeää" if code == 1
                     else "⛅ Puolipilvistä" if code == 2 else "☁️ Pilvistä" if code == 3
                     else "🌫️ Sumuista" if code <= 48 else "🌧️ Sateista" if code <= 67
                     else "❄️ Lumisadetta" if code <= 77 else "🌦️ Sadekuuroja" if code <= 82
                     else "🌨️ Lumikuuroja" if code <= 86 else "⛈️ Ukkosta")
        temp = daily["temperature_2m_mean"][i]
        if temp is None:
            continue
        entry = {"city": city, "date": day, "temp": str(round(temp, 1)) if temp is not None else "",
                 "weather": condition, "notes": "", "automatic": True,
                 "rain": daily["precipitation_sum"][i],
                 "wind": daily["wind_speed_10m_max"][i],
                 "humidity": daily["relative_humidity_2m_mean"][i],
                 "tempMin": daily["temperature_2m_min"][i],
                 "tempMax": daily["temperature_2m_max"][i],
                 "snowfall": daily["snowfall_sum"][i]}
        existing = next((old for old in history if old.get("city") == city and old.get("date") == day), None)
        if existing:
            entry["notes"] = existing.get("notes", "")
            if entry["humidity"] is None and existing.get("humidity") is not None:
                entry["humidity"] = existing["humidity"]
        if existing and not existing.get("automatic", False):
            continue
        history = [old for old in history if not (old.get("city") == city and old.get("date") == day)]
        history.append(entry)
history.sort(key=lambda x: (x["date"], x["city"]))
path.write_text(json.dumps(history, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

if failed:
    print("Säähaku jäi kesken paikkakunnilla: " + ", ".join(failed) + ". Seuraava ajo täydentää aukkoja.")
if len(failed) == len(places):
    raise SystemExit("Kaikkien paikkakuntien säähaku epäonnistui.")

"""Mock data: areas, venues and 7 days of availability. Everything here is invented."""
import random
from datetime import timedelta, timezone

DAMASCUS_TZ = timezone(timedelta(hours=3))  # Syria is on UTC+3 all year
DAYS = 7                 # booking window: today + 6 days
UNIT = 30                # availability granularity (minutes)
DEFAULT_DURATION = 60
DEFAULT_TARGET = 18 * 60  # if the customer gives no time, aim for 6 PM

# approximate coordinates, only used to rank "closest" alternatives
AREAS = {
    "mezzeh":       {"en": "Mezzeh",       "ar": "المزة",      "lat": 33.500, "lon": 36.250},
    "malki":        {"en": "Malki",        "ar": "المالكي",    "lat": 33.516, "lon": 36.280},
    "abu_rummaneh": {"en": "Abu Rummaneh", "ar": "أبو رمانة",  "lat": 33.519, "lon": 36.283},
    "kafr_sousa":   {"en": "Kafr Sousa",   "ar": "كفرسوسة",    "lat": 33.495, "lon": 36.283},
    "dummar":       {"en": "Dummar",       "ar": "دمر",        "lat": 33.536, "lon": 36.233},
    "baramkeh":     {"en": "Baramkeh",     "ar": "البرامكة",   "lat": 33.511, "lon": 36.296},
}

SPORTS = {
    "padel":      {"en": "padel",      "ar": "بادل"},
    "football":   {"en": "football",   "ar": "كرة قدم"},
    "basketball": {"en": "basketball", "ar": "كرة سلة"},
    "tennis":     {"en": "tennis",     "ar": "تنس"},
}

# sports = {sport: max players}
VENUES = [
    {"id": "v1", "en": "Mezzeh Padel Club",     "ar": "نادي المزة للبادل",      "area": "mezzeh",
     "sports": {"padel": 4, "tennis": 4}},
    {"id": "v2", "en": "Mezzeh Green Pitch",    "ar": "ملعب المزة الأخضر",      "area": "mezzeh",
     "sports": {"football": 14}},
    {"id": "v3", "en": "Malki Sports Hub",      "ar": "مجمع المالكي الرياضي",   "area": "malki",
     "sports": {"football": 14, "basketball": 10}},
    {"id": "v4", "en": "Abu Rummaneh Arena",    "ar": "أرينا أبو رمانة",        "area": "abu_rummaneh",
     "sports": {"football": 12, "padel": 4}},
    {"id": "v5", "en": "Kafr Sousa Courts",     "ar": "ملاعب كفرسوسة",          "area": "kafr_sousa",
     "sports": {"tennis": 4, "basketball": 10, "padel": 4}},
    {"id": "v6", "en": "Dummar Sports City",    "ar": "مدينة دمر الرياضية",     "area": "dummar",
     "sports": {"football": 14, "tennis": 4}},
    {"id": "v7", "en": "Baramkeh Center",       "ar": "مركز البرامكة",          "area": "baramkeh",
     "sports": {"basketball": 10, "football": 10}},
]

# start-time ranges (minutes) for vague words like "evening"
WINDOWS = {
    "morning":   (9 * 60,  11 * 60 + 30),
    "afternoon": (12 * 60, 16 * 60 + 30),
    "evening":   (17 * 60, 21 * 60),
    "night":     (20 * 60, 22 * 60),
}


def build_availability(today, seed=11):
    """{(venue_id, sport, date): set(free 30-min slot starts in minutes)} for the next 7 days.
    Deterministic for a given date, so tests are reproducible. Venues open 09:00-23:00;
    evenings are busier."""
    av = {}
    for v in VENUES:
        for sport in v["sports"]:
            for d in range(DAYS):
                day = today + timedelta(days=d)
                rng = random.Random(f"{seed}|{v['id']}|{sport}|{day.isoformat()}")
                free = set()
                for hour in range(9, 23):
                    p = 0.30 if 18 <= hour <= 21 else 0.50
                    if rng.random() < p:
                        free.update({hour * 60, hour * 60 + 30})
                av[(v["id"], sport, day)] = free
    return av

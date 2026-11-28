from datetime import datetime, timedelta

from .data import DAMASCUS_TZ, DAYS, DEFAULT_DURATION, build_availability
from .engine import search
from .extract import extract
from .reply import reply


def handle_message(message, now=None, use_llm=False):
    now = now or datetime.now(DAMASCUS_TZ)
    today = now.date()
    extracted, notes = extract(message, today, use_llm)
    lang = extracted["language"]
    assumptions = []

    d = datetime.fromisoformat(extracted["date"]).date() if extracted["date"] else None
    start = None
    if extracted["start_time"]:
        h, m = map(int, extracted["start_time"].split(":"))
        start = h * 60 + m
        if notes.get("time_assumed"):
            assumptions.append(f"time had no am/pm; assumed {extracted['start_time']}")
    duration = extracted["duration_minutes"] or DEFAULT_DURATION
    if not extracted["duration_minutes"]:
        assumptions.append(f"no duration given; assumed {DEFAULT_DURATION} min")

    req = {"sport": extracted["sport"], "area": extracted["area"], "date": d, "start": start,
           "window": extracted["time_window"], "duration": duration, "players": extracted["players"]}

    if not req["sport"]:
        res = {"status": "needs_sport"}
    elif d is None:
        res = {"status": "needs_date"}
    elif not (today <= d <= today + timedelta(days=DAYS - 1)):
        res = {"status": "out_of_range"}
    else:
        res = search(req, build_availability(today), now)

    def ser(c):
        return {**c, "date": c["date"].isoformat(),
                "start": f"{c['start'] // 60:02d}:{c['start'] % 60:02d}",
                "end": f"{c['end'] // 60:02d}:{c['end'] % 60:02d}"}

    return {
        "message": message,
        "today": today.isoformat(),
        "request": extracted,
        "assumptions": assumptions,
        "status": res["status"],
        "booking": ser(res["booking"]) if "booking" in res else None,
        "alternatives": [ser(c) for c in res.get("alternatives", [])],
        "reply": reply(res, req, lang, today),
        "notes": notes,
    }

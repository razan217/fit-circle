"""Availability search. All date/time/availability logic lives here, in plain code."""
from datetime import timedelta
from math import asin, cos, radians, sin, sqrt

from .data import AREAS, DAYS, DEFAULT_TARGET, UNIT, VENUES, WINDOWS


def km(a, b):
    p, q = AREAS[a], AREAS[b]
    la1, lo1, la2, lo2 = map(radians, (p["lat"], p["lon"], q["lat"], q["lon"]))
    h = sin((la2 - la1) / 2) ** 2 + cos(la1) * cos(la2) * sin((lo2 - lo1) / 2) ** 2
    return 12742 * asin(sqrt(h))


def fits(free, start, duration):
    need = -(-duration // UNIT)
    return all(start + UNIT * i in free for i in range(need))


def search(req, av, now):
    """req: sport, area, date(date), start(min|None), window(name|None), duration(min), players(int|None)"""
    today, now_min = now.date(), now.hour * 60 + now.minute
    sport, dur, players = req["sport"], req["duration"], req["players"]
    venues = [v for v in VENUES if sport in v["sports"]]
    fit = [v for v in venues if players is None or v["sports"][sport] >= players]
    if not fit:
        return {"status": "too_many", "max_players": max(v["sports"][sport] for v in venues)}

    win = WINDOWS.get(req["window"])
    target = req["start"] if req["start"] is not None else (sum(win) // 2 if win else DEFAULT_TARGET)

    cands = []
    for v in fit:
        for d in range(DAYS):
            day = today + timedelta(days=d)
            free = av[(v["id"], sport, day)]
            for s in sorted(free):
                if day == today and s <= now_min:      # can't book the past
                    continue
                if not fits(free, s, dur):
                    continue
                if req["start"] is not None:
                    time_ok = s == req["start"]
                elif win:
                    time_ok = win[0] <= s <= win[1]
                else:
                    time_ok = True
                exact = day == req["date"] and time_ok and (req["area"] in (None, v["area"]))
                score = abs(s - target) / 60 + 2.5 * abs((day - req["date"]).days)
                if req["area"]:
                    score += 0.7 * km(req["area"], v["area"])
                cands.append({"venue_id": v["id"], "venue_en": v["en"], "venue_ar": v["ar"],
                              "area": v["area"], "date": day, "start": s, "end": s + dur,
                              "exact": exact, "score": round(score, 2)})
    cands.sort(key=lambda c: (c["score"], c["start"]))

    exact = [c for c in cands if c["exact"]]
    if exact:
        return {"status": "confirmed", "booking": exact[0]}

    alts, seen = [], set()
    for c in cands:                      # one option per venue+day, 3 max
        if (c["venue_id"], c["date"]) in seen:
            continue
        seen.add((c["venue_id"], c["date"]))
        alts.append(c)
        if len(alts) == 3:
            break
    return {"status": "alternatives", "alternatives": alts} if alts else {"status": "nothing_free"}

"""Turn a customer message into a booking request.

Default path: deterministic rules (works offline, no API key).
Optional path: an LLM (Anthropic API) does the understanding; the LLM never touches dates —
it only returns words like "tomorrow" / "friday" and the CODE turns them into real dates.
"""
import json
import os
import re
import urllib.request
from datetime import date, timedelta

from .data import AREAS, SPORTS, WINDOWS

AR_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")
MARKS = re.compile(r"[\u064B-\u065F\u0670\u0640]")      # tashkeel + tatweel
PREFIX = r"(?:بال|لل|ال|ب|ل|و)?"                          # Arabic clitics: ب ل و ال


def normalize(text):
    t = MARKS.sub("", text.translate(AR_DIGITS).lower())
    for a in "أإآٱ":
        t = t.replace(a, "ا")
    return t.replace("ى", "ي").replace("ة", "ه")


def has_word(text, word):
    return re.search(rf"(?<!\w){PREFIX}{re.escape(word)}(?!\w)", text) is not None


def any_word(text, words):
    return any(has_word(text, w) for w in words)


# order matters: basketball/tennis before football because "كورة" alone means football
SPORT_WORDS = {
    "padel": ["بادل", "padel", "paddle"],
    "basketball": ["كره سله", "كوره سله", "سله", "basketball"],
    "tennis": ["تنس", "tennis"],
    "football": ["كره قدم", "كوره قدم", "كوره", "فوتبول", "فوتبال", "football", "soccer"],
}
AREA_WORDS = {
    "mezzeh": ["المزه", "mezzeh", "mazzeh", "mezze", "mazze"],
    "malki": ["المالكي", "malki", "maliki"],
    "abu_rummaneh": ["ابو رمانه", "abu rummaneh", "abu romaneh", "abu rommaneh", "abou rommaneh"],
    "kafr_sousa": ["كفرسوسه", "كفر سوسه", "kafr sousa", "kafar sousa", "kfar sousa"],
    "dummar": ["دمر", "dummar", "dumar"],
    "baramkeh": ["البرامكه", "baramkeh", "baramke"],
}
WINDOW_WORDS = {
    "evening": ["evening", "مسا", "مساء"],
    "night": ["tonight", "night", "ليل", "ليلا", "الليله"],
    "morning": ["morning", "صبح", "صباحا"],
    "afternoon": ["afternoon", "عصر", "عصرا", "ظهر", "ظهرا", "بعد الظهر"],
}
DAY_AFTER = ["بعد بكره", "بعد بكرا", "بعد غد", "day after tomorrow"]
TOMORROW = ["بكره", "بكرا", "غدا", "غد", "tomorrow", "tmrw", "tomorow"]
TODAY = ["اليوم", "الليله", "today", "tonight"]
WEEKDAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
WEEKDAY_WORDS = {
    "monday": ["الاثنين", "الاتنين", "التنين", "monday"],
    "tuesday": ["الثلاثاء", "التلاتاء", "التلات", "tuesday"],
    "wednesday": ["الاربعاء", "الاربعا", "wednesday"],
    "thursday": ["الخميس", "thursday"],
    "friday": ["الجمعه", "friday"],
    "saturday": ["السبت", "saturday"],
    "sunday": ["الاحد", "sunday"],
}
PM = ["مسا", "مساء", "عصر", "عصرا", "ليل", "ليلا", "pm", "evening", "night", "afternoon"]
AM = ["صبح", "صباحا", "am", "morning"]
NOON = ["ظهر", "ظهرا"]


# ---------------------------------------------------------------- dates (CODE, not LLM)
def resolve_date_expr(expr, today):
    if expr == "today":
        return today
    if expr == "tomorrow":
        return today + timedelta(days=1)
    if expr == "day_after":
        return today + timedelta(days=2)
    if expr in WEEKDAYS:  # next occurrence, today counts
        return today + timedelta(days=(WEEKDAYS.index(expr) - today.weekday()) % 7)
    try:
        return date.fromisoformat(expr)
    except (TypeError, ValueError):
        return None


def find_date_expr(t):
    if any_word(t, DAY_AFTER):
        return "day_after"
    if any_word(t, TOMORROW):
        return "tomorrow"
    for name, words in WEEKDAY_WORDS.items():
        if any_word(t, words):
            return name
    if any_word(t, TODAY):
        return "today"
    return None


# ---------------------------------------------------------------- time
def _to_minutes(h, m, period):
    """12h -> 24h. Returns (minutes, assumed?)"""
    if h > 12:
        return h * 60 + m, False
    if period == "pm":
        return (h % 12 + 12) * 60 + m, False
    if period == "am":
        return (h % 12) * 60 + m, False
    if period == "noon":
        return ((h if h == 12 or h > 5 else h + 12)) * 60 + m, False
    # no period given: 1-8 -> evening, 9-11 -> morning (we tell the customer what we assumed)
    return ((h + 12) if 1 <= h <= 8 else h) * 60 + m, True


def _period(chunk):
    if any_word(chunk, AM):
        return "am"
    if any_word(chunk, PM):
        return "pm"
    if any_word(chunk, NOON):
        return "noon"
    return None


def find_time(t):
    m = re.search(r"(?<!\d)(\d{1,2})(?:[:.](\d{2}))?\s*(am|pm)\b", t)
    if m:
        return _to_minutes(int(m[1]), int(m[2] or 0), m[3])
    m = re.search(r"(?:الساعه|ساعه|at|@)\s*(\d{1,2})(?:[:.](\d{2}))?", t)
    if m and int(m[1]) <= 24:
        return _to_minutes(int(m[1]), int(m[2] or 0), _period(t[m.end(): m.end() + 25]))
    m = re.search(r"(?<!\d)(\d{1,2})(?:[:.](\d{2}))?\s*(?:ال)?(مسا|مساء|صبح|صباحا|عصر|ظهر|ليل)", t)
    if m:
        return _to_minutes(int(m[1]), int(m[2] or 0), _period(m[3]))
    return None, False


def find_window(t):
    for name, words in WINDOW_WORDS.items():
        if any_word(t, words):
            return name
    return None


# ---------------------------------------------------------------- duration / players
def find_duration(t):
    if re.search(r"(?<!\w)ساعه\s*(?:و\s*)?(?:نص|نصف)(?!\w)|hour and a half|1\.5\s*(?:hours?|h)\b", t):
        return 90
    if re.search(r"(?<!\w)ساعتين|ساعتان", t):
        return 120
    m = re.search(r"(?<![\w.])(\d+(?:\.\d+)?)\s*(?:ساعات|ساعه)(?!\w)", t)
    if m:
        return int(float(m[1]) * 60)
    m = re.search(r"(?<![\w.])(\d+(?:\.\d+)?)\s*(?:hours?|hrs?|h)\b", t)
    if m:
        return int(float(m[1]) * 60)
    m = re.search(r"(?<!\w)(\d+)\s*(?:minutes?|mins?|دقيقه|دقيقة|دقايق)", t)
    if m:
        return int(m[1])
    if re.search(r"(?<!\w)(?:ل|لمده\s+)?ساعه(?!\w)|\b(?:an|one|1)\s+hour\b", t):
        return 60
    return None


def find_players(t):
    pats = [
        r"نحنا\s*(\d+)",
        r"(?:عددنا|عدد)\s*(\d+)",
        r"(\d+)\s*(?:لاعبين|لاعب|اشخاص|شخص|ناس|شباب|players?|people|persons?|ppl|guys|of us)",
        r"\bfor\s+(\d+)\b(?!\s*(?:hours?|hrs?|h\b|min))",
        r"\bwe(?:'re| are)\s+(\d+)",
    ]
    for p in pats:
        m = re.search(p, t)
        if m:
            return int(m[1])
    return None


def detect_language(text):
    ar = len(re.findall(r"[\u0600-\u06FF]", text))
    latin_words = re.findall(r"[A-Za-z]{2,}", text)
    if ar and latin_words:
        return "mixed"
    return "ar" if ar else "en"


# ---------------------------------------------------------------- rules extractor
def extract_rules(message, today):
    t = normalize(message)
    sport = next((s for s, w in SPORT_WORDS.items() if any_word(t, w)), None)
    area = next((a for a, w in AREA_WORDS.items() if any_word(t, w)), None)
    start, assumed = find_time(t)
    expr = find_date_expr(t)
    d = resolve_date_expr(expr, today) if expr else None
    return {
        "sport": sport,
        "area": area,
        "date": d.isoformat() if d else None,
        "start_time": f"{start // 60:02d}:{start % 60:02d}" if start is not None else None,
        "time_window": None if start is not None else find_window(t),
        "duration_minutes": find_duration(t),
        "players": find_players(t),
        "language": detect_language(message),
    }, {"time_assumed": assumed and start is not None}


# ---------------------------------------------------------------- optional LLM extractor
LLM_SYSTEM = f"""You extract a sports-booking request from one WhatsApp message (Levantine Arabic, English or mixed).
Return ONLY a JSON object with these keys, null when not stated:
sport: one of {list(SPORTS)}
area: one of {list(AREAS)}
date_expr: one of "today","tomorrow","day_after","monday".."sunday". DO NOT compute calendar dates.
start_time: "HH:MM" 24h (e.g. "7 المسا" -> "19:00"), or null
time_window: one of {list(WINDOWS)} if only a vague part of day is given, else null
duration_minutes: integer or null
players: integer or null"""


def extract_llm(message, api_key, model):
    body = json.dumps({"model": model, "max_tokens": 300, "system": LLM_SYSTEM,
                       "messages": [{"role": "user", "content": message}]}).encode()
    req = urllib.request.Request(
        "https://api.anthropic.com/v1/messages", data=body,
        headers={"x-api-key": api_key, "anthropic-version": "2023-06-01",
                 "content-type": "application/json"})
    with urllib.request.urlopen(req, timeout=20) as r:
        text = json.load(r)["content"][0]["text"]
    return parse_llm_json(text)


def parse_llm_json(text):
    data = json.loads(re.search(r"\{.*\}", text, re.S).group(0))
    clean = {
        "sport": data.get("sport") if data.get("sport") in SPORTS else None,
        "area": data.get("area") if data.get("area") in AREAS else None,
        "date_expr": data.get("date_expr"),
        "start_time": data.get("start_time") if re.fullmatch(r"\d{2}:\d{2}", str(data.get("start_time"))) else None,
        "time_window": data.get("time_window") if data.get("time_window") in WINDOWS else None,
        "duration_minutes": data.get("duration_minutes") if isinstance(data.get("duration_minutes"), int) else None,
        "players": data.get("players") if isinstance(data.get("players"), int) else None,
    }
    return clean


def extract(message, today, use_llm=False):
    """Returns (request_dict, notes). LLM result is primary if enabled; rules fill the gaps."""
    req, notes = extract_rules(message, today)
    key = os.environ.get("ANTHROPIC_API_KEY")
    if use_llm and key:
        try:
            llm = extract_llm(message, key, os.environ.get("FITCIRCLE_MODEL", "claude-haiku-5-5"))
            d = resolve_date_expr(llm.pop("date_expr"), today)  # the CODE resolves the date
            llm["date"] = d.isoformat() if d else None
            for k, v in llm.items():
                if v is not None:
                    req[k] = v
            if llm["start_time"]:
                req["time_window"] = None
            notes["llm_used"] = True
        except Exception as e:  # network/key/parse problems -> silently fall back to rules
            notes["llm_error"] = str(e)[:120]
    return req, notes

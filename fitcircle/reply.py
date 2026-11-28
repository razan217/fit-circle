"""Reply text. Templates, not LLM, so the facts in the reply always match the engine's result.
ar = Levantine Arabic, en = English, mixed = Arabic reply with English place/sport names."""
from .data import AREAS, SPORTS

WD_AR = ["الإثنين", "الثلاثاء", "الأربعاء", "الخميس", "الجمعة", "السبت", "الأحد"]
WD_EN = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
WINDOW_AR = {"morning": "الصبح", "afternoon": "بعد الظهر", "evening": "المسا", "night": "بالليل"}
WINDOW_EN = {"morning": "in the morning", "afternoon": "in the afternoon",
             "evening": "in the evening", "night": "at night"}


def t_ar(m):
    h = m // 60
    p = ("الصبح" if h < 12 else "الظهر" if h < 15 else "العصر" if h < 17
         else "المسا" if h < 21 else "بالليل")
    return f"{h % 12 or 12}:{m % 60:02d} {p}"


def t_en(m):
    h = m // 60
    return f"{h % 12 or 12}:{m % 60:02d} {'AM' if h < 12 else 'PM'}"


def dur_ar(d):
    return {60: "ساعة", 90: "ساعة ونص", 120: "ساعتين"}.get(d) or (f"{d // 60} ساعات" if d % 60 == 0 and d <= 600 else f"{d} دقيقة")


def dur_en(d):
    return f"{d // 60} hour{'s' if d > 60 else ''}" if d % 60 == 0 else (f"{d / 60:g} hours" if d > 60 else f"{d} min")


def players_ar(n):
    return "لاعب واحد" if n == 1 else "لاعبين" if n == 2 else f"{n} لاعبين" if n <= 10 else f"{n} لاعب"


def reply(res, req, lang, today):
    ar = lang in ("ar", "mixed")
    en_names = lang != "ar"                       # 'en' and 'mixed' use English names
    sport = SPORTS[req["sport"]]["en" if en_names else "ar"] if req["sport"] else None
    area = (AREAS[req["area"]]["en" if en_names else "ar"]) if req["area"] else None

    def day(d):
        k = (d - today).days
        if ar:
            return "اليوم" if k == 0 else "بكرا" if k == 1 else f"{WD_AR[d.weekday()]} {d.day}/{d.month}"
        return "today" if k == 0 else "tomorrow" if k == 1 else f"{WD_EN[d.weekday()]} {d.day}/{d.month}"

    def place(c):
        return f"{c['venue_en'] if en_names else c['venue_ar']} ({AREAS[c['area']]['en' if en_names else 'ar']})"

    st = res["status"]
    if st == "needs_sport":
        return ("أكيد! أي رياضة بدك: بادل، كرة قدم، كرة سلة ولا تنس؟" if ar
                else "Sure! Which sport would you like: padel, football, basketball or tennis?")
    if st == "needs_date":
        return "تمام، لأي يوم بدك الحجز؟" if ar else "Sure, which day would you like to book?"
    if st == "out_of_range":
        return ("بنقدر نحجز بس خلال الـ7 أيام الجاية. أي يوم بدك؟" if ar
                else "We can only book within the next 7 days. Which day works for you?")
    if st == "too_many":
        n = res["max_players"]
        return (f"ما عنا ملعب {sport} بيتسع هالعدد، أكبر ملعب بيتسع {n} لاعب. بدك نشوف خيارات بعدد أقل؟" if ar
                else f"None of our {sport} venues fits that many players; the largest takes {n}. Want options for fewer players?")
    if st == "nothing_free":
        return (f"ما في {sport} فاضي هالأسبوع بهالمواصفات. بتحب نجرب رياضة تانية؟" if ar
                else f"No free {sport} slots this week for that request. Want to try another sport?")

    dur = req["duration"]
    if st == "confirmed":
        b = res["booking"]
        if ar:
            p = f"، {players_ar(req['players'])}" if req["players"] else ""
            return f"تمام! ✅ ثبتنالك {sport} {day(b['date'])} الساعة {t_ar(b['start'])} في {place(b)} لمدة {dur_ar(dur)}{p}. بنستناكم!"
        p = f", {req['players']} players" if req["players"] else ""
        return f"Great, you're booked! ✅ {sport.capitalize()} {day(b['date'])} at {t_en(b['start'])}, {place(b)}, {dur_en(dur)}{p}. See you there!"

    # alternatives
    if ar:
        when = (f"الساعة {t_ar(req['start'])}" if req["start"] is not None
                else WINDOW_AR.get(req["window"], ""))
        head = f"للأسف ما لقيت {sport} فاضي {day(req['date'])} {when}".rstrip() + (f" في {area}" if area else "") + ". هدول أقرب خيارات:"
        lines = [f"{i}) {place(c)} – {day(c['date'])} {t_ar(c['start'])}" for i, c in enumerate(res["alternatives"], 1)]
        return "\n".join([head, *lines, "قلّي أي واحد بناسبك وبثبتلك ياه 👌"])
    when = (f"at {t_en(req['start'])}" if req["start"] is not None else WINDOW_EN.get(req["window"], ""))
    head = f"Sorry, I couldn't find a free {sport} slot {day(req['date'])} {when}".rstrip() + (f" near {area}" if area else "") + ". Closest options:"
    lines = [f"{i}) {place(c)} – {day(c['date'])} at {t_en(c['start'])}" for i, c in enumerate(res["alternatives"], 1)]
    return "\n".join([head, *lines, "Tell me which one works and I'll book it 👌"])

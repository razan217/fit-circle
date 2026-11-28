"""Runs the 10 test messages with a fixed 'now' so results are reproducible.
Writes results.md and results.json."""
import json
from datetime import datetime

from fitcircle.data import DAMASCUS_TZ
from fitcircle.service import handle_message

NOW = datetime(2026, 11, 26, 10, 0, tzinfo=DAMASCUS_TZ)   # Thursday

MESSAGES = [
    "بدي احجز ملعب بادل بكرا الساعة 7 المسا بالمزة، نحنا 4",
    "Any football pitch free Friday evening near Malki for 10 people?",
    "في شي ملعب فاضي اليوم؟",
    # --- my own 7
    "I want to book a tennis court on Saturday at 5pm for 2 hours, 2 of us",
    "بدي ملعب كرة قدم بعد بكرا الساعة 9 بالليل بكفرسوسة، 12 لاعب",
    "بدي book ملعب بادل بكرا at 8 بالمالكي",
    "Can I get a basketball court tonight?",
    "بدي احجز بادل",
    "football pitch Sunday 7am for 90 minutes, 8 players, Dummar",
    "Football pitch tomorrow 6pm for 30 people",
]

if __name__ == "__main__":
    results = [handle_message(m, NOW) for m in MESSAGES]
    json.dump(results, open("results.json", "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    rows = ["| # | Message | Extracted (sport / area / date / time / dur / players / lang) | Result | Reply |",
            "|---|---|---|---|---|"]
    for i, r in enumerate(results, 1):
        q = r["request"]
        t = q["start_time"] or q["time_window"] or "-"
        ex = f"{q['sport']} / {q['area']} / {q['date']} / {t} / {q['duration_minutes']} / {q['players']} / {q['language']}"
        rows.append(f"| {i} | {r['message']} | {ex} | {r['status']} | {r['reply'].replace(chr(10), '<br>')} |")
    open("results.md", "w", encoding="utf-8").write(
        "Fixed 'now' = Thu 2026-11-26 10:00 Damascus time\n\n" + "\n".join(rows) + "\n")
    for i, r in enumerate(results, 1):
        print(f"#{i} [{r['status']}] {r['request']}\n{r['reply']}\n")

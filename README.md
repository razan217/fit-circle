# FitCircle Booking Assistant

Takes one WhatsApp-style message (Levantine Arabic, English, or a mix), extracts the booking request as JSON,
checks it against mock availability, and replies in the customer's language.

## Run it (Python 3.9+, no dependencies)

```bash
python cli.py "بدي احجز ملعب بادل بكرا الساعة 7 المسا بالمزة، نحنا 4"   # one message
python run_tests.py                                                      # the 10 test messages -> results.md / results.json
python cli.py --serve                                                    # HTTP: POST /message {"message": "..."}
curl -X POST localhost:8000/message -d '{"message":"في شي ملعب فاضي اليوم؟"}'
```
Options: `--now "2026-11-26 10:00"` fakes the current Damascus time; `--llm` uses an LLM for extraction
(needs `ANTHROPIC_API_KEY`; optional `FITCIRCLE_MODEL`).

## How it works

```
message -> extract (rules, or LLM) -> JSON request -> engine.search (code) -> reply template
```
* **extract.py** – normalizes Arabic (digits, hamza, ة/ه, ى/ي, clitics like ب/ال), then finds sport, area, date, time, duration, players, language.
* **Dates are always calculated in code.** "بكرا", "بعد بكرا", "اليوم", weekday names and "tomorrow/tonight" become a date relative to *today in Damascus time (UTC+3)*. The optional LLM is only allowed to return words like `"tomorrow"` or `"friday"`; code turns them into dates.
* **data.py** – 7 mock venues in 6 areas (Mezzeh, Malki, Abu Rummaneh, Kafr Sousa, Dummar, Baramkeh), sports with max players, and 7 days of free 30-minute slots generated from a fixed seed (evenings are busier). All invented.
* **engine.py** – finds free slots (needs enough consecutive 30-min units for the duration, ignores past times today, respects max players). Exact match = right day + time (or part of day) + area. Otherwise the 3 closest alternatives, ranked by time gap + distance between areas + days away.
* **reply.py** – template replies in Levantine Arabic / English; mixed messages get an Arabic reply with English venue and sport names. The reply facts always come from the engine, so the text can't invent a slot.
* Missing info -> one short question: sport first, then date. Area, time, players and duration are optional.

## Design choices
* **Rules by default, LLM optional.** Works offline, deterministic and testable; the LLM path is a plug-in for messages the rules miss. If the API call fails it silently falls back to the rules.
* **Templates, not LLM, for replies** – no hallucinated availability, easy to test. Cost: less natural variety.
* Plain Python standard library only, so it runs anywhere.

## Known limits
* Bookings are **not stored**: no persistence, so two messages can get the same slot.
* Rule-based extraction covers common phrasing only. Not handled: explicit dates ("27/11"), "after two weeks", several sports in one message, number words ("ستة", "four").
* A time without am/pm is guessed (1-8 -> PM, 9-11 -> AM) and the reply repeats the time so the customer can correct it. Listed under `assumptions` in the JSON.
* Default duration is 60 minutes when not stated.
* Tone is one friendly register per language (no formal Arabic/MSA variant). Mixed messages get Arabic replies.
* Area distances use approximate coordinates; "near X" and "in X" are treated the same.
* The LLM path was only tested with a stubbed response (JSON parsing + fallback), not against live traffic.
* Booking window is today + 6 days.

## Test results
See `results.md` (10 messages: the 3 given + 7 of my own, run with a fixed "now" of Thu 26 Nov 2026 10:00).

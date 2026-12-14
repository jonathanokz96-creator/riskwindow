# Contributing

The most valuable contribution is a **date correction with an official
source**. Event times in this repo come from agency schedules (BLS, BEA,
Census, Federal Reserve); a wrong time is worse than a missing event.

## Fixing or adding an event

1. Edit `data/schedule.json` (dates and times are Eastern Time).
2. Run `python3 scripts/build.py` to regenerate `docs/events.json` and
   `docs/riskwindow.ics`.
3. Run `python3 -m unittest discover -s tests`.
4. Open a PR linking the official agency page that proves the date/time.

## Rules that keep the data trustworthy

- Only label an event FTMO-restricted if its type is on FTMO's
  restricted list (rate decision, NFP, GDP advance estimate, FOMC
  minutes, CPI). PPI, retail sales, PCE, JOLTS and speeches are not.
- Never guess a date. If the agency has not published it, leave it out.
- Times are stored in Eastern Time and converted in code — do not
  hand-convert to UTC or Kuala Lumpur time in the schedule file.

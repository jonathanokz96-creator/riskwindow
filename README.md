# RiskWindow

**Know when NOT to trade. 什么时候不要开仓。**

RiskWindow turns official US economic-release schedules into clear
no-trade windows for traders in Asia (UTC+8): Kuala Lumpur, Singapore,
Hong Kong, Taipei, Shanghai.

Most calendars tell you *when* CPI prints. RiskWindow tells you the
window to stay out of — and, for prop-firm traders, whether that window
is an FTMO restricted-news window.

## What you get

- 🔴🟡🟢 **Live status + countdown** — are you inside a window right now,
  and when does the next one start?
- ⛔ **Two window layers**
  - Volatility window: avoid new positions 15–30 min around big releases
    (60 min after an FOMC decision, to cover the press conference).
  - FTMO restricted window: ±2 min, only for event types on FTMO's
    restricted list — rate decision, Nonfarm Payrolls, GDP advance
    estimate, FOMC minutes, CPI. PPI, retail sales, PCE and JOLTS are
    deliberately **not** labelled restricted.
- 📖 **速查 guide per event** — what reading counts as bullish/bearish,
  in Chinese and English.
- 📅 **ICS calendar feed** (`docs/riskwindow.ics`) with a 15-minute alarm,
  subscribable in Google / Apple / Outlook Calendar.
- 🧾 **JSON feed** (`docs/events.json`) — UTC, Eastern and Kuala Lumpur
  times for every event.
- 🤖 **MCP server** (`mcp/server.py`, standard library only) so an AI
  agent can ask "is now inside a no-trade window?" before trading.

## Data sources

Event dates are curated in [`data/schedule.json`](data/schedule.json)
from official agency schedules — no scraping of commercial calendars:

- Bureau of Labor Statistics (CPI, PPI, Employment Situation, JOLTS)
- Bureau of Economic Analysis (GDP, PCE)
- Census Bureau (retail sales)
- Federal Reserve (FOMC decisions and minutes)

Agencies can reschedule releases. Always verify on the agency page
before trading. This is an educational tool, not financial advice, and
it is not affiliated with FTMO.

## Quick start

```bash
python3 scripts/build.py          # regenerate docs/events.json + .ics
python3 -m http.server -d docs    # preview the site at localhost:8000
python3 -m unittest discover -s tests
python3 mcp/server.py             # MCP server over stdio
```

GitHub Pages: Settings → Pages → deploy from branch `main`, folder
`/docs`.

## MCP tools

| Tool | What it does |
| --- | --- |
| `riskwindow_status` | Level (`ftmo` / `avoid` / `clear`) at a moment, plus active/next event |
| `riskwindow_next_events` | Upcoming events with windows (`limit` argument) |

## Impact stars

★★★★★ FOMC decision · ★★★★ CPI / NFP / PCE / GDP advance ·
★★★ PPI / retail sales / JOLTS / FOMC minutes / GDP third estimate

Stars rate expected market impact, not just the headline. A release in
line with forecasts can still be a non-event.

## Contributing

Corrections to event dates are the most valuable contribution — please
link the official agency page in your PR. See
[CONTRIBUTING.md](CONTRIBUTING.md).

## License

MIT — see [LICENSE](LICENSE).

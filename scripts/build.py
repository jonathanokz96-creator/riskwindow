#!/usr/bin/env python3
"""Generate docs/events.json and docs/riskwindow.ics from data/schedule.json.

Standard library only. Run from the repo root:  python3 scripts/build.py
"""
from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from riskwindow import build_events, load_schedule  # noqa: E402


def _ics_dt(iso: str) -> str:
    return iso.replace("-", "").replace(":", "").replace("+00:00", "Z")


def _escape(text: str) -> str:
    return (
        text.replace("\\", "\\\\")
        .replace(";", "\\;")
        .replace(",", "\\,")
        .replace("\n", "\\n")
    )


def render_ics(events: list[dict], stamp: str) -> str:
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//RiskWindow//riskwindow//EN",
        "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH",
        "X-WR-CALNAME:RiskWindow - No-Trade Windows",
        "REFRESH-INTERVAL;VALUE=DURATION:PT12H",
    ]
    for e in events:
        stars = "★" * e["stars"]
        ftmo = " [FTMO restricted ±2min]" if e["ftmo_restricted"] else ""
        desc = (
            f"{e['name_zh']} ({e['agency']}) {stars}{ftmo}\\n"
            f"Avoid new positions {e['avoid_window']['before_min']} min before "
            f"to {e['avoid_window']['after_min']} min after the release.\\n"
            f"速查：{e['guide_zh']}\\n"
            "Not financial advice. Verify the time on the agency page."
        )
        lines += [
            "BEGIN:VEVENT",
            f"UID:{e['id']}@riskwindow",
            f"DTSTAMP:{stamp}",
            f"DTSTART:{_ics_dt(e['avoid_window']['start_utc'])}",
            f"DTEND:{_ics_dt(e['avoid_window']['end_utc'])}",
            f"SUMMARY:{_escape('⛔ ' + e['name_zh'] + ' ' + e['name_en'] + ' ' + stars + ftmo)}",
            f"DESCRIPTION:{desc}",
            "BEGIN:VALARM",
            "ACTION:DISPLAY",
            f"DESCRIPTION:{_escape('RiskWindow: ' + e['name_zh'] + ' window soon')}",
            "TRIGGER:-PT15M",
            "END:VALARM",
            "END:VEVENT",
        ]
    lines.append("END:VCALENDAR")
    return "\r\n".join(lines) + "\r\n"


def main() -> int:
    schedule = load_schedule(ROOT / "data" / "schedule.json")
    events = build_events(schedule)
    now = datetime.now(timezone.utc)
    payload = {
        "name": "RiskWindow",
        "tagline": "Know when NOT to trade.",
        "version": schedule.get("version", "0.1.0"),
        "generated_utc": now.isoformat().replace("+00:00", "Z"),
        "schedule_updated": schedule.get("updated", ""),
        "sources": schedule.get("sources", []),
        "disclaimer": (
            "Educational tool, not financial advice. Event times come from "
            "official agency schedules and can change; verify on the agency "
            "page before trading. Not affiliated with FTMO."
        ),
        "events": events,
    }
    docs = ROOT / "docs"
    docs.mkdir(exist_ok=True)
    (docs / "events.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    stamp = now.strftime("%Y%m%dT%H%M%SZ")
    (docs / "riskwindow.ics").write_text(render_ics(events, stamp), encoding="utf-8")
    print(f"built {len(events)} events -> docs/events.json, docs/riskwindow.ics")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

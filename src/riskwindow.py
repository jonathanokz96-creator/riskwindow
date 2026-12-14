"""RiskWindow core: turn official US release schedules into no-trade windows.

Know when NOT to trade. Events are curated in data/schedule.json from
official agency schedules (BLS, BEA, Census, Federal Reserve) in Eastern
Time; everything downstream is computed in UTC and rendered in the
reader's timezone (default Asia/Kuala_Lumpur, UTC+8).
"""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

ET = ZoneInfo("America/New_York")
KL = ZoneInfo("Asia/Kuala_Lumpur")

# Impact stars follow a surprise-plus-impact scale:
#   5 = very large (FOMC decision), 4 = large (CPI/NFP/PCE/GDP advance),
#   3 = medium (PPI/retail/JOLTS/minutes/GDP third estimate).
# ftmo_restricted marks only the event types on FTMO's restricted-news
# list (rate decision, NFP, GDP advance estimate, FOMC minutes, CPI).
# PPI, retail sales, PCE, JOLTS and speeches are NOT on that list.
EVENT_TYPES = {
    "fomc_decision": {
        "name_en": "FOMC Rate Decision",
        "name_zh": "美联储利率决议",
        "agency": "Federal Reserve",
        "stars": 5,
        "ftmo_restricted": True,
        "avoid_before_min": 30,
        "avoid_after_min": 60,  # covers the press conference
        "guide_zh": "鹰派超预期（加息/点阵图上移）偏空；鸽派超预期偏多。记者会 30 分钟后开始，波动常延续到记者会结束。",
        "guide_en": "Hawkish surprise is bearish, dovish surprise is bullish. The press conference starts 30 minutes later and often extends the move.",
    },
    "fomc_minutes": {
        "name_en": "FOMC Minutes",
        "name_zh": "FOMC 会议纪要",
        "agency": "Federal Reserve",
        "stars": 3,
        "ftmo_restricted": True,
        "avoid_before_min": 15,
        "avoid_after_min": 15,
        "guide_zh": "纪要比决议更鹰偏空、更鸽偏多；多数时候是旧闻，意外才有行情。",
        "guide_en": "More hawkish than the decision is bearish, more dovish is bullish. Usually stale news; only a surprise moves price.",
    },
    "nfp": {
        "name_en": "Nonfarm Payrolls (Employment Situation)",
        "name_zh": "非农就业报告",
        "agency": "BLS",
        "stars": 4,
        "ftmo_restricted": True,
        "avoid_before_min": 30,
        "avoid_after_min": 30,
        "guide_zh": "就业远强于预期 = 降息预期降温，偏空；远弱于预期偏多。失业率和薪资增速一起看。",
        "guide_en": "Much stronger jobs cool rate-cut hopes (bearish); much weaker is bullish. Read unemployment and wage growth together.",
    },
    "cpi": {
        "name_en": "Consumer Price Index (CPI)",
        "name_zh": "CPI 通胀",
        "agency": "BLS",
        "stars": 4,
        "ftmo_restricted": True,
        "avoid_before_min": 30,
        "avoid_after_min": 30,
        "guide_zh": "核心 CPI 高于预期偏空，低于预期偏多。看核心月率，不只看整体同比。",
        "guide_en": "Core CPI above forecast is bearish, below is bullish. Watch core month-on-month, not just headline year-on-year.",
    },
    "ppi": {
        "name_en": "Producer Price Index (PPI)",
        "name_zh": "PPI 生产者物价",
        "agency": "BLS",
        "stars": 3,
        "ftmo_restricted": False,
        "avoid_before_min": 15,
        "avoid_after_min": 15,
        "guide_zh": "PPI 高于预期偏空、低于预期偏多，但影响通常小于 CPI；不在 FTMO 受限名单上。",
        "guide_en": "Above forecast is bearish, below is bullish, but impact is usually smaller than CPI. Not on the FTMO restricted list.",
    },
    "pce": {
        "name_en": "PCE Price Index (Personal Income and Outlays)",
        "name_zh": "PCE 物价指数",
        "agency": "BEA",
        "stars": 4,
        "ftmo_restricted": False,
        "avoid_before_min": 30,
        "avoid_after_min": 30,
        "guide_zh": "美联储最看重的通胀指标：核心 PCE 高于预期偏空，低于预期偏多。不在 FTMO 受限名单上。",
        "guide_en": "The Fed's preferred inflation gauge: core PCE above forecast is bearish, below is bullish. Not on the FTMO restricted list.",
    },
    "gdp_advance": {
        "name_en": "GDP Advance Estimate",
        "name_zh": "GDP 初值",
        "agency": "BEA",
        "stars": 4,
        "ftmo_restricted": True,
        "avoid_before_min": 30,
        "avoid_after_min": 30,
        "guide_zh": "GDP 强于预期偏多（除非强到推高加息预期）；弱于预期偏空。看消费分项。",
        "guide_en": "Stronger GDP is bullish unless it revives hike fears; weaker is bearish. Check the consumption component.",
    },
    "gdp_third": {
        "name_en": "GDP Third Estimate",
        "name_zh": "GDP 第三次估值",
        "agency": "BEA",
        "stars": 3,
        "ftmo_restricted": False,
        "avoid_before_min": 15,
        "avoid_after_min": 15,
        "guide_zh": "修正值通常影响小，大幅修正才有行情；不在 FTMO 受限名单上（名单只含 GDP 初值）。",
        "guide_en": "Revisions usually matter little unless large. Not FTMO-restricted (only the advance estimate is).",
    },
    "retail_sales": {
        "name_en": "Retail Sales (Advance Monthly Retail Trade)",
        "name_zh": "零售销售",
        "agency": "Census Bureau",
        "stars": 3,
        "ftmo_restricted": False,
        "avoid_before_min": 15,
        "avoid_after_min": 15,
        "guide_zh": "零售强于预期偏多、弱于预期偏空；看对照组（control group）。不在 FTMO 受限名单上。",
        "guide_en": "Stronger retail sales are bullish, weaker bearish; watch the control group. Not on the FTMO restricted list.",
    },
    "jolts": {
        "name_en": "JOLTS Job Openings",
        "name_zh": "JOLTS 职位空缺",
        "agency": "BLS",
        "stars": 3,
        "ftmo_restricted": False,
        "avoid_before_min": 15,
        "avoid_after_min": 15,
        "guide_zh": "职位空缺远高于预期 = 就业市场仍热，偏空；远低于预期偏多。不在 FTMO 受限名单上。",
        "guide_en": "Openings far above forecast signal a hot labour market (bearish); far below is bullish. Not FTMO-restricted.",
    },
}

FTMO_WINDOW_MIN = 2


def load_schedule(path: str | Path) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def build_events(schedule: dict) -> list[dict]:
    """Expand curated schedule rows into full event records (UTC based)."""
    events = []
    seen = set()
    for row in schedule["events"]:
        meta = EVENT_TYPES[row["type"]]  # KeyError = unknown type, fail loud
        date = datetime.strptime(row["date"], "%Y-%m-%d").date()
        hour, minute = (int(p) for p in row["time_et"].split(":"))
        start_et = datetime(date.year, date.month, date.day, hour, minute, tzinfo=ET)
        start_utc = start_et.astimezone(timezone.utc)
        key = (row["type"], start_utc.isoformat())
        if key in seen:
            raise ValueError(f"duplicate event: {key}")
        seen.add(key)
        avoid_start = start_utc - timedelta(minutes=meta["avoid_before_min"])
        avoid_end = start_utc + timedelta(minutes=meta["avoid_after_min"])
        event = {
            "id": f"{row['type']}-{start_utc.strftime('%Y%m%dT%H%M')}Z",
            "type": row["type"],
            "name_en": meta["name_en"],
            "name_zh": meta["name_zh"],
            "agency": meta["agency"],
            "period": row.get("period", ""),
            "stars": meta["stars"],
            "ftmo_restricted": meta["ftmo_restricted"],
            "start_utc": start_utc.isoformat().replace("+00:00", "Z"),
            "start_et": start_et.isoformat(),
            "start_kl": start_utc.astimezone(KL).isoformat(),
            "avoid_window": {
                "start_utc": avoid_start.isoformat().replace("+00:00", "Z"),
                "end_utc": avoid_end.isoformat().replace("+00:00", "Z"),
                "before_min": meta["avoid_before_min"],
                "after_min": meta["avoid_after_min"],
            },
            "guide_zh": meta["guide_zh"],
            "guide_en": meta["guide_en"],
        }
        if meta["ftmo_restricted"]:
            event["ftmo_window"] = {
                "start_utc": (start_utc - timedelta(minutes=FTMO_WINDOW_MIN))
                .isoformat()
                .replace("+00:00", "Z"),
                "end_utc": (start_utc + timedelta(minutes=FTMO_WINDOW_MIN))
                .isoformat()
                .replace("+00:00", "Z"),
                "before_min": FTMO_WINDOW_MIN,
                "after_min": FTMO_WINDOW_MIN,
            }
        events.append(event)
    events.sort(key=lambda e: e["start_utc"])
    return events


def _parse(iso: str) -> datetime:
    return datetime.fromisoformat(iso.replace("Z", "+00:00"))


def status_at(events: list[dict], at: datetime | None = None) -> dict:
    """Is `at` inside a no-trade window? Returns level + next event.

    level: "ftmo" (inside a restricted +-2min window),
           "avoid" (inside a volatility avoid window),
           "clear" (outside every window).
    """
    at = at or datetime.now(timezone.utc)
    if at.tzinfo is None:
        at = at.replace(tzinfo=timezone.utc)
    level = "clear"
    active = None
    for event in events:
        avoid = event["avoid_window"]
        if _parse(avoid["start_utc"]) <= at <= _parse(avoid["end_utc"]):
            level, active = "avoid", event
            ftmo = event.get("ftmo_window")
            if ftmo and _parse(ftmo["start_utc"]) <= at <= _parse(ftmo["end_utc"]):
                level = "ftmo"
                break
    upcoming = [e for e in events if _parse(e["avoid_window"]["end_utc"]) >= at]
    return {
        "at_utc": at.astimezone(timezone.utc).isoformat().replace("+00:00", "Z"),
        "level": level,
        "active_event": active,
        "next_event": upcoming[0] if upcoming else None,
    }

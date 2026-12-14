import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "mcp"))

from riskwindow import build_events, load_schedule, status_at  # noqa: E402

EVENTS = build_events(load_schedule(ROOT / "data" / "schedule.json"))
BY_ID = {e["id"]: e for e in EVENTS}


class ScheduleTest(unittest.TestCase):
    def test_events_sorted_and_unique(self):
        starts = [e["start_utc"] for e in EVENTS]
        self.assertEqual(starts, sorted(starts))
        self.assertEqual(len({e["id"] for e in EVENTS}), len(EVENTS))

    def test_ppi_dec_2026_kl_conversion(self):
        # 15 Dec 2026 08:30 EST = 13:30 UTC = 21:30 Kuala Lumpur.
        ppi = next(e for e in EVENTS if e["type"] == "ppi")
        self.assertEqual(ppi["start_utc"], "2026-12-15T13:30:00Z")
        self.assertEqual(ppi["start_kl"], "2026-12-15T21:30:00+08:00")
        self.assertFalse(ppi["ftmo_restricted"])  # PPI is NOT restricted
        self.assertNotIn("ftmo_window", ppi)

    def test_dst_summer_conversion(self):
        # Jul 2027 CPI: 08:30 EDT = 12:30 UTC = 20:30 KL (12h gap, not 13h).
        cpi = next(
            e for e in EVENTS
            if e["type"] == "cpi" and e["start_utc"].startswith("2027-07")
        )
        self.assertEqual(cpi["start_utc"], "2027-07-14T12:30:00Z")
        self.assertEqual(cpi["start_kl"], "2027-07-14T20:30:00+08:00")
        self.assertTrue(cpi["ftmo_restricted"])

    def test_ftmo_whitelist_only(self):
        restricted = {e["type"] for e in EVENTS if e["ftmo_restricted"]}
        self.assertEqual(
            restricted,
            {"fomc_decision", "fomc_minutes", "nfp", "cpi", "gdp_advance"},
        )

    def test_status_levels(self):
        # Inside CPI +-2min window -> ftmo; 10 min before -> avoid; else clear.
        cpi = next(e for e in EVENTS if e["type"] == "cpi")
        start = datetime.fromisoformat(cpi["start_utc"].replace("Z", "+00:00"))
        from datetime import timedelta

        self.assertEqual(status_at(EVENTS, start)["level"], "ftmo")
        self.assertEqual(
            status_at(EVENTS, start - timedelta(minutes=10))["level"], "avoid"
        )
        self.assertEqual(
            status_at(EVENTS, start - timedelta(hours=5))["level"], "clear"
        )

    def test_mcp_tools(self):
        import server

        listed = server.handle({"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
        names = {t["name"] for t in listed["result"]["tools"]}
        self.assertEqual(names, {"riskwindow_status", "riskwindow_next_events"})
        called = server.handle(
            {
                "jsonrpc": "2.0",
                "id": 2,
                "method": "tools/call",
                "params": {
                    "name": "riskwindow_status",
                    "arguments": {"at_iso": "2026-12-15T13:30:00Z"},
                },
            }
        )
        self.assertIn("avoid", called["result"]["content"][0]["text"])


if __name__ == "__main__":
    unittest.main()

import copy
import json
import tempfile
import unittest
from pathlib import Path

from triage import ROOT, parse_time, process, write_outputs


class TriageTests(unittest.TestCase):
    def setUp(self):
        self.data = json.loads((ROOT / "data/client-inbox.json").read_text(encoding="utf-8"))

    def rows(self, data=None, as_of=None):
        return {r["message_id"]: r for r in process(data or self.data, as_of)["messages"]}

    def test_all_messages_accounted_for_and_risky_requests_not_drafted(self):
        rows = self.rows()
        self.assertEqual(set(rows), {m["id"] for m in self.data["inbox"]})
        expected_drafts = {"m04", "m05", "m09", "m10", "m12", "m17", "m19", "m24"}
        self.assertEqual({mid for mid, row in rows.items() if row["draft"]}, expected_drafts)
        for mid in ("m03", "m08", "m11", "m13", "m20"):
            self.assertEqual(rows[mid]["decision"], "human_review")
        self.assertEqual(rows["m11"]["priority"], "urgent")
        self.assertEqual(rows["m06"]["team"], "accounts payable")
        self.assertEqual(rows["m16"]["decision"], "route_only")

    def test_ticket_matching_is_exact_and_does_not_invent_dates(self):
        rows = self.rows()
        self.assertIsNone(rows["m14"]["ticket"])  # four digits; do not guess
        self.assertEqual(rows["m21"]["ticket"], "SR-40160")  # valid but absent
        self.assertFalse(rows["m14"]["draft"])
        self.assertFalse(rows["m21"]["draft"])
        self.assertIn("12 December 2026, 14:00-17:00", rows["m05"]["draft"])
        self.assertIn("No visit date", rows["m10"]["draft"])
        self.assertIn("SR-40133", rows["m24"]["draft"])
        self.assertIn("14 December 2026", rows["m24"]["draft"])

    def test_repeat_emails_are_linked_without_suppressing_escalations(self):
        rows = self.rows()
        for mid in ("m07", "m15"):
            self.assertEqual(rows[mid]["related_message"], "m01")
            self.assertEqual(rows[mid]["decision"], "human_review")
            self.assertEqual(rows[mid]["priority"], "high")
        self.assertEqual(rows["m22"]["related_message"], "m12")
        self.assertEqual(rows["m22"]["decision"], "linked_followup")
        self.assertFalse(rows["m22"]["draft"])

    def test_stale_export_blocks_every_draft_on_monday(self):
        rows = self.rows(as_of=parse_time("2026-12-14T09:12:00+05:30"))
        self.assertFalse(any(r["draft"] for r in rows.values()))
        self.assertIn("stale", rows["m05"]["reason"])

    def test_same_day_visit_and_ambiguous_ids_hold_for_review(self):
        data = copy.deepcopy(self.data)
        data["inbox"] = [{"id": "x1", "received": "2026-12-11T16:40:00+05:30",
                          "subject": "Status", "body": "Status SR-40112 please"},
                         {"id": "x2", "received": "2026-12-11T16:41:00+05:30",
                          "subject": "Status", "body": "SR-40087 or SR-40099 please"}]
        rows = self.rows(data)
        self.assertFalse(rows["x1"]["draft"])
        self.assertIn("today or in the past", rows["x1"]["reason"])
        self.assertFalse(rows["x2"]["draft"])
        self.assertIsNone(rows["x2"]["ticket"])

    def test_sensitive_and_safety_content_overrides_valid_status_match(self):
        data = copy.deepcopy(self.data)
        data["inbox"] = [{"id": "x1", "received": "2026-12-11T16:40:00+05:30",
                          "subject": "Status", "body": "SR-40087, Aadhaar 1234 5678 9012"},
                         {"id": "x2", "received": "2026-12-11T16:41:00+05:30",
                          "subject": "Status", "body": "SR-40087, smoke from AC. Is it safe to use?"}]
        result = process(data)
        self.assertEqual([r["intent"] for r in result["messages"]], ["sensitive_data", "safety"])
        self.assertFalse(any(r["draft"] for r in result["messages"]))
        self.assertNotIn("1234 5678 9012", json.dumps(result))

    def test_output_files_are_written_for_all_messages(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            result = process(self.data)
            write_outputs(result, out)
            self.assertEqual(json.loads((out / "review.json").read_text())["total"], 24)
            self.assertEqual((out / "review.html").read_text().count("<tr data-decision="), 24)
            self.assertTrue((out / "review.csv").is_file())

    def test_duplicate_ticket_records_fail_closed(self):
        data = copy.deepcopy(self.data)
        data["open_tickets_export"]["tickets"].append(data["open_tickets_export"]["tickets"][0])
        with self.assertRaises(ValueError):
            process(data)


if __name__ == "__main__":
    unittest.main()

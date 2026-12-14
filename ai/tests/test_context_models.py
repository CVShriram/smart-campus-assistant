"""Unit tests for the AI context contract and output schema."""

from __future__ import annotations

import unittest

from ai.context import build_context, context_stats
from ai.models import AskResult, ContextError


class ContextTests(unittest.TestCase):
    def _rows(self):
        return {
            "profile": {
                "user_id": "u-1",
                "name": "Aarav Sharma",
                "email": "should-not-survive@example.test",
                "password_hash": "should-not-survive",
                "year": "3",
                "department": "CSE",
                "skills": [f"Skill{i}" for i in range(15)],
                "interests": ["hackathons"],
            },
            "deadlines": [
                {"id": "d1", "title": "Exam", "type": "exam", "due_at": "2026-12-17T09:00:00Z", "status": "open", "urgency": {"value": 7.4}},
                {"id": "d2", "title": "Done thing", "type": "assignment", "due_at": "2026-12-10T09:00:00Z", "status": "done"},
                {"id": "d3", "title": "No date", "type": "assignment", "status": "open"},
                {"id": "d4", "title": "Also no id", "type": "assignment", "due_at": "2026-12-19T09:00:00Z"},
            ]
            + [
                {"id": f"x{i}", "title": f"Extra {i}", "type": "assignment", "due_at": f"2026-12-{20 + i:02d}T09:00:00Z"}
                for i in range(1, 12)
            ],
            "events": [
                {"id": "e1", "title": "Low", "starts_at": "2026-12-20T10:00:00Z", "score": 10, "required_skills": ["Python"], "reasons": ["r"]},
                {"id": "e2", "title": "High", "starts_at": "2026-12-18T10:00:00Z", "score": 90, "required_skills": ["React"]},
            ],
            "opportunities": [
                {"id": "o1", "title": "Opp", "kind": "internship", "deadline_at": "2026-12-22T23:59:00Z", "score": 55},
            ],
        }

    def test_pii_is_stripped_and_rows_are_bounded(self):
        bundle = build_context(self._rows())
        prompt = bundle.to_prompt_json()
        self.assertNotIn("should-not-survive", prompt)
        self.assertNotIn("example.test", prompt)
        self.assertEqual(len(bundle.profile.skills), 12)
        self.assertLessEqual(len(bundle.deadlines), 8)

    def test_invalid_deadlines_are_dropped_not_crashing(self):
        bundle = build_context(self._rows())
        titles = [d.title for d in bundle.deadlines]
        self.assertNotIn("Done thing", titles)
        self.assertNotIn("No date", titles)
        self.assertGreater(bundle.rows_dropped, 0)
        self.assertEqual(bundle.deadlines[0].title, "Exam")  # earliest date survives
        self.assertEqual(bundle.deadlines[0].date, "2026-12-17")

    def test_catalogue_is_ordered_by_backend_score(self):
        bundle = build_context(self._rows())
        self.assertEqual(bundle.events[0].title, "High")
        self.assertEqual(bundle.events[1].title, "Low")

    def test_missing_profile_or_user_id_raises(self):
        with self.assertRaises(ContextError):
            build_context({})
        with self.assertRaises(ContextError):
            build_context({"profile": {"name": "No id"}})
        with self.assertRaises(ContextError):
            build_context([])  # type: ignore[arg-type]

    def test_citation_index_covers_every_row(self):
        bundle = build_context(self._rows())
        index = bundle.citation_index()
        self.assertIn("deadline:d1", index)
        self.assertIn("event:e2", index)
        self.assertIn("opportunity:o1", index)
        self.assertIn("profile:u-1", index)

    def test_stats_have_no_row_content(self):
        bundle = build_context(self._rows())
        stats = context_stats(bundle)
        self.assertEqual(stats["deadlines"], len(bundle.deadlines))
        self.assertNotIn("Exam", str(stats))
        self.assertGreater(stats["context_tokens_est"], 0)


class AskResultTests(unittest.TestCase):
    def test_api_shape_and_labels(self):
        result = AskResult(answer_text="Hello", mode="fallback", fallback_reason="no_api_key")
        payload = result.to_api()
        self.assertEqual(
            set(payload),
            {"answer_text", "mode", "citations", "cards", "why_you", "meta"},
        )
        self.assertEqual(payload["meta"]["label"], "offline answer")
        self.assertEqual(AskResult(answer_text="x", mode="live").to_api()["meta"]["label"], "live answer")
        self.assertEqual(AskResult(answer_text="x", mode="cached").to_api()["meta"]["label"], "cached answer")

    def test_invalid_mode_and_missing_fallback_reason(self):
        with self.assertRaises(ValueError):
            AskResult(answer_text="x", mode="magic")
        result = AskResult(answer_text="x", mode="fallback")
        self.assertEqual(result.fallback_reason, "unspecified")


if __name__ == "__main__":
    unittest.main()

from contextlib import redirect_stderr
import io
import json
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import review_astra

class AstraPacketTests(unittest.TestCase):
    def test_blind_packet_has_only_current_problem(self):
        packet = review_astra.packet_for("Only the current problem.", [], [], "medium")
        self.assertFalse(packet["store"])
        self.assertEqual(packet["model"], "gpt-6.2-astra")
        self.assertEqual(packet["input"], [{"role": "user", "content": "Only the current problem."}])

    def test_followup_preserves_roles_and_order(self):
        history = [{"brief": "Prior evidence.", "answer": "Prior finding."}]
        packet = review_astra.packet_for("New observation.", [], history, "medium")
        self.assertEqual([m["role"] for m in packet["input"]], ["user", "assistant", "user"])
        self.assertEqual(packet["input"][-1]["content"], "New observation.")

    def test_new_blind_review_starts_new_history_branch(self):
        def artifact(name, followup, brief):
            row = dict(status="completed", model="gpt-6.2-astra", brief=brief, answer="Result.", followup=followup)
            return SimpleNamespace(name=name, read_bytes=lambda: json.dumps(row).encode())
        old = artifact("001.response.json", False, "Prior branch.")
        fresh = artifact("002.response.json", False, "Fresh branch.")
        resumed = artifact("003.response.json", True, "Fresh update.")
        fake = SimpleNamespace(glob=lambda _: [old, fresh, resumed])
        self.assertEqual([r["brief"] for r in review_astra.recent_history(fake)],
                         ["Fresh branch.", "Fresh update."])

    def test_packet_rejects_credential_shape(self):
        example = "sk-" + "proj-" + "Z" * 36
        with self.assertRaisesRegex(ValueError, "Credential-shaped"):
            review_astra.packet_for(example, [], [], "medium")

    def test_incomplete_response_is_not_usable(self):
        record = {"status": "incomplete", "model": "gpt-6.2-astra",
                  "incomplete_details": {"reason": "max_output_tokens"}}
        data = json.dumps({"type": "response.incomplete", "response": record}).encode()
        result = review_astra.terminal_response(io.BytesIO(b"data: " + data + b"\n"))
        with self.assertRaisesRegex(RuntimeError, "incomplete"):
            review_astra.validate_answer(result, "medium")

class AstraSessionTests(unittest.TestCase):
    def artifact(self, index, problem, brief, followup=False):
        row = {
            "status": "completed",
            "model": review_astra.MODEL,
            "problem": problem,
            "brief": brief,
            "answer": "Review of " + brief,
            "followup": followup,
            "decisions": {"summary": "Opening rules and measured facts."},
        }
        return SimpleNamespace(name=f"{index:02}.response.json", read_bytes=lambda: json.dumps(row).encode())

    def directory(self, *rows):
        return SimpleNamespace(glob=lambda _: rows)

    def test_opening_includes_all_five_and_the_full_rules(self):
        brief = "Synthetic intake.\n" + "\n".join(f"## {p}\nData for {p}." for p in review_astra.PROBLEMS)
        packet, prior_turns = review_astra.session_packet(self.directory(), "ALL", brief, [], False, "medium")
        self.assertIn(review_astra.read_text(review_astra.ROOT / review_astra.OPENING_CONTEXT[0]),
                      packet["instructions"])
        self.assertEqual(packet["input"], [{"role": "user", "content": brief}])
        self.assertEqual(prior_turns, 0)
        self.assertEqual(packet["text"]["format"]["type"], "json_schema")
        with self.assertRaisesRegex(ValueError, "heading"):
            review_astra.session_packet(self.directory(), "ALL", brief.replace("## D", "## B"),
                                        [], False, "medium")

    def test_focused_review_requires_shared_opening_and_starts_blind(self):
        opening = self.artifact(1, "ALL", "Intake recommendations.")
        previous = self.artifact(2, "B", "Prior B preference.")
        packet, prior_turns = review_astra.session_packet(self.directory(opening, previous),
                                                         "B", "Neutral B evidence.", [], False, "medium")
        self.assertIn("Opening rules and measured facts.", packet["instructions"])
        self.assertNotIn("Intake recommendations.", json.dumps(packet))
        self.assertNotIn("Prior B preference.", json.dumps(packet))
        self.assertEqual(prior_turns, 0)
        with self.assertRaisesRegex(FileNotFoundError, "ALL opening"):
            review_astra.session_packet(self.directory(previous), "B", "Evidence.", [], False, "medium")
        with self.assertRaisesRegex(ValueError, "already has an opening"):
            review_astra.session_packet(self.directory(opening), "ALL", "New.", [], False, "medium")

    def test_session_followup_only_replays_recent_turns_for_that_problem(self):
        rows = [
            self.artifact(1, "ALL", "Intake."),
            self.artifact(2, "B", "B old history."),
            self.artifact(3, "B", "B new blind review."),
            self.artifact(4, "C", "C evidence."),
            self.artifact(5, "B", "B second round.", followup=True),
            self.artifact(6, "D", "D evidence."),
        ]
        packet, prior_turns = review_astra.session_packet(self.directory(*rows), "B", "B update.",
                                                         [], True, "medium")
        self.assertEqual(prior_turns, 2)
        self.assertEqual([m["content"] for m in packet["input"]], [
            "B new blind review.", "Review of B new blind review.",
            "B second round.", "Review of B second round.", "B update.",
        ])

    def test_decisions_route_opening_and_reject_duplicate_or_wrong_problems(self):
        reviews = [{"problem": p, **dict.fromkeys(review_astra.REVIEW_FIELDS, "Evidence and action.")}
                   for p in review_astra.PROBLEMS]
        answer = {"summary": "Opening rules.", "reviews": reviews}
        self.assertEqual(review_astra.session_decisions(json.dumps(answer), "ALL"), answer)
        self.assertEqual(review_astra.session_decisions(json.dumps(dict(answer, reviews=reviews[1:2])), "B")
                         ["reviews"][0]["problem"], "B")
        for invalid in (reviews[1:], [*reviews[:-1], reviews[0]], [reviews[0]]):
            with self.assertRaisesRegex(ValueError, "exactly the requested problems"):
                review_astra.session_decisions(json.dumps(dict(answer, reviews=invalid)), "ALL")
        with self.assertRaisesRegex(ValueError, "exactly the requested problems"):
            review_astra.session_decisions(json.dumps(dict(answer, reviews=reviews[0:1])), "B")

    def test_changed_preview_never_sends(self):
        brief = review_astra.ROOT / "examples" / "Astra五题开场模拟.md"
        arguments = [
            "review_astra.py", "--round", "unit-test", "--session", "--problem", "ALL",
            "--brief", str(brief), "--send", "--expected-sha256", "0" * 64,
        ]
        with patch.object(sys, "argv", arguments), patch.object(review_astra, "send") as send:
            with self.assertRaises(SystemExit), redirect_stderr(io.StringIO()) as error:
                review_astra.main()
            self.assertIn("differs from its approved preview", error.getvalue())
            send.assert_not_called()

if __name__ == "__main__":
    unittest.main()

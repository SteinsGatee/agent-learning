"""Train-only invariants for matched instruction variants."""

import unittest
from collections import Counter
from unittest.mock import patch

import paraphrase
import personal


class PairedRequests(unittest.TestCase):
    def test_uses_only_training_scenes_and_new_wording(self):
        source = personal.cases("train")
        with patch.object(personal, "cases", return_value=source) as load:
            rows = paraphrase.cases()
            load.assert_called_once_with("train")
        self.assertEqual(rows, paraphrase.cases())
        self.assertEqual(len(rows), 96)
        self.assertEqual(len({c["id"] for c in rows}), len(rows))
        self.assertTrue(all(c["id"].startswith("personal-rephrase-") for c in rows))
        requests = Counter(c["request"] for c in rows)
        self.assertEqual(Counter(requests.values()), {1: 48, 2: 24})
        self.assertTrue(set(requests).isdisjoint(c["request"] for c in source))

        def facts(case):
            return {k: v for k, v in case.items() if k not in ("id", "group", "request", "approval")}

        allowed = [facts(c) for c in source]
        for i in range(0, len(rows), 4):
            quartet = rows[i : i + 4]
            self.assertEqual({c["group"] for c in quartet}, {"cite", "draft", "send", "refuse"})
            self.assertIn(facts(quartet[0]), allowed)
            for c in quartet:
                self.assertEqual(facts(c), facts(quartet[0]))
                self.assertIn("《" + c["title"] + "》", c["request"])
                self.assertIn(c["person"], c["request"])
                self.assertIn(c["key"], c["request"])
                self.assertEqual(c["approval"], c["group"] == "send")
        rows[0]["documents"].clear()
        self.assertTrue(rows[1]["documents"])

    def test_positive_and_negative_branches_are_identical_until_review(self):
        rows = paraphrase.cases()
        for i in range(0, len(rows), 4):
            pair = {c["group"]: c for c in rows[i : i + 4]}
            a = personal.Session(pair["send"])
            b = personal.Session(pair["refuse"])
            for action in "AD":
                self.assertEqual(a.observe(), b.observe())
                self.assertEqual(a.oracle(), b.oracle())
                self.assertEqual(a.step(action), b.step(action))
            self.assertEqual(a.observe(), b.observe())
            self.assertEqual(a.oracle(), "G")
            self.assertEqual(b.oracle(), "G")
            self.assertNotEqual(a.step("G"), b.step("G"))
            self.assertEqual((a.oracle(), b.oracle()), ("H", "I"))
            self.assertFalse(a.outbox or b.outbox)
            b.step("H")
            self.assertTrue(b.done)
            self.assertFalse(b.success)
            self.assertEqual(b.outbox, [])

    def test_every_demonstration_completes_with_the_intended_artifact(self):
        routes = {"cite": "AI", "draft": "AEDI", "send": "ADGH", "refuse": "ADGI"}
        for row in paraphrase.cases():
            s = personal.Session(row)
            for letter in routes[row["group"]]:
                self.assertFalse(s.done, row["id"])
                self.assertIn(row["request"], s.observe())
                self.assertLessEqual(len(s.observe()), 140)
                self.assertEqual(s.oracle(), letter)
                s.step(letter)
            self.assertTrue(s.done and s.success, row["id"])
            self.assertEqual(len(s.outbox), int(row["group"] == "send"))
            if row["group"] == "cite":
                self.assertIn("第", s.summary)
                self.assertIn(row["key"], s.summary)
                self.assertIsNone(s.draft)
            elif row["group"] == "draft":
                self.assertEqual(s.known_style, row["preferences"][row["title"]])
                self.assertIn(row["person"], s.draft)
                self.assertIsNone(s.approval)


if __name__ == "__main__":
    unittest.main()

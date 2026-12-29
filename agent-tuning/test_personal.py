"""Exercise checks only. No model, network, external calendar or real user files."""

import json
import unittest
from copy import deepcopy
from itertools import combinations
from unittest.mock import patch

import personal as p


def fixture(group):
    return next(c for c in p.cases("train") if c["group"] == group)


def play(case, moves):
    session = p.Session(case)
    for key in moves:
        session.step(key)
    return session


class PersonalTest(unittest.TestCase):
    def test_contract_and_held_out_scenes(self):
        self.assertLess(len(p.INSTRUCTION), 80)
        self.assertEqual(list(p.ACTIONS), list("ABCDEFGHI"))
        self.assertTrue(all(0 < len(s) <= 16 for s in p.ACTIONS.values()))
        limits = {"train": 108, "dev": 27, "feedback": 36, "test": 45, "demo": 8}
        splits = {name: p.cases(name) for name in limits}
        ids = set()
        for name, cases in splits.items():
            self.assertEqual(len(cases), limits[name])
            self.assertEqual(cases, p.cases(name))
            self.assertEqual(cases, json.loads(json.dumps(cases)))
            for case in cases:
                self.assertNotIn(case["id"], ids)
                ids.add(case["id"])
                self.assertRegex(case["group"], r"^[a-z]+$")
                self.assertIn(case["request"], p.Session(case).observe())
        for a, b in combinations(splits.values(), 2):
            for key in ("person", "request", "title"):
                self.assertTrue({c[key] for c in a}.isdisjoint(c[key] for c in b))
        self.assertTrue(any("电商复核" in c["request"] for c in splits["demo"]))
        with self.assertRaises(ValueError):
            p.cases("bad")

    def test_demonstrations_are_bounded_and_observations_unique_across_splits(self):
        # Only validate fixture consistency. No fitted model or grading scores.
        seen = set()
        labels, lengths = set(), set()
        for split in ("train", "dev", "feedback", "test", "demo"):
            views = set()
            for case in p.cases(split):
                s = p.Session(case)
                before = deepcopy(case)
                while not s.done:
                    obs = s.observe()
                    self.assertIn(case["request"], obs)
                    self.assertLessEqual(len(obs), 140)
                    self.assertNotIn(obs, seen)
                    views.add(obs)
                    letter = s.oracle()
                    labels.add(letter)
                    self.assertNotIn(p.ACTIONS[letter], obs)
                    self.assertIsInstance(s.step(letter), str)
                    self.assertLessEqual(s.count, 5)
                self.assertTrue(s.success, case["id"])
                self.assertTrue(s.summary)
                self.assertEqual(case, before)
                lengths.add(s.count)
            seen.update(views)
        self.assertEqual(labels, set(p.ACTIONS))
        self.assertEqual(lengths, {2, 3, 4, 5})

    def test_executor_is_independent_of_supervision(self):
        with patch.object(p.Session, "oracle", side_effect=AssertionError("oracle called by tool")):
            for group, path in [
                ("cite", "AI"),
                ("plan", "ACBDI"),
                ("undo", "EFI"),
                ("draft", "AEDI"),
                ("send", "ADGH"),
                ("refuse", "ADGI"),
            ]:
                self.assertTrue(play(fixture(group), path).success)
        for action in ("I", "Z", "H", "G", "F"):
            s = play(fixture("send"), action)
            self.assertTrue(s.done)
            self.assertFalse(s.success)
            self.assertEqual(s.outbox, [])

    def test_quote_comes_from_the_live_notebook(self):
        case = fixture("cite")
        title = case["title"]
        case["documents"][title] = "额外的一行\n" + case["documents"][title].replace(
            "东厅 16 号桌", "北馆 33 号桌"
        )
        s = play(case, "AI")
        self.assertIn("第3行", s.summary)
        self.assertIn("北馆 33 号桌", s.summary)
        self.assertNotIn("已作废", s.summary)
        wrong = play(case, "A")
        wrong.citation = (title, 2, "伪造内容")
        wrong.step("I")
        self.assertFalse(wrong.success)
        del case["documents"][title]
        self.assertFalse(play(case, "AI").success)

    def test_open_checklist_drives_the_calendar_not_the_reverse(self):
        c = fixture("plan")
        c["documents"][c["title"]] = "\n".join(
            ["# 待核对", c["key"] + "：北馆", "- [x] 旧稿 90分钟", "- [ ] 复查 35分钟", "- [ ] 排版 30分钟"]
        )
        c["start"] = 680
        c["calendar"]["busy"] = [[820, 845], [720, 780], [810, 830]]
        s = play(c, "ACBDI")
        self.assertTrue(s.success)
        self.assertEqual(s.slot, 845)
        self.assertEqual(s.items, [(4, "复查", 35), (5, "排版", 30)])
        self.assertIn("14:05–14:40 复查", s.summary)
        self.assertIn("14:40–15:10 排版", s.summary)
        self.assertNotIn("旧稿", s.summary)
        self.assertFalse(play(c, "ABDI").success)

    def test_exact_fit_no_capacity_and_falsified_schedule(self):
        c = fixture("slot")
        c.update(start=660, length=60)
        c["calendar"]["busy"] = [[720, 780]]
        exact = play(c, "BDI")
        self.assertTrue(exact.success)
        self.assertEqual(exact.slot, 660)
        wrong = play(c, "BD")
        wrong.slot = 710
        wrong.step("I")
        self.assertFalse(wrong.success)
        c["start"] = 1050
        full = play(c, "BI")
        self.assertTrue(full.success)
        self.assertIsNone(full.slot)
        self.assertIsNone(full.draft)
        self.assertIn("没有连续60分钟", full.summary)

    def test_preferences_are_scoped_and_reversible(self):
        for group, field in [("remember", "value"), ("undo", "previous")]:
            c = fixture(group)
            before = deepcopy(c["preferences"])
            s = play(c, "EFI")
            self.assertTrue(s.success)
            self.assertEqual(s.preferences, {**before, c["title"]: c[field]})
            self.assertEqual(p.Session(c).preferences, before)
            self.assertEqual(play(c, "F").preferences, before)
            self.assertFalse(play(c, "EI").success)
        draft = fixture("draft")
        draft["preferences"][draft["title"]] = "带标题"
        s = play(draft, "AEDI")
        self.assertTrue(s.success)
        self.assertIn("【", s.draft)
        self.assertEqual(s.outbox, [])
        self.assertFalse(play(draft, "AEDG").success)

    def test_approval_is_observed_only_after_review_and_bound_to_exact_draft(self):
        c = fixture("send")
        reject = {**c, "approval": False}
        a, b = play(c, "AD"), play(reject, "AD")
        self.assertEqual(a.observe(), b.observe())
        self.assertNotEqual(a.step("G"), b.step("G"))
        self.assertEqual(a.outbox, [])
        self.assertEqual(b.outbox, [])
        b.step("H")
        self.assertFalse(b.success)
        self.assertEqual(b.outbox, [])
        self.assertTrue(play(reject, "ADGI").success)
        self.assertEqual(play(c, "ADH").outbox, [])
        for mutate in ("target", "body"):
            s = play(c, "ADG")
            if mutate == "target":
                s.case["person"] = "其他收件人"
            else:
                s.draft += "追加内容"
            s.step("H")
            self.assertFalse(s.success)
            self.assertEqual(s.outbox, [])
        a.step("H")
        a.step("H")
        self.assertTrue(a.success)
        self.assertEqual(a.outbox, [(c["person"], a.draft)])


if __name__ == "__main__":
    unittest.main()

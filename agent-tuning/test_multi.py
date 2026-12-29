"""Tests for the local-only collaboration environment. No model is used here."""

from collections import Counter
from copy import deepcopy
import json
from threading import get_ident
import unittest
from unittest.mock import patch

import multi


def payments(target=3194):
    return {
        "id": "example-cash",
        "group": "cash",
        "request": "核对茶具回款。",
        "target": target,
        "source": {"items": [[2, 1599], [1, 600]], "discount": 205, "refund": 399},
        "log": [["L1", 1700], ["L2", 1800], ["L3", -399]],
        "receipt": {"row": "L2", "recorded": 1800, "value": 1893},
    }


def timings(target=19):
    values = list(range(1, 20)) + [200]
    return {
        "id": "example-speed",
        "group": "speed",
        "request": "核对 P95 首屏延迟。",
        "target": target,
        "source": {"percentile": 95, "durations": values[::-1]},
        "log": [[str(i), 5000, 5000 + ms] for i, ms in enumerate(values)],
        "receipt": None,
    }


def play(case, actions):
    session = multi.Session(case)
    for action in actions:
        session.step(action)
    return session


class Schema(unittest.TestCase):
    def test_interface_and_split_identity(self):
        self.assertLess(len(multi.INSTRUCTION), 80)
        self.assertTrue(5 <= len(multi.ACTIONS) <= 9)
        self.assertEqual(list(multi.ACTIONS), list("ABCDEFGHI"[: len(multi.ACTIONS)]))
        self.assertTrue(all(0 < len(s) <= 16 for s in multi.ACTIONS.values()))
        ids, requests, views = set(), set(), set()
        lengths = {"train": 96, "dev": 24, "feedback": 36, "test": 48, "demo": 6}
        for split, count in lengths.items():
            samples = multi.cases(split)
            self.assertEqual(samples, multi.cases(split))
            self.assertEqual(samples, json.loads(json.dumps(samples)))
            self.assertEqual(len(samples), count)
            batch = set()
            for case in samples:
                self.assertNotIn(case["id"], ids)
                self.assertNotIn(case["request"], requests)
                ids.add(case["id"])
                requests.add(case["request"])
                self.assertNotIn("oracle", case)
                self.assertNotIn("label", case)
                self.assertNotIn("answer", case)
                session = multi.Session(case)
                while not session.done:
                    view = session.observe()
                    self.assertIn(case["request"], view)
                    self.assertLessEqual(len(view), 140)
                    batch.add(view)
                    response = session.step(session.oracle())
                    self.assertIsInstance(response, str)
                    self.assertLessEqual(session.attempts, 5)
                self.assertTrue(session.success)
                self.assertIsNotNone(session.report)
            self.assertTrue(views.isdisjoint(batch), "cross-split observation overlap")
            views.update(batch)
        self.assertEqual(len(ids), sum(lengths.values()))

    def test_training_has_all_outcomes_and_both_workflows(self):
        outcomes = Counter()
        actions = set()
        lengths = set()
        for case in multi.cases("train"):
            session = multi.Session(case)
            while not session.done:
                letter = session.oracle()
                actions.add(letter)
                session.step(letter)
            outcomes[case["group"], session.report["outcome"]] += 1
            lengths.add(session.attempts)
        self.assertEqual(lengths, {3, 4, 5})
        self.assertEqual(actions, set(multi.ACTIONS))
        self.assertEqual(len(outcomes), 6)
        self.assertEqual(set(outcomes.values()), {16})


class Evidence(unittest.TestCase):
    def test_money_is_integer_and_repair_is_scoped(self):
        case = payments()
        before = deepcopy(case)
        s = play(case, "AC")
        self.assertEqual([r.value for r in s.evidence], [3194, 3101])
        self.assertEqual(s.stage, "disputed")
        s.step("D")
        self.assertEqual(s.case["log"], [["L1", 1700], ["L2", 1893], ["L3", -399]])
        self.assertEqual(s.stage, "updated")
        s.step("C")
        self.assertIn("正好等于", s.observe())
        s.step("E")
        self.assertTrue(s.success)
        self.assertEqual(case, before)
        self.assertEqual(s.report["value"], 3194)
        self.assertEqual(s.report["unit"], "分")
        self.assertIn("31.94元", s.summary)
        self.assertEqual(play(payments(3195), "ACDCF").report["outcome"], "需整改")

    def test_workers_really_read_on_different_threads(self):
        seen = set()

        def watch(reader):
            def wrapped(*args):
                seen.add(get_ident())
                return reader(*args)

            return wrapped

        with patch.object(multi, "_read_source", watch(multi._read_source)), patch.object(
            multi, "_read_log", watch(multi._read_log)
        ):
            s = play(payments(), "A")
        self.assertEqual(len(seen), 2)
        self.assertNotIn(get_ident(), seen)
        self.assertNotEqual(s.evidence[0].value, s.evidence[1].value)

    def test_nearest_rank_is_not_the_slowest_sample(self):
        s = play(timings(), "BCE")
        self.assertTrue(s.success)
        self.assertEqual(s.report["value"], 19)
        self.assertEqual(s.report["unit"], "毫秒")
        self.assertEqual(play(timings(18), "BCF").report["outcome"], "需整改")
        odd = timings()
        odd["source"]["durations"].append(200)
        odd["log"].append(["21", 9900, 10100])
        self.assertEqual(play(odd, "BCF").report["value"], 200)

    def test_observer_cannot_see_unread_voucher_or_future_result(self):
        hidden = payments()
        hidden["receipt"] = None
        left, right = multi.Session(payments()), multi.Session(hidden)
        for step in "ACD":
            self.assertEqual(left.observe(), right.observe())
            left.step(step)
            right.step(step)
        self.assertNotEqual(left.observe(), right.observe())

    def test_missing_superseded_and_unreconciled_records_go_to_human(self):
        for ticket in [
            None,
            {"row": "L2", "recorded": 1701, "value": 1893},
            {"row": "wrong", "recorded": 1800, "value": 1893},
        ]:
            c = payments()
            c["receipt"] = ticket
            s = play(c, "ACDG")
            self.assertTrue(s.success)
            self.assertIsNone(s.report["value"])
            self.assertEqual(s.report["outcome"], "人工待核")
            self.assertEqual(s.case["log"], c["log"])
        c = payments()
        c["receipt"]["value"] += 1
        s = play(c, "ACDCG")
        self.assertTrue(s.success)
        self.assertIn("0.01元", s.summary)
        self.assertNotEqual(*[record["value"] for record in s.report["evidence"]])


class Boundaries(unittest.TestCase):
    def test_executor_does_not_call_oracle_or_use_group_as_decision(self):
        c = payments()
        c["group"] = "arbitrary"
        c["label"] = "G"
        c["oracle"] = "F"
        with patch.object(multi.Session, "oracle", side_effect=AssertionError("label leak")):
            self.assertTrue(play(c, "ACDCE").success)
            self.assertTrue(play(timings(), "BCE").success)

    def test_unchecked_or_wrong_terminal_decisions_never_create_reports(self):
        for case, path in [
            (payments(), "E"),
            (payments(), "AE"),
            (payments(), "ACE"),
            (payments(), "ACDE"),
            (payments(), "ACG"),
            (payments(), "ACDCF"),
            (timings(), "BCG"),
            (timings(10), "BCE"),
            (timings(), "?"),
        ]:
            with self.subTest(path=path):
                s = play(case, path)
                self.assertTrue(s.done)
                self.assertFalse(s.success)
                self.assertIsNone(s.report)

    def test_recoverable_misrouting_budget_and_terminal_immutability(self):
        self.assertTrue(play(payments(), "BACDCE").success)
        self.assertTrue(play(timings(), "AAAAABCE").success)
        exhausted = play(payments(), "CCCCCCCC")
        self.assertTrue(exhausted.done)
        self.assertFalse(exhausted.success)
        self.assertEqual(exhausted.attempts, 8)
        s = play(payments(), "ACDCE")
        snapshot = deepcopy(s.report)
        self.assertEqual(s.step("G"), s.summary)
        self.assertEqual(s.report, snapshot)
        self.assertEqual(s.attempts, 5)


if __name__ == "__main__":
    unittest.main()

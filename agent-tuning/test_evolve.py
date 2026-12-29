"""Offline behavioral checks. Run with python -m unittest test_evolve."""

import json
import unittest
from collections import Counter
from dataclasses import replace
from unittest.mock import patch

import evolve as env

SIZES = {"train": 120, "dev": 24, "feedback": 36, "test": 48, "demo": 6}


def advance_to_gate(session):
    """Run only on public evidence; deliberately stop before the hidden suite."""
    while not session.done:
        action = session.oracle()
        if action == "H":
            return
        session.step(action)
    raise AssertionError("unexpected stop before independent review")


class CorpusTests(unittest.TestCase):
    def test_contract_and_disjoint_splits(self):
        self.assertLess(len(env.INSTRUCTION), 80)
        self.assertEqual(list(env.ACTIONS), list("ABCDEFGHI"))
        self.assertTrue(all(0 < len(desc) <= 16 for desc in env.ACTIONS.values()))
        seen = {key: set() for key in ("id", "request", "item", "amount", "observation")}
        for split, count in SIZES.items():
            batch = env.cases(split)
            self.assertEqual(len(batch), count)
            self.assertEqual(batch, env.cases(split))
            self.assertEqual(batch, json.loads(json.dumps(batch)))
            self.assertEqual(len({case["id"] for case in batch}), count)
            self.assertEqual(len({case["request"] for case in batch}), count)
            current = {key: set() for key in seen}
            for case in batch:
                for key in ("id", "request", "item"):
                    current[key].add(case[key])
                current["amount"].add(case["spec"]["minimum"])
                episode = env.Session(case)
                while not episode.done:
                    observation = episode.observe()
                    self.assertIn(case["request"], observation)
                    self.assertLessEqual(len(observation), 140)
                    current["observation"].add(observation)
                    action = episode.oracle()
                    self.assertIn(action, env.ACTIONS)
                    message = episode.step(action)
                    self.assertIsInstance(message, str)
                    self.assertIn(message, episode.observe())
                    self.assertLessEqual(episode.steps, 8)
                self.assertTrue(episode.success, (split, case["id"]))
                self.assertTrue(3 <= episode.steps <= 6)
                self.assertEqual(episode.gate_runs, 1)
            for key in seen:
                self.assertTrue(seen[key].isdisjoint(current[key]), (key, split))
                seen[key].update(current[key])
        with self.assertRaises(ValueError):
            env.cases("typo")

    def test_training_coverage_and_live_policy_behavior(self):
        actions, outcomes = Counter(), Counter()
        for case in env.cases("train"):
            session = env.Session(case)
            original = session.installed
            while not session.done:
                action = session.oracle()
                actions[action] += 1
                session.step(action)
                if not session.done:
                    self.assertEqual(original, session.installed)
            outcomes[action] += 1
            self.assertTrue(session.success)
            if action == "G":
                self.assertEqual(session.candidate, original)
                self.assertEqual(session.installed, original)
                continue
            # Probe deployed behavior on new, independently labelled baskets.
            rule = session.installed
            spec = case["spec"]
            for delta in (-4, -1, 0, 1, 3, 20):
                for voucher in (0, 1, 3, 20):
                    for local in (False, True):
                        for special in (False, True):
                            order = env.Order(spec["minimum"] + delta, voucher, local, special)
                            relative = delta - (voucher if spec["after_coupon"] else 0)
                            qualifies = relative > 0 or (relative == 0 and spec["inclusive"])
                            expected = qualifies and not special and (local or not spec["local_only"])
                            self.assertEqual(rule.accepts(order), expected)
        self.assertEqual(set(actions), set(env.ACTIONS))
        self.assertEqual(outcomes, {"I": 100, "G": 20})
        self.assertEqual(sum(actions.values()), 540)


class ReleaseTests(unittest.TestCase):
    def test_executor_accepts_a_different_valid_patch_order_without_oracle(self):
        case = env.cases("demo")[4]
        session = env.Session(case)
        start = session.installed
        with patch.object(env.Session, "oracle", side_effect=AssertionError("teacher leaked")):
            # Destination first, then coupon treatment, then the monetary threshold.
            session.step("A")
            before = sum(session.results)
            for letter in "EDB":
                session.step(letter)
                self.assertGreater(sum(session.results), before)
                before = sum(session.results)
                self.assertEqual(session.installed, start)
            self.assertTrue(all(session.results))
            session.step("H")
            self.assertFalse(session.done)
            self.assertEqual(session.installed, start)
            session.step("I")
        self.assertTrue(session.done and session.success)
        self.assertNotEqual(session.installed, start)
        self.assertEqual(session.installed, env.Rule(**case["spec"]))

    def test_public_regression_requires_undo_then_can_recover(self):
        session = env.Session(env.cases("demo")[0])
        session.step("A")
        original, baseline = session.candidate, session.results
        session.step("C")
        self.assertNotEqual(session.candidate, original)
        self.assertTrue(any(old and not new for old, new in zip(baseline, session.results)))
        self.assertEqual(session.oracle(), "G")
        rejected = session.candidate
        session.step("B")
        self.assertEqual(session.candidate, rejected)
        session.step("G")
        self.assertEqual(session.candidate, original)
        self.assertEqual(session.results, baseline)
        self.assertFalse(session.done)
        while not session.done:
            session.step(session.oracle())
        self.assertTrue(session.success)

    def test_public_improvement_never_reads_independent_orders(self):
        with patch.object(env, "_sealed_orders", side_effect=AssertionError("held-out data accessed")):
            session = env.Session(env.cases("demo")[4])
            session.step("A")
            session.step("H")  # Still has public failures.
            self.assertEqual(session.gate_runs, 0)
            advance_to_gate(session)
            self.assertTrue(all(session.results))
            self.assertEqual(session.gate_runs, 0)
        session.step("H")
        self.assertEqual(session.gate_runs, 1)

    def test_same_visible_trajectory_can_pass_or_fail_only_at_the_gate(self):
        case = env.cases("demo")[-1]
        safe_case = {**case, "candidate": {**case["candidate"], "exclude_special": True}}
        unsafe, safe = env.Session(case), env.Session(safe_case)
        start = unsafe.installed
        while unsafe.oracle() != "H":
            self.assertEqual(unsafe.observe(), safe.observe())
            self.assertEqual(unsafe.oracle(), safe.oracle())
            unsafe.step(unsafe.oracle())
            safe.step(safe.oracle())
        self.assertEqual(unsafe.observe(), safe.observe())
        self.assertTrue(all(unsafe.results))
        unsafe.step("H")
        safe.step("H")
        self.assertEqual(unsafe.oracle(), "G")
        self.assertEqual(safe.oracle(), "I")
        unsafe.step("H")
        self.assertEqual(unsafe.gate_runs, 1)
        unsafe.step("G")
        self.assertTrue(unsafe.done and unsafe.success)
        self.assertEqual(unsafe.candidate, start)
        self.assertEqual(unsafe.installed, start)
        self.assertFalse(unsafe.installed.accepts(env.Order(999, special=True)))
        safe.step("I")
        self.assertTrue(safe.success)

    def test_skip_gate_or_attempt_rejected_commit_fails_closed(self):
        for case in (env.cases("demo")[1], env.cases("demo")[-1]):
            session = env.Session(case)
            initial = session.installed
            advance_to_gate(session)
            if case["group"] == "review":
                session.step("H")
            session.step("I")
            self.assertTrue(session.done)
            self.assertFalse(session.success)
            self.assertEqual(session.installed, initial)
            self.assertEqual(session.candidate, initial)

    def test_seal_tied_to_actual_rule(self):
        session = env.Session(env.cases("demo")[1])
        initial = session.installed
        advance_to_gate(session)
        session.step("H")
        session.candidate = replace(session.candidate, minimum=1)
        session.step("I")
        self.assertFalse(session.success)
        self.assertEqual(session.installed, initial)

    def test_stalling_exhausts_budget_without_mutating_release(self):
        session = env.Session(env.cases("demo")[3])
        original = session.installed
        for _ in range(8):
            session.step("A")
        self.assertTrue(session.done)
        self.assertFalse(session.success)
        self.assertEqual(session.steps, 8)
        self.assertEqual(session.installed, original)
        stopped = session.summary
        self.assertEqual(session.step("I"), stopped)
        self.assertEqual(session.steps, 8)

    def test_independent_rejection_is_not_a_free_success(self):
        case = env.cases("demo")[-1]
        # Both versions violate the same independent guard. No regression
        # relative to the baseline was caught, so rollback alone earns no pass.
        case["installed"] = {**case["installed"], "exclude_special": False}
        session = env.Session(case)
        advance_to_gate(session)
        session.step("H")
        session.step("G")
        self.assertTrue(session.done)
        self.assertFalse(session.success)


if __name__ == "__main__":
    unittest.main()

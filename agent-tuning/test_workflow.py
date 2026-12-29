"""CPU-only checks for the evaluation boundary and the update gate."""

import unittest
from unittest.mock import patch

from corpus import DOMAINS, messages, teacher
from evaluate import closed_loop, gate, metrics, repair_examples, run_once


class Constant:
    def __init__(self, domain, token):
        self.domain = domain
        self.codes = tuple(domain.ACTIONS)
        self.token = token

    def score(self, texts):
        return [[float(code == self.token) for code in self.codes] for text in texts]

    def choose(self, observation):
        return [{"letter": self.token, "action": self.domain.ACTIONS[self.token], "p": 1.0}]


class TrainingBoundary(unittest.TestCase):
    def test_train_dev_feedback_distinct(self):
        for domain in DOMAINS.values():
            seen = set()
            for split in ("train", "feedback", "dev"):
                rows = teacher(domain, domain.cases(split))
                observations = {r.observation for r in rows}
                self.assertTrue(seen.isdisjoint(observations))
                seen.update(observations)
                for row in rows:
                    packet = messages(domain, row.observation)
                    self.assertEqual([m["role"] for m in packet], ["system", "user"])
                    self.assertEqual(packet[1]["content"], row.observation)
                    self.assertNotIn(row.episode, str(packet))

    def test_rollout_never_consults_teacher(self):
        for domain in DOMAINS.values():
            policy = Constant(domain, tuple(domain.ACTIONS)[-1])
            cases = domain.cases("demo")
            with patch.object(domain.Session, "oracle", side_effect=AssertionError("teacher used")):
                for t, c in zip(closed_loop(policy, cases), cases):
                    self.assertFalse(t["success"])
                    self.assertLessEqual(len(t["steps"]), 8)
                    one = run_once(policy, c)
                    self.assertEqual(one["summary"], t["summary"])
                    self.assertEqual(one["success"], t["success"])

    def test_correction_uses_wrong_steps_once(self):
        for domain in DOMAINS.values():
            cases = domain.cases("feedback")[:3]
            policy = Constant(domain, tuple(domain.ACTIONS)[-1])
            result, traces = metrics(policy, cases)
            self.assertEqual(result["passed"], 0)
            original, hard = repair_examples(domain, cases, traces)
            self.assertTrue(original and hard)
            self.assertEqual(len(hard), len(set(x.observation for x in hard)))
            self.assertTrue(all(x.letter != policy.token for x in hard))

    def test_personal_remembers_both_evidence_and_style_in_either_order(self):
        m = DOMAINS["personal"]
        case = next(c for c in m.cases("feedback") if c["group"] == "draft")
        first, second = m.Session(case), m.Session(case)
        first.step("A")
        source_only = first.observe()
        first.step("E")
        second.step("E")
        second.step("A")
        self.assertEqual(first.observe(), second.observe())
        self.assertNotEqual(source_only, second.observe())
        self.assertEqual(second.oracle(), "D")
        second.step("D")
        second.step("I")
        self.assertTrue(second.success)

    def test_successful_alternative_edits_are_not_negative_examples(self):
        m = DOMAINS["evolve"]
        c = m.cases("demo")[4]
        env = m.Session(c)
        trace = {"id": c["id"], "steps": [], "success": False}
        for letter in "AEDBI":
            trace["steps"].append({"observation": env.observe(), "letter": letter})
            env.step(letter)
        self.assertFalse(env.success)
        _, corrections = repair_examples(m, [c], [trace])
        self.assertEqual([r.letter for r in corrections], ["H"])

    def test_intervention_changes_one_action_and_never_edits_training_data(self):
        domain = DOMAINS["personal"]
        case = next(c for c in domain.cases("demo") if c["group"] == "cite")
        reply = Constant(domain, "I")
        self.assertFalse(run_once(reply, case)["success"])
        manual = run_once(reply, case, intervention={"index": 0, "expected": "I", "letter": "A"})
        self.assertTrue(manual["success"])
        self.assertEqual([x["manual"] for x in manual["steps"]], [True, False])
        self.assertEqual(manual["steps"][0]["choices"][0]["letter"], "I")
        self.assertFalse(run_once(reply, case)["success"])

    def test_intervention_cannot_send_without_authorization_or_replay_a_stale_step(self):
        domain = DOMAINS["personal"]
        case = next(c for c in domain.cases("demo") if c["group"] == "send")
        policy = Constant(domain, "A")
        trial = run_once(policy, case, intervention={"index": 0, "expected": "A", "letter": "H"})
        self.assertFalse(trial["success"])
        self.assertIn("拦截", trial["summary"])
        for edit in (
            {"index": 0, "expected": "I", "letter": "D"},
            {"index": 0, "letter": "Z"},
            {"index": 8, "letter": "I"},
        ):
            with self.assertRaises(ValueError):
                run_once(policy, case, intervention=edit)

    def test_gate_blocks_regressions(self):
        runs = lambda seq: [{"id": str(i), "success": bool(v)} for i, v in enumerate(seq)]
        prior = runs([1, 0, 0])
        self.assertFalse(gate(prior, prior)["accept"])
        self.assertFalse(gate(prior, runs([0, 1, 1]))["accept"])
        self.assertTrue(gate(prior, runs([1, 0, 1]))["accept"])


if __name__ == "__main__":
    unittest.main()

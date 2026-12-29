import unittest
from unittest.mock import patch

import evolve
from evaluate import closed_loop, prediction


class PublicFeedback(unittest.TestCase):
    def test_exclusions_are_local_to_an_observed_public_failure(self):
        case = next(c for c in evolve.cases("train") if c["group"] == "boundary")
        env = evolve.Session(case)
        with patch.object(evolve, "_sealed_orders", side_effect=AssertionError("sealed data used")):
            self.assertEqual(env.failed_edits, ())
            env.step("A")
            before = env.candidate
            env.step("B")
            self.assertEqual(env.failed_edits, ())
            env.step("G")
            self.assertEqual(env.candidate, before)
            self.assertEqual(env.failed_edits, ("B",))
            self.assertEqual(evolve.Session(case).failed_edits, ())
            env.step("F")
            self.assertEqual(env.failed_edits, ())
            self.assertEqual(env.gate_runs, 0)

    def test_previously_failed_tools_only_removed_from_eligible_set(self):
        codes = tuple("BCDF")
        weights = [0.66, 0.01, 0.1, 0.23]
        self.assertEqual(prediction(codes, weights), "B")
        self.assertEqual(prediction(codes, weights, ("B",)), "F")
        self.assertEqual(prediction(codes, weights, ("B", "F")), "D")

    def test_rollback_has_to_be_observed_before_a_policy_can_use_memory(self):
        case = next(c for c in evolve.cases("train") if c["group"] == "boundary")

        class Probe:
            domain = evolve
            codes = tuple(evolve.ACTIONS)

            def score(self, texts):
                def distribution(s):
                    lead = "A" if "尚未测试" in s else "G" if "不能保留" in s else "B"
                    return [0.8 if k == lead else 0.2 if k == "F" else 0 for k in self.codes]

                return [distribution(s) for s in texts]

        with patch.object(evolve.Session, "oracle", side_effect=AssertionError("no teacher")):
            clean, guarded = [closed_loop(Probe(), [case], avoid_repeats=flag)[0] for flag in (False, True)]
        steps = lambda t: "".join(x["letter"] for x in t["steps"])
        self.assertEqual(steps(clean)[:4], "ABGB")
        self.assertEqual(steps(guarded)[:4], "ABGF")
        self.assertIn("排除失败操作", guarded["steps"][3]["output"])


if __name__ == "__main__":
    unittest.main()

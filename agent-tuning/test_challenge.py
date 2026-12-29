"""Check held-out fixture integrity and executability, without invoking a model."""

from copy import deepcopy
import json
import unittest

from challenge import cases
import evolve
import multi
import personal

_DOMAINS = {"multi": multi, "personal": personal, "evolve": evolve}
_SPLITS = ("train", "dev", "feedback", "test", "demo")


class IndependentInputs(unittest.TestCase):
    def test_unique_fresh_json_records(self):
        ids, requests = set(), set()
        for key in _DOMAINS:
            first, second = cases(key), cases(key)
            self.assertEqual(len(first), 12)
            self.assertTrue(first == second)
            self.assertTrue(first == json.loads(json.dumps(first, allow_nan=False)))
            for case in first:
                self.assertTrue(
                    all(
                        isinstance(case.get(k), str) and case[k].strip() for k in ("id", "request", "group")
                    )
                )
                self.assertFalse(
                    {"oracle", "action", "answer", "target_action", "path", "label"} & case.keys()
                )
                self.assertFalse(case["id"] in ids or case["request"] in requests)
                ids.add(case["id"])
                requests.add(case["request"])
            first[0].clear()
            self.assertTrue(second == cases(key))
        self.assertEqual(len(ids), 36)
        for bad in ("train", "unknown", "", None, []):
            with self.assertRaises(ValueError):
                cases(bad)

    def test_no_shared_requests_or_reference_materials(self):
        def material(key, c):
            if key == "personal":
                return c["title"], c["person"], c["documents"][c["title"]]
            if key == "evolve":
                return c["item"], str(c["spec"]["minimum"])
            return json.dumps(c["source"], sort_keys=True), json.dumps(c["log"])

        past_ids, past_requests = set(), set()
        used = {k: set() for k in _DOMAINS}
        for key, module in _DOMAINS.items():
            for split in _SPLITS:
                for c in module.cases(split):
                    past_ids.add(c["id"])
                    past_requests.add(c["request"])
                    used[key].update(material(key, c))
        for key in _DOMAINS:
            for c in cases(key):
                self.assertNotIn(c["id"], past_ids)
                self.assertFalse(c["request"] in past_requests)
                self.assertTrue(used[key].isdisjoint(material(key, c)))

    def test_no_shared_mutable_inputs(self):
        for key in _DOMAINS:
            records = cases(key)
            pristine = deepcopy(records)
            for record in records:
                nested = next(v for v in record.values() if isinstance(v, (dict, list)))
                nested.clear()
            self.assertTrue(cases(key) == pristine)


class Compatibility(unittest.TestCase):
    def test_all_sessions_complete_with_the_environment_policy(self):
        for key, domain in _DOMAINS.items():
            for case in cases(key):
                original = deepcopy(case)
                session = domain.Session(case)
                steps = 0
                while not session.done:
                    self.assertLess(steps, 8)
                    self.assertTrue(case["request"] in session.observe())
                    action = session.oracle()
                    self.assertTrue(action in domain.ACTIONS)
                    response = session.step(action)
                    self.assertTrue(isinstance(response, str) and bool(response))
                    steps += 1
                self.assertTrue(session.success)
                self.assertTrue(bool(session.summary))
                self.assertTrue(case == original)

    def test_each_pair_is_reproducible_without_invoking_the_teacher_in_execution(self):
        for key, domain in _DOMAINS.items():
            for c in cases(key):
                first = domain.Session(c)
                second = domain.Session(deepcopy(c))
                for _ in range(8):
                    if first.done:
                        break
                    self.assertFalse(second.done)
                    self.assertTrue(first.observe() == second.observe())
                    step = first.oracle()
                    self.assertTrue(first.step(step) == second.step(step))
                self.assertTrue(first.success and second.success)
                self.assertTrue(first.summary == second.summary)

    def test_facts_are_well_formed_and_operations_are_local(self):
        for c in cases("multi"):
            self.assertEqual(len({row[0] for row in c["log"]}), len(c["log"]))
            self.assertTrue(c["target"] > 0)
            if "durations" in c["source"]:
                self.assertEqual(len(c["source"]["durations"]), len(c["log"]))
                self.assertTrue(all(start < end for _, start, end in c["log"]))
            else:
                self.assertTrue(all(qty > 0 and price > 0 for qty, price in c["source"]["items"]))
        for c in cases("personal"):
            self.assertTrue(c["title"] in c["documents"])
            self.assertTrue(c["key"] + "：" in c["documents"][c["title"]])
            self.assertFalse(personal.Session(c).outbox)
            cal = c["calendar"]
            self.assertTrue(all(cal["open"] <= a < b <= cal["close"] for a, b in cal["busy"]))
        for c in cases("evolve"):
            session = evolve.Session(c)
            self.assertTrue(session.installed.exclude_special)
            self.assertEqual(session.gate_runs, 0)
            self.assertTrue(all(order.total >= order.coupon >= 0 for order, _ in session.public))
            self.assertTrue(
                all(
                    evolve.Rule(**c["spec"]).accepts(order) == expected
                    for order, expected in session.public
                )
            )


if __name__ == "__main__":
    unittest.main()

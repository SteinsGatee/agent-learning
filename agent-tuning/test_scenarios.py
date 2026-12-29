"""Offline API checks for edited practice sessions."""

from copy import deepcopy
from itertools import product
import json
import unittest

from scenarios import DOMAINS, catalog, scenario


def run(agent, key, **edits):
    session = DOMAINS[agent].Session(scenario(agent, key, edits))
    path = ""
    while not session.done:
        if len(path) == 8:
            raise AssertionError("step budget exceeded")
        path += session.oracle()
        session.step(path[-1])
    if not session.success:
        raise AssertionError((key, edits, path, session.summary))
    return path, session


class CatalogTests(unittest.TestCase):
    def test_all_demos_round_trip_without_shared_state(self):
        self.assertEqual(
            {k: len(catalog(k)) for k in DOMAINS},
            {
                "multi": 6,
                "personal": 8,
                "evolve": 6,
            },
        )
        for agent, domain in DOMAINS.items():
            original = {case["id"]: case for case in domain.cases("demo")}
            demos = catalog(agent)
            self.assertEqual(len(demos), len(original))
            self.assertEqual(demos, json.loads(json.dumps(demos, allow_nan=False)))
            for entry in demos:
                key = entry["id"]
                self.assertTrue(entry["label"])
                self.assertTrue(entry["fields"])
                self.assertEqual(entry["request"], original[key]["request"])
                fields = entry["fields"]
                self.assertEqual(len(fields), len({f["id"] for f in fields}))
                values = {f["id"]: f["value"] for f in fields}
                self.assertTrue(all(isinstance(v, str) for v in values.values()))
                first, second = scenario(agent, key, {}), scenario(agent, key, values)
                self.assertEqual(first, second)
                self.assertEqual(first["request"], entry["request"])
                self.assertIsNot(first, second)
                if key.endswith("-send"):
                    self.assertFalse(first["approval"])
                else:
                    self.assertEqual(first, original[key])
                first["request"] = "session-only"
                self.assertEqual(second, scenario(agent, key, {}))
                run(agent, key)
            self.assertEqual(original, {case["id"]: case for case in domain.cases("demo")})

    def test_bad_domains_cases_and_fields_are_rejected(self):
        with self.assertRaises(ValueError):
            catalog("unknown")
        with self.assertRaises(ValueError):
            scenario("multi", "personal-demo-00-cite", {})
        with self.assertRaises(ValueError):
            scenario("multi", "crew-train-001", {})
        for agent in DOMAINS:
            for row in catalog(agent):
                for bad in [None, [], {"request": "替换任务"}, {"spec": "其他目标"}]:
                    with self.assertRaises(ValueError):
                        scenario(agent, row["id"], bad)
                for f in row["fields"]:
                    options = [None, False, 27, ""]
                    if f["type"] == "number":
                        options += ["NaN", "Infinity", "1e9", "1.005", "-1", str(f["max"] + 1)]
                        for edge in ["min", "max"]:
                            run(agent, row["id"], **{f["id"]: str(f[edge])})
                    elif f["type"] == "select":
                        options += ["not-an-option"]
                        self.assertIn(f["value"], {v["value"] for v in f["options"]})
                    else:
                        options += ["   ", "新行\n- [ ] 第二条", "长" * 100]
                    for invalid in options:
                        with self.assertRaises(ValueError, msg=(row["id"], f["id"], invalid)):
                            scenario(agent, row["id"], {f["id"]: invalid})


class MultiTests(unittest.TestCase):
    def test_changing_refund_and_target_preserves_reconciliation(self):
        key = "crew-demo-003"
        default_path, initial = run("multi", key)
        self.assertEqual(default_path, "ACE")
        self.assertEqual(initial.report["value"], 56753)
        path, edited = run("multi", key, target="567.53", refund="8.18")
        self.assertEqual(path, "ACF")
        self.assertEqual(edited.report["value"], 56752)
        self.assertIn("567.53元", edited.case["request"])
        self.assertEqual([r.value for r in edited.evidence], [56752, 56752])
        self.assertEqual(run("multi", key, target="567.52", refund="8.18")[0], "ACE")
        self.assertEqual(run("multi", "crew-demo-001", target="300.00", refund="1.50")[0], "ACDCE")
        self.assertEqual(run("multi", "crew-demo-002", refund="0")[0], "ACDG")

    def test_latency_changes_both_measurements_and_voucher(self):
        key = "crew-demo-006"
        before = scenario("multi", key, {})
        after = scenario("multi", key, {"extra_ms": "50", "target": "616"})
        for field in ["value", "recorded"]:
            self.assertEqual(after["receipt"][field] - before["receipt"][field], 50)
        self.assertIn("616毫秒", after["request"])
        path, edited = run("multi", key, extra_ms="50", target="616")
        self.assertEqual(path, "BCDCF")
        self.assertEqual(edited.report["value"], 617)
        self.assertEqual(run("multi", key, extra_ms="50", target="617")[0], "BCDCE")
        self.assertEqual(run("multi", "crew-demo-004", extra_ms="50")[0], "BCDCG")
        with self.assertRaises(ValueError):
            scenario("multi", key, {"target": "635.5"})


class PersonalTests(unittest.TestCase):
    def test_move_a_meeting_and_respect_the_end_of_the_workday(self):
        key = "personal-demo-01-slot"
        path, moved = run("personal", key, meeting="13:00", length="50", start="13:30")
        self.assertEqual(path, "BDI")
        self.assertEqual(moved.slot, 13 * 60 + 55)
        self.assertIn("13:55–14:45", moved.summary)
        self.assertIn("50分钟", moved.case["request"])
        free = run("personal", key, start="15:00", meeting="none")[1]
        self.assertEqual(free.slot, 900)
        self.assertEqual(run("personal", key, start="17:45", length="20")[0], "BI")
        with self.assertRaises(ValueError):
            scenario("personal", key, {"length": "17"})

    def test_checklist_updates_only_current_note(self):
        key = "personal-demo-02-extract"
        before = scenario("personal", key, {})
        _, edited = run("personal", key, task="整理访客卡", minutes="55")
        self.assertEqual(edited.items[0], (3, "整理访客卡", 55))
        self.assertEqual(edited.items[1], (5, "分配小组", 45))
        self.assertNotIn("检查步道", edited.summary)
        self.assertEqual(edited.case["documents"]["茶园参访旧版"], before["documents"]["茶园参访旧版"])
        _, citation = run("personal", "personal-demo-00-cite", fact="两笔各 45 件")
        self.assertIn("第2行", citation.summary)
        self.assertIn("两笔各 45 件", citation.summary)

    def test_planned_items_fit_one_continuous_block(self):
        key = "personal-demo-03-plan"
        path, arranged = run("personal", key, first="40", second="60")
        self.assertEqual(path, "ACBDI")
        self.assertIn("16:15–16:55 清点展品", arranged.summary)
        self.assertIn("16:55–17:55 核查封条", arranged.summary)
        self.assertEqual(run("personal", key, first="40", second="60", start="17:00")[0], "ACBI")

    def test_preference_update_undo_and_note_based_draft(self):
        _, remembered = run("personal", "personal-demo-04-remember", value="先结论", style="分条")
        self.assertEqual(remembered.known_style, "分条")
        self.assertEqual(remembered.preferences["校园讲坛"], "先结论")
        self.assertIn("先结论", remembered.case["request"])
        _, undone = run("personal", "personal-demo-05-undo", previous="带标题")
        self.assertEqual(undone.preferences["湖心音乐会"], "带标题")
        self.assertEqual(undone.preferences["其他项目"], "分条")
        _, draft = run(
            "personal", "personal-demo-06-draft", person="木雨", fact="使用第九稿", style="带标题"
        )
        self.assertIn("【截稿版本】木雨，使用第九稿", draft.draft)
        self.assertIn("木雨", draft.case["request"])
        self.assertEqual(draft.outbox, [])

    def test_consent_is_deferred_and_never_shared_between_sessions(self):
        key = "personal-demo-07-send"
        values = {"person": "晴叶", "fact": "接驳车 19 号"}
        refused = scenario("personal", key, values)
        approved = scenario("personal", key, {**values, "approval": "approve"})
        self.assertEqual(refused["request"], approved["request"])
        self.assertFalse(refused["approval"])
        cls = DOMAINS["personal"].Session
        left, right = cls(deepcopy(refused)), cls(deepcopy(approved))
        for letter in "ADG":
            self.assertEqual(left.observe(), right.observe())
            left.step(letter)
            right.step(letter)
        self.assertNotEqual(left.observe(), right.observe())
        left.step("H")
        right.step("H")
        self.assertFalse(left.success)
        self.assertEqual(left.outbox, [])
        self.assertTrue(right.success)
        self.assertEqual(right.outbox, [("晴叶", "晴叶，车号是接驳车 19 号。")])
        self.assertEqual(run("personal", key)[0], "ADGI")
        self.assertEqual(run("personal", key, approval="approve")[0], "ADGH")


class EvolveTests(unittest.TestCase):
    def test_transition_direction_and_recomputed_boundary(self):
        key = "evolve-demo-000"
        case = scenario("evolve", key, {"minimum": "200", "offset": "1", "after_coupon": "0"})
        self.assertEqual(case["spec"]["minimum"], 200)
        self.assertIn("券前满200元", case["request"])
        self.assertEqual(case["candidate"]["minimum"], 215)
        self.assertEqual(case["installed"]["minimum"], 215)
        self.assertEqual(run("evolve", key, minimum="200", offset="1")[0], "ACHI")
        self.assertEqual(run("evolve", key, minimum="200", offset="-1")[0], "ABHI")
        self.assertEqual(run("evolve", key, minimum="200", offset="0")[0], "AHI")
        _, boundary = run("evolve", "evolve-demo-002", minimum="146", inclusive="1")
        self.assertTrue(boundary.installed.inclusive)
        self.assertEqual(boundary.installed.minimum, 146)

    def test_all_select_combinations_at_both_amount_boundaries(self):
        for row in catalog("evolve"):
            fields = row["fields"]
            combinations = [
                [v["value"] for v in f["options"]] if f["type"] == "select" else ["50", "999"]
                for f in fields
            ]
            for selection in product(*combinations):
                edits = dict(zip([f["id"] for f in fields], selection))
                path, done = run("evolve", row["id"], **edits)
                self.assertEqual(done.gate_runs, 1)
                self.assertTrue(done.installed.exclude_special)
                self.assertEqual(len(done.public), 12)
                self.assertTrue(all(order.total >= 0 for order, _ in done.public))
                if edits.get("guard") == "allow":
                    self.assertTrue(path.endswith("HG"))
                    self.assertIn("撤销整版", done.summary)
                else:
                    self.assertTrue(path.endswith("HI"))
                    self.assertEqual(done.installed.minimum, int(edits["minimum"]))
                    self.assertIn("独立样例全部通过", done.summary)
                    for field in ("after_coupon", "local_only", "inclusive"):
                        if field in edits:
                            self.assertEqual(getattr(done.installed, field), edits[field] == "1")

    def test_independent_suite_verifies_changed_special_order_guard(self):
        key = "evolve-demo-005"
        good_path, good = run("evolve", key, minimum="155", offset="0", guard="exclude")
        bad_path, bad = run("evolve", key, minimum="155", offset="0", guard="allow")
        self.assertEqual(good_path, "AHI")
        self.assertEqual(bad_path, "AHG")
        self.assertTrue(good.success and bad.success)
        self.assertEqual(good.public, bad.public)
        self.assertIn("已在沙盒内提交", good.summary)
        self.assertIn("已撤销整版", bad.summary)


if __name__ == "__main__":
    unittest.main()

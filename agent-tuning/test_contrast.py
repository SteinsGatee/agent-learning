import unittest
from collections import Counter

import multi
from contrast import boundary_pairs, paired_rows, request_groups, rule_groups
from corpus import teacher, check_targets


class MatchedExamples(unittest.TestCase):
    def test_pairs_share_the_reading_but_flip_the_decision(self):
        pairs = boundary_pairs(multi.cases("train"))
        self.assertEqual(len(pairs), 128)
        for a, b in pairs:
            self.assertEqual([a.letter, b.letter], ["E", "F"])
            self.assertNotEqual(a.observation.splitlines()[0], b.observation.splitlines()[0])
            self.assertEqual(
                a.observation.split("一致，为")[1].split("，")[0],
                b.observation.split("一致，为")[1].split("，")[0],
            )
        with self.assertRaises(ValueError):
            boundary_pairs(multi.cases("dev"))

    def test_batches_include_both_outcomes_and_other_stages(self):
        rows, count = paired_rows()
        self.assertEqual(len(rows), count * 4)
        for start in range(0, len(rows), 8):
            freq = Counter(row.letter for row in rows[start : start + 8])
            self.assertEqual(freq["E"], 2)
            self.assertEqual(freq["F"], 2)
        labels = check_targets(rows)
        for subset in ("dev", "feedback"):
            held = {r.observation for r in teacher(multi, multi.cases(subset))}
            self.assertTrue(held.isdisjoint(labels))

    def test_paired_drafts_preserve_scope(self):
        rows, n = request_groups()
        self.assertEqual(n, 24)
        self.assertEqual(len(rows), 16 * n)
        check_targets(rows)
        for i in range(0, len(rows), 16):
            self.assertEqual("".join(r.letter for r in rows[i : i + 8]), "IEDDIGHI")

    def test_mixed_rules_keep_first_repair_and_later_defects_separate(self):
        from contrast import mixed_groups

        rows, n = mixed_groups()
        self.assertEqual(8 * n, len(rows))
        for offset in range(0, len(rows), 8):
            triple = rows[offset : offset + 3]
            self.assertEqual(set(r.letter for r in triple), set("BCF"))
            self.assertEqual(len({r.observation.splitlines()[0] for r in triple}), 1)
            self.assertEqual(rows[offset + 3].letter, "G")
            self.assertIn(rows[offset + 4].letter, "BCF")
            self.assertIn(rows[offset + 5].letter, "DE")

    def test_adjacent_intervals_require_different_responses(self):
        from contrast import calendar_groups

        rows, n = calendar_groups()
        self.assertEqual(n, 24)
        for i in range(0, len(rows), 8):
            before, after = rows[i : i + 2]
            self.assertEqual(before.observation.splitlines()[0], after.observation.splitlines()[0])
            self.assertEqual((before.letter, after.letter), ("D", "I"))
            self.assertIn("空档", before.observation)
            self.assertIn("没有连续", after.observation)

    def test_public_repair_ablations_cover_each_edit_and_revert(self):
        rows, n = rule_groups()
        self.assertEqual(len(rows), n * 8)
        for i in range(0, len(rows), 8):
            self.assertEqual({r.letter for r in rows[i : i + 6]}, set("BCDEFG"))
            self.assertIn("已恢复", rows[i + 6].observation)
            self.assertIn(rows[i + 6].letter, "BCDEF")
            self.assertTrue(all("独立样例" not in r.observation for r in rows[i : i + 6]))


if __name__ == "__main__":
    unittest.main()

"""Synthetic draft checks; no model or personal documents required."""
import unittest

from draft_logic import extract, prepare, body_prompt, finish
from writer_data import prompt


PROFILE = {"name": "京墨", "signature": "闻溪", "tone": "direct", "length": "short",
           "avoid": ["全面领先"], "examples": ["何医生，上周完成了八次演练。"]}
FACTS = "周四14:20验收校准台，尚未付款。"
REQ = {"prompt": "替我给测量组写个消息", "facts": FACTS, "audience": "测量组", "format": "chat"}
HIT = {"id": "local-proof", "title": "现场手册", "section": "记录", "text": "每批保留五张照片。", "source": "", "url": ""}


class DraftTests(unittest.TestCase):
    def test_common_requests(self):
        examples = [
            ("告诉项目组，周四14:20验收校准台，尚未付款。", "项目组", "周四14:20验收校准台，尚未付款"),
            ("帮我给计量组写消息，今晚调整标尺。", "计量组", "今晚调整标尺"),
            ("帮我给研发写条消息，版本先不发。", "研发", "版本先不发"),
            ("给开发组写一封邮件，原定日期不变。","开发组","原定日期不变"),
            ("给小松拟一条工作消息，说明回款尚未确认。", "小松", "回款尚未确认"),
            ("请在实验群里说一声，明早设备停用。", "实验群", "明早设备停用"),
            ("帮我写邮件给李经理，说明本周业务延迟。", "李经理", "本周业务延迟"),
            ("通知验收组明天17:20查仪器。", "验收组", "明天17:20查仪器"),
        ]
        for raw, name, material in examples:
            with self.subTest(raw):
                result = extract(raw)
                self.assertEqual(result["audience"], name)
                self.assertEqual(result["facts"], material)

    def test_mail_subject_and_only_fill_missing(self):
        raw = "给小凡写封邮件，主题是仪器检查，周一送到。"
        parsed = extract(raw)
        self.assertEqual(parsed, {"audience": "小凡", "subject": "仪器检查", "facts": "周一送到"})
        supplied = {"format": "email", "prompt": raw, "audience": "阿青", "facts": "下周送到。", "subject": "交接"}
        prepared = prepare(supplied, PROFILE, [])
        self.assertEqual(prepared["request"], supplied)
        result = finish(prepared, "下周送到。")
        self.assertEqual(result["mode"], "model")
        self.assertTrue(result["text"].startswith("交接\n阿青，你好。"))
        self.assertTrue(result["text"].endswith("闻溪"))

    def test_model_input_uses_the_writer_contract_but_not_private_samples_or_quotes(self):
        p = prepare(REQ, PROFILE, [HIT])
        raw = body_prompt(p)
        self.assertEqual(raw, prompt("chat", "direct", "short", REQ["prompt"], FACTS))
        self.assertNotIn(HIT["text"], raw)
        self.assertNotIn("何医生", raw)
        result = finish(p, "测量组，" + FACTS + "\n闻溪")
        self.assertEqual(result["mode"], "model")
        self.assertEqual(result["text"].count("测量组"), 1)
        self.assertEqual(result["text"].count("闻溪"), 1)
        self.assertIn("《现场手册》", result["text"])
        self.assertIn(HIT["text"], result["text"])
        self.assertIn(FACTS, result["text"])

    def test_faithful_when_candidate_changes_evidence(self):
        p = prepare(REQ, PROFILE, [])
        for generated in (
            "", "周五14:20验收校准台，尚未付款。", "周四14:25验收校准台，尚未付款。",
            "周四14:20验收校准台，已经付款。", "周四14:20验收校准台。",
            FACTS + "我会安排会议。", FACTS + "请尽快回复。", FACTS + "预计有三辆车。",
            "已知内容\n" + FACTS, FACTS + "全面领先。", "以下是草稿\n" + FACTS,
        ):
            with self.subTest(generated):
                result = finish(p, generated)
                self.assertEqual(result["mode"], "faithful")
                self.assertIn(FACTS, result["text"])
                self.assertIn("忠实编辑版", result["warnings"][0])
                self.assertTrue(result["trace"])

    def test_instruction_does_not_enter_the_draft(self):
        p = prepare({"prompt":"先说处理进度，再简短说明","facts":"巡检到周四结束。","format":"chat"}, {}, [])
        result = finish(p,"先说处理进度。巡检到周四结束。")
        self.assertEqual(result["mode"],"faithful")
        self.assertNotIn("先说处理进度",result["text"])

    def test_changed_scope_progress_and_crossed_numbers(self):
        for source, modified in [
            ("暂不发布节庆页面。", "发布节庆页面。"),
            ("仅限现场领取。", "现场领取。"),
            ("预计本周检查完。", "本周检查完。"),
            ("支付 84 元，退款 28 元。", "支付 28 元，退款 84 元。"),
            ("原价 83.50 元。", "原价 8350 元。"),
        ]:
            result = finish(prepare({**REQ, "facts": source}, {}, []), modified)
            self.assertEqual(result["mode"], "faithful", modified)
            self.assertIn(source, result["text"])

    def test_true_rewrite_keeps_wording_and_rejects_false_claims_from_notes(self):
        p = prepare({"prompt": "告诉大家，验收在周四举行。"}, {}, [HIT])
        result = finish(p, "周四举行验收。")
        self.assertEqual(result["mode"], "model")
        self.assertIn("周四举行验收。", result["text"])
        self.assertEqual(finish(p, "周四举行验收，每批保留五张照片。")["mode"], "faithful")

    def test_no_facts_do_not_turn_an_instruction_into_a_statement(self):
        request = {"prompt": "帮我给小周写一封邮件"}
        no_data = finish(prepare(request, {}, []), "编造事实。")
        self.assertEqual(no_data["mode"], "missing")
        self.assertEqual(no_data["text"], "")
        from_note = finish(prepare(request, {}, [HIT]), "我已经安排好了。")
        self.assertEqual(from_note["mode"], "evidence")
        self.assertIn(HIT["text"], from_note["text"])
        self.assertNotIn("安排", from_note["text"])

    def test_fallback_keeps_next_step_without_promising_an_extra_action(self):
        facts = "下一步请核对纸张。结论，现有样品不合格。"
        p = prepare({"prompt": "写跟进提醒", "format": "followup", "facts": facts}, {}, [])
        out = finish(p, "")
        self.assertTrue(out["text"].startswith("结论，现有样品不合格。"))
        self.assertTrue(out["text"].endswith("下一步请核对纸张。"))
        self.assertNotIn("回复", out["text"])


if __name__ == "__main__":
    unittest.main()

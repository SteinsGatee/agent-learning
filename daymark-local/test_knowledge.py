"""Offline tests. Put akuya-knowledge next to agent-learning to run corpus checks."""
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from knowledge import Library, SITE, VIDEO

ROOT = Path(__file__).resolve().parents[2] / "akuya-knowledge"

# Author-selected topic probes. Labels point to note.index, not display position.
PROBES = [
    [58,"MCP 客户端和服务端怎么分工"],
    [44,"检索增强生成 文本向量部署"],
    [46,"电商客服退款去哪查政策"],
    [31,"Claude Code 做成可复用技能"],
    [0,"换便宜模型后，返工率多高就不划算？"],
    [1,"自进化怎么防止改坏"],
    [3,"助手常驻审批"],
    [7,"trace 怎么看失败调用"],
    [12,"智能体循环还是预设流程"],
    [18,"长期记忆 对话历史"],
    [30,"multi-agent 分工与汇总"],
    [52,"3D 游戏存档怎么排查 Three.js"],
    [41,"n8n 怎么查商品库存"],
    [59,"Stripe 订阅收款"],
    [65,"Google OAuth 邮箱登录"],
    [55,"Supabase RLS 实时看板"],
    [66,"FastAPI 上云部署"],
    [54,"React Hooks 数据流"],
    [50,"PR 分支预览 Vercel"],
    [79,"投资人问竞争壁垒"],
    [83,"Antler 选择合伙人"],
    [29,"辞职创业机会成本"],
    [97,"Google 数据科学面试"],
    [10,"SQLite 向量检索怎么处理过期事实"],
    [36,"Gmail 发邮件前查日历规则"],
    [16,"Hermes 如何跨会话召回"],
    [34,"跨境 WhatsApp 线索管理"],
    [22,"给自己写的信 创业"],
    [2,"开放权重 注意力 Ollama"],
    [23,"企业记忆 销售跟进"],
    [9,"个人 Agent 跨端迁移权限"],
    [63,"厨房 语音 计时器 工具调用"]
]

# A second set uses less literal wording and exposes misses instead of assuming
# the first result is correct. It is a local smoke benchmark, not user traffic.
PARAPHRASES = [
    (58, "哪些能力由协议客户端发现，哪些由服务端实现"),
    (79, "投资人问你的产品能不能被轻易复制"),
    (64, "DeepSeek 发布后用户为什么还会留下"),
    (81, "Antler 九周结束还能重新开始吗"),
    (86, "Antler 带假设找客户聊"),
    (18, "一个助手要记住过去发生过什么事"),
    (12, "几个查询必须等齐后再汇总"),
    (39, "用相同需求比较生成落地页的工具"),
    (50, "代码合并之前怎样让团队预览网站"),
    (59, "付费后给账户开通 Stripe 权益"),
    (56, "Lovable 原型上线还缺什么"),
    (34, "跨国聊天记录如何整理成客户线索"),
    (37, "如何给智能体留下人工纠错入口"),
    (8, "选大模型还是小模型要看任务难度"),
    (20, "按成果计费和团队经验共享"),
    (41, "客服什么时候走库存查询，什么时候要查政策"),
]


def probes(library, records, queries):
    expected = {n["index"]: n["bv"] for n in records}
    first = top3 = literal = 0
    misses = []
    for label, question in queries:
        key = expected[label]
        hits = library.search(question, 3)
        result = [h["id"] for h in hits]
        first += result[:1] == [key]
        top3 += key in result
        if key not in result:
            misses.append(question)
        # Same evidence and candidate pool, but no tokenization or expansion.
        raw = next((n["bv"] for n in records if question.casefold() in
                    " ".join([n["title"], *n["tags"], n["lead"],
                              *(part for pair in n["points"] for part in pair)]).casefold()), None)
        literal += raw == key
    return dict(total=len(queries), substring=literal, first=first, top3=top3, misses=misses)


class SmallLibraryTests(unittest.TestCase):
    def setUp(self):
        docs = {
            "paths": [dict(name="交付练习", ids=[10])],
            "projects": dict(tools={"x": {"name": "Studio Desk"}},
                             questions=[dict(bv="BV1234567890", tool="x", reason="练习材料")]),
            "notes": [dict(bv="BV1234567890", index=10, title="客服里的 RAG", tags=["售后"],
                           lead="找到退款规则。", group="实验", source="讲座", practice="核对",
                           points=[["问答", "用 RAG 检索原始条款。"], ["版本", "先检查政策生效日期。"]])],
        }
        self.note = dict(id="local-1", title="本周核对", text="# 退回记录\n周四核对发票。\n\n实收 35 元。",
                         tags=["发票", "工作"])
        with patch.object(Path, "read_text", lambda p, **_: json.dumps(docs[p.stem])):
            self.lib = Library(Path("."), [self.note])

    def test_aliases_and_related_projects_do_not_replace_text(self):
        for q in ["检索增强生成", "Studio Desk", "交付练习", "退换货"]:
            h = self.lib.search(q, 1)[0]
            self.assertEqual(h["id"], "BV1234567890")
            self.assertNotIn("练习材料", h["text"])
            self.assertTrue(self.lib.verify(h))

    def test_private_sources_are_explicit_and_verbatim(self):
        hit = self.lib.search("实收 35 元", 1)[0]
        self.assertEqual(hit["id"], "local-1")
        self.assertEqual(hit["text"], "实收 35 元。")
        self.assertEqual(hit["section"], "退回记录")
        self.assertEqual((hit["source"], hit["url"]), ("", ""))
        self.assertEqual(self.lib.stats()["personal"], 1)
        self.assertEqual(self.lib.stats()["points"], 2)
        self.note["tags"].append("改变输入")
        self.assertNotIn("改变输入", self.lib.detail("local-1")["tags"])

    def test_multiple_ids_and_exact_links(self):
        self.assertEqual(self.lib.get("BV1234567890", "政策生效日期")["section"], "版本")
        self.assertEqual(self.lib.get(SITE + "BV1234567890")["id"], "BV1234567890")
        self.assertEqual(self.lib.search(VIDEO + "BV1234567890/")[0]["id"], "BV1234567890")
        self.assertEqual(self.lib.search("BV0000000000"), [])
        self.assertEqual(self.lib.search("local-1")[0]["id"], "local-1")
        self.assertEqual(self.lib.search("退款", 0), [])
        self.assertEqual(self.lib.search("  "), [])
        with self.assertRaises(KeyError):
            self.lib.detail("local-missing")

    def test_provenance_is_checked_against_original_not_the_caller_copy(self):
        h = self.lib.get("BV1234567890")
        for field in ("id", "section", "text", "title", "url", "source", "group"):
            self.assertFalse(self.lib.verify({**h, field: "已改动"}))
        h["tags"].clear()
        self.assertFalse(self.lib.verify(h))
        article = self.lib.detail("BV1234567890")
        article["points"][0][1] = "错误替换。"
        self.assertTrue(self.lib.verify(self.lib.get("BV1234567890")))


@unittest.skipUnless((ROOT / "notes.json").is_file(), "需要公开的 akuya-knowledge 仓库")
class AkuyaTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.records = json.loads((ROOT / "notes.json").read_text(encoding="utf-8"))
        cls.lib = Library(ROOT)

    def test_all_notes_and_direct_titles(self):
        self.assertEqual((len(self.records), self.lib.stats()["points"]), (100, 351))
        for n in self.records:
            hit = self.lib.search(n["title"], 1)[0]
            self.assertEqual(hit["id"], n["bv"])
            self.assertIn([hit["section"], hit["text"]], n["points"])
            self.assertEqual(hit["url"], SITE + n["bv"])
            self.assertEqual(hit["source"], VIDEO + n["bv"] + "/")
            self.assertEqual(self.lib.detail(n["bv"])["points"], n["points"])

    def test_bilingual_and_mixed_retrieval(self):
        results = probes(self.lib, self.records, PROBES)
        self.assertGreaterEqual(results["first"], 28, results)
        self.assertGreaterEqual(results["top3"], 30, results)
        self.assertGreater(results["first"], results["substring"])
        for _, query in PROBES + PARAPHRASES:
            hits = self.lib.search(query, 5)
            self.assertEqual(len(hits), len({h["id"] for h in hits}))
            self.assertTrue(all(self.lib.verify(h) for h in hits))

    def test_passages_and_unanswerable_questions(self):
        for query, text in [("MCP 客户端和服务端的区别", "建立连接"),
                            ("3D 游戏存档怎么排查 Three.js", "重新读取"),
                            ("人工返工的盈亏临界值", "12.5%"),
                            ("Supabase RLS 实时看板", "行")]:
            self.assertIn(text, self.lib.search(query, 1)[0]["text"])
        for query in ["订单 ZX99999 在哪", "明天深圳会下雨吗", "今天的淘宝销售额", "今年圣诞活动客流"]:
            self.assertEqual(self.lib.search(query), [], query)


if __name__ == "__main__":
    if (ROOT / "notes.json").is_file():
        records = json.loads((ROOT / "notes.json").read_text(encoding="utf-8"))
        library = Library(ROOT)
        print("主题查询", probes(library, records, PROBES))
        print("改写查询", probes(library, records, PARAPHRASES))
    unittest.main()

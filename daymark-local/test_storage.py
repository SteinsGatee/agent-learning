"""Storage tests operate exclusively inside freshly created private directories."""
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from stat import S_IMODE
from tempfile import TemporaryDirectory
from threading import Barrier
import unittest

from storage import Workspace, Conflict


def job(uid, **fields):
    return {"id": uid, "title": "事项 "+uid, "minutes": 30, **fields}


def block(uid, start, end):
    return {"task": uid, "title": "事项 "+uid, "locked": False,
            "start": "2030-01-01T"+start, "end": "2030-01-01T"+end}


def appointment(uid, title):
    return {"id": uid, "title": title,
            "start": "2030-01-01T11:00", "end": "2030-01-01T11:30"}


def notes_and_drafts():
    return {
        "notes": [{"id": "local-123", "title": "样本", "text": "私人资料甲", "tags": ["样例"]}],
        "drafts": [{"id": "draft", "title": "演示草稿", "text": "文稿正文",
                    "sourceIds": ["public-1", "local-123"],
                    "updated": "2030-01-01T02:11:33.042Z",
                    "request": {"prompt": "起草复核邮件", "format": "email", "audience": "运营",
                                "facts": "资料齐全", "tone": "", "length": "", "subject": "复核"}}],
    }


class WorkspaceTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "private" / "workspace.sqlite3"
        self.ws = Workspace(self.path)

    def test_initial_state_and_modes(self):
        a = self.ws.read()
        self.assertEqual(a["rev"], 0)
        self.assertEqual(a["settings"]["workdays"], [1, 2, 3, 4, 5])
        self.assertTrue(a["settings"]["useMac"])
        self.assertEqual(a["profile"]["name"], "Akuya")
        self.assertEqual(a["profile"]["rules"], "先给结论，再给下一步，简短直接，不寒暄。")
        self.assertEqual(S_IMODE(self.path.parent.stat().st_mode), 0o700)
        self.assertEqual(S_IMODE(self.path.stat().st_mode), 0o600)
        a["settings"]["workdays"].clear()
        self.assertEqual(len(self.ws.read()["settings"]["workdays"]), 5)
        self.assertEqual([p.name for p in self.path.parent.iterdir()], [self.path.name])

    def test_reopen_patch_and_replace_whole_lists(self):
        payload = {"settings": {"buffer": 25, "breakStart": "", "breakEnd": ""},
                   "profile": {"tone": "warm", "avoid": ["空话"]},
                   "tasks": [job("A"), job("B", depends=["A"])]}
        first = self.ws.save(0, payload)
        self.assertNotIn("period", payload["tasks"][0])
        self.assertEqual(first["rev"], 1)
        self.assertEqual(first["profile"]["name"], "Akuya")
        another = Workspace(self.path)
        self.assertEqual(another.read(), first)
        second = another.save(1, {"tasks": [job("C")]})
        self.assertEqual([x["id"] for x in second["tasks"]], ["C"])
        self.assertEqual(self.ws.read()["settings"]["buffer"], 25)

    def test_stale_write_or_restore_cannot_overwrite_new_data(self):
        snapshot = self.ws.backup()
        self.ws.save(0, {"profile": {"name": "测试昵称"}})
        with self.assertRaises(Conflict):
            self.ws.save(0, {"profile": {"name": "过期写入"}})
        with self.assertRaises(Conflict):
            self.ws.restore(0, snapshot)
        self.assertEqual(self.ws.read()["profile"]["name"], "测试昵称")
        snapshot["rev"] = 999
        state = self.ws.restore(1, snapshot)
        self.assertEqual(state["rev"], 2)
        self.assertEqual(state["profile"]["name"], "Akuya")

    def test_two_clients_same_revision_exactly_one_commit(self):
        gate = Barrier(2)
        def write(name):
            client = Workspace(self.path)
            rev = client.read()["rev"]
            gate.wait(timeout=4)
            try:
                return client.save(rev, {"profile": {"name": name}})["profile"]["name"]
            except Conflict:
                return None
        with ThreadPoolExecutor(2) as pool:
            winners = [v for v in pool.map(write, ["甲", "乙"]) if v]
        self.assertEqual(winners, [self.ws.read()["profile"]["name"]])
        self.assertEqual(self.ws.read()["rev"], 1)

    def test_mac_busy_never_serialized_or_restored(self):
        mac = appointment("mac-123", "MAC_PRIVATE_SENTINEL")
        manual = appointment("manual1", "手动会议")
        imported = appointment("ics-a", "导入日历")
        state = self.ws.save(0, {"busy": [mac,manual,imported]})
        self.assertEqual(state["busy"], [manual,imported])
        raw = self.path.read_bytes()
        self.assertNotIn(b"MAC_PRIVATE_SENTINEL",raw)
        backup = self.ws.backup()
        backup["busy"].append(mac)
        self.ws.restore(1, backup)
        self.assertEqual(Workspace(self.path).backup()["busy"],[manual,imported])
        self.assertNotIn(b"mac-123",self.path.read_bytes())

    def test_confirmed_plan_and_failed_dependency_edits_are_atomic(self):
        base = self.ws.save(0, {
            "tasks": [job("read", done=True), job("write", depends=["read"]), job("review",depends=["write"])],
            "blocks": [block("write","09:00","09:30"),block("review","09:30","10:00")],
        })
        for invalid in [
            {"tasks": [job("X", depends=["missing"])]},
            {"tasks": [job("a", depends=["b"]),job("b", depends=["a"])]},
            {"tasks": [job("x",depends=["x"])]},
            {"tasks": [job("a"),job("a")]},
            {"tasks": [job("x",minutes=0)]},
            {"tasks": [job("x",priority=9)]},
            {"tasks": [job("x",locked=[block("x","12:00","11:00")])]},
            {"tasks": [job("x",earliest="2030-01-04T09:00",due="2030-01-03T23:00")]},
            {"blocks": [block("unknown","10:00","11:00")]},
            {"blocks": [block("write","09:00","09:30"),block("review","09:14","09:44")]},
            {"blocks": [block("review","09:00","09:30"),block("write","09:30","10:00")]},
        ]:
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                self.ws.save(1, invalid)
            self.assertEqual(self.ws.read(),base)

    def test_private_note_removal_keeps_draft_and_its_public_references(self):
        saved = self.ws.save(0, notes_and_drafts())
        backup = json.loads(json.dumps(self.ws.backup(),ensure_ascii=False))
        updated = self.ws.save(1, {"notes": []})
        self.assertEqual(updated["drafts"][0]["sourceIds"], ["public-1"])
        self.assertEqual(updated["drafts"][0]["text"], "文稿正文")
        self.assertEqual(saved["drafts"][0]["sourceIds"], ["public-1","local-123"])
        restored = self.ws.restore(2, backup)
        self.assertEqual(restored["notes"],saved["notes"])
        self.assertEqual(restored["drafts"],saved["drafts"])
        backup["notes"]=[]
        self.assertEqual(self.ws.restore(3,backup)["drafts"][0]["sourceIds"],["public-1"])

    def test_malformed_updates_do_not_advance_revision(self):
        for bad in [
            {"rev": 7}, {"unknown": []}, {"settings": {"start": "19:00"}},
            {"settings": {"workdays": [0]}}, {"settings": {"buffer": -1}},
            {"settings": {"useMac": 0}}, {"profile": {"avoid": "x"}},
            {"profile": {"tone": "invalid"}}, {"profile": {"examples": [{}]}},
            {"drafts": [None]}, {"notes": [{"id":"public", "title":"n", "text":"bad"}]},
            {"busy": [{**appointment("bad","会议"),"start":"bad"}]},
            {"drafts": [{**notes_and_drafts()["drafts"][0],"request": {"format":"oops"}}]},
        ]:
            with self.subTest(patch=bad), self.assertRaises(ValueError):
                self.ws.save(0,bad)
        with self.assertRaises(ValueError):
            self.ws.restore(0, {"tasks":[]})
        with self.assertRaises(ValueError):
            self.ws.save(False,{})
        self.assertEqual(self.ws.read()["rev"],0)


if __name__ == "__main__":
    unittest.main()

"""One local Daymark document, updated by optimistic revision within SQLite."""
from contextlib import closing, contextmanager
from copy import deepcopy
from datetime import datetime, time
import json
import os
from pathlib import Path
import sqlite3


class Conflict(Exception):
    """Another client already committed a newer workspace."""


_DEFAULT = {
    "rev": 0,
    "settings": {
        "workdays": [1, 2, 3, 4, 5], "start": "09:00", "end": "18:00",
        "breakStart": "12:00", "breakEnd": "13:00", "buffer": 10, "useMac": True,
    },
    "profile": {
        "name": "Akuya", "tone": "direct", "length": "short", "signature": "",
        "avoid": [], "examples": [], "greeting": "",
        "rules": "先给结论，再给下一步，简短直接，不寒暄。",
    },
    "tasks": [], "busy": [], "blocks": [], "notes": [], "drafts": [],
}
_REQUEST = {
    "prompt": "", "format": "chat", "audience": "", "facts": "",
    "tone": "", "length": "", "subject": "",
}
_TASK = {
    "priority": 2, "earliest": "", "due": "", "period": "any", "depends": [],
    "split": False, "chunk": 15, "locked": [], "done": False,
}
_KEYS = set(_DEFAULT) - {"rev"}
_TONES = ("warm", "formal", "direct")
_LENGTHS = ("normal", "short")


def _check(ok, why):
    if not ok:
        raise ValueError(why)


def _text(value):
    return isinstance(value, str) and bool(value.strip())


def _strings(values):
    return isinstance(values, list) and all(isinstance(s, str) for s in values)


def _object(data, base):
    _check(isinstance(data, dict) and data.keys() <= base.keys(), "请检查字段名称和格式。")
    result = {**deepcopy(base), **data}
    for key, value in base.items():
        _check(type(result[key]) is type(value), f"字段 {key} 格式不正确。")
    return result


def _stamp(s):
    _check(isinstance(s, str) and len(s) == 16 and s[10] == "T", "日期时间请用 YYYY-MM-DDTHH:MM。")
    dt = datetime.fromisoformat(s)
    _check(dt.isoformat(timespec="minutes") == s, "日期时间格式无效。")
    return dt


def _interval(row):
    _check(isinstance(row, dict), "需要起止时间。")
    start, end = _stamp(row.get("start")), _stamp(row.get("end"))
    _check(end > start, "结束时间必须晚于开始时间。")
    return start, end


def _settings(raw):
    s = _object(raw, _DEFAULT["settings"])
    days = s["workdays"]
    _check(all(type(n) is int and 1 <= n <= 7 for n in days) and len(set(days)) == len(days),
           "工作日应为不重复的 1 至 7。")
    _check(0 <= s["buffer"] <= 120, "缓冲应在 0–120 分钟内。")
    for a, b in (("start", "end"), ("breakStart", "breakEnd")):
        if a == "breakStart" and not s[a] and not s[b]:
            continue
        _check(len(s[a]) == len(s[b]) == 5 and time.fromisoformat(s[a]) < time.fromisoformat(s[b]),
               "请检查工作或休息时段。")
    return s


def _unique(rows):
    ids = set()
    for row in rows:
        _check(_text(row.get("id")) and row["id"] not in ids, "记录编号缺失或重复。")
        ids.add(row["id"])
        _check(_text(row.get("title")), "请填写记录标题。")
    return ids


def _schedule(state):
    tasks = state["tasks"]
    ids = _unique(tasks)
    children = {uid: [] for uid in ids}
    remaining = {}
    for row in tasks:
        uid = row["id"]
        for key, default in _TASK.items():
            row.setdefault(key, deepcopy(default))
            _check(type(row[key]) is type(default), f"任务的 {key} 格式有误。")
        _check(type(row.get("minutes")) is int and row["minutes"] > 0, "任务时长须为正整数。")
        _check(row["priority"] in (1, 2, 3) and row["period"] in ("any", "am", "pm", "evening"),
               "请检查优先级和时段偏好。")
        _check(not row["split"] or 0 < row["chunk"] <= row["minutes"], "最短块不能超过任务时长。")
        for key in ("earliest", "due"):
            if row[key]:
                _stamp(row[key])
        _check(not row["earliest"] or not row["due"] or row["earliest"] < row["due"],
               "截止时间必须晚于最早开始时间。")
        for entry in row["locked"]:
            _interval(entry)
        parents = row["depends"]
        _check(_strings(parents) and set(parents) <= ids and len(parents) == len(set(parents)),
               "前置任务不存在或重复。")
        for parent in parents:
            children[parent].append(uid)
        remaining[uid] = len(parents)
    ready = [uid for uid in remaining if remaining[uid] == 0]
    for uid in ready:
        for child in children[uid]:
            remaining[child] -= 1
            if not remaining[child]:
                ready.append(child)
    _check(len(ready) == len(tasks), "前置任务存在循环依赖。")

    _unique(state["busy"])
    for meeting in state["busy"]:
        _interval(meeting)
    by_id = {t["id"]: t for t in tasks}
    occupied = []
    spans = {}
    for block in state["blocks"]:
        _check(_text(block.get("task")) and block["task"] in ids, "计划引用了不存在的任务。")
        _interval(block)
        block.setdefault("locked", False)
        _check(type(block["locked"]) is bool, "请检查计划的锁定状态。")
        task = by_id[block["task"]]
        block["title"] = task["title"]
        if not task["done"]:
            start, end = block["start"], block["end"]
            occupied.append((start, end))
            left, right = spans.get(task["id"], (start, end))
            spans[task["id"]] = min(start, left), max(end, right)
    occupied.sort()
    _check(all(a[1] <= b[0] for a,b in zip(occupied, occupied[1:])), "未完成任务的安排发生重叠。")
    for uid, (start, _) in spans.items():
        for parent in by_id[uid]["depends"]:
            _check(parent not in spans or spans[parent][1] <= start, "前置任务必须先结束。")


def _validate(state):
    for name in ("tasks", "busy", "notes", "drafts", "blocks"):
        entries = state.get(name)
        _check(isinstance(entries, list) and all(isinstance(x, dict) for x in entries),
               f"{name} 必须是记录列表。")
    # Only the explicitly saved manual and imported calendar entries may persist.
    state["busy"] = [b for b in state["busy"] if not str(b.get("id", "")).startswith("mac-")]
    state["settings"] = _settings(state["settings"])
    profile = state["profile"] = _object(state["profile"], _DEFAULT["profile"])
    _check(profile["tone"] in _TONES and profile["length"] in _LENGTHS, "写作偏好无效。")
    _check(_strings(profile["avoid"]) and _strings(profile["examples"]), "请检查避免用词和样例。")
    _schedule(state)

    notes = _unique(state["notes"])
    for row in state["notes"]:
        _check(row["id"].startswith("local-") and _text(row.get("text")) and
               _strings(row.setdefault("tags", [])), "请检查私人笔记编号、正文和标签。")
    _unique(state["drafts"])
    for draft in state["drafts"]:
        _check(_text(draft.get("text")) and _text(draft.get("updated")), "请检查文稿正文和更新时间。")
        datetime.fromisoformat(draft["updated"])
        request = draft["request"] = _object(draft.get("request", {}), _REQUEST)
        _check(request["tone"] in ("", *_TONES) and request["length"] in ("", *_LENGTHS) and
               request["format"] in ("chat", "email", "summary", "followup"), "文稿参数不正确。")
        sources = draft.setdefault("sourceIds", [])
        _check(_strings(sources), "文稿引用应为列表。")
        draft["sourceIds"] = [s for s in sources if not s.startswith("local-") or s in notes]
    return state


def _encode(data):
    return json.dumps(data, ensure_ascii=False, allow_nan=False, separators=(",", ":"))


class Workspace:
    def __init__(self, path: Path):
        self.path = Path(path)
        # Never change the mode of an existing shared or system directory.
        try:
            self.path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            fd = os.open(self.path, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
            try:
                os.fchmod(fd, 0o600)
            finally:
                os.close(fd)
        except OSError as exc:
            raise ValueError("无法创建本机工作区文件。") from exc
        with self._connection(write=True) as db:
            db.execute("CREATE TABLE IF NOT EXISTS workspace "
                       "(slot INTEGER PRIMARY KEY CHECK(slot=1), document TEXT NOT NULL)")
            db.execute("INSERT OR IGNORE INTO workspace VALUES(1, ?)", (_encode(_DEFAULT),))

    @contextmanager
    def _connection(self, write=False):
        try:
            with closing(sqlite3.connect(self.path)) as db, db:
                if write:
                    db.execute("BEGIN IMMEDIATE")
                yield db
        except sqlite3.Error as exc:
            raise ValueError("本机工作区读写失败，请检查文件和磁盘空间。") from exc

    @staticmethod
    def _current(db):
        row = db.execute("SELECT document FROM workspace WHERE slot=1").fetchone()
        _check(row is not None, "工作区缺少主记录。")
        state = json.loads(row[0])
        _check(isinstance(state, dict) and state.keys() == _DEFAULT.keys()
               and type(state["rev"]) is int and state["rev"] >= 0, "工作区数据格式不正确。")
        return _validate(state)

    def read(self) -> dict:
        with self._connection() as db:
            return self._current(db)

    def backup(self) -> dict:
        return self.read()

    def save(self, rev: int, patch: dict) -> dict:
        return self._write(rev, patch, restore=False)

    def restore(self, rev: int, data: dict) -> dict:
        return self._write(rev, data, restore=True)

    def _write(self, rev, data, restore):
        _check(type(rev) is int and rev >= 0, "需要当前工作区的版本号。")
        _check(isinstance(data, dict), "请提供工作区对象。")
        with self._connection(write=True) as db:
            state = self._current(db)
            if rev != state["rev"]:
                raise Conflict("工作区已在其他页面更新，请刷新后再保存。")
            if restore:
                _check(_KEYS <= data.keys() <= _DEFAULT.keys(), "备份字段不完整或不受支持。")
                state = deepcopy(_DEFAULT)
            else:
                _check(data.keys() <= _KEYS, "不能直接修改版本号或保存未知字段。")
            for key in data.keys() & _KEYS:
                value = deepcopy(data[key])
                if key in ("settings", "profile"):
                    _check(isinstance(value, dict), f"{key} 需要对象。")
                    state[key].update(value)
                else:
                    state[key] = value
            try:
                state = _validate(state)
                state["rev"] = rev + 1
                payload = _encode(state)
            except (TypeError, KeyError, OverflowError, RecursionError) as exc:
                raise ValueError("工作区字段不正确，请检查输入。") from exc
            db.execute("UPDATE workspace SET document=? WHERE slot=1", (payload,))
            return state

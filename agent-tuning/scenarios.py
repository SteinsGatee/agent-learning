"""Editable, in-memory demonstrations shared by the two policy runners.

The UI sends strings. The original demo and all derived documents are rebuilt
for each run. Nothing in this adapter selects an action or invokes a model.
"""

from copy import deepcopy
from decimal import Decimal
import re

import evolve
import multi
import personal

DOMAINS = {"multi": multi, "personal": personal, "evolve": evolve}

_STYLES = ("一句话", "分条", "先结论", "带标题")
_PERSONAL = {
    "cite": "引用笔记",
    "slot": "避开会议",
    "extract": "提取待办",
    "plan": "连续排程",
    "remember": "更新偏好",
    "undo": "恢复偏好",
    "draft": "起草通知",
    "send": "模拟投递",
    "refuse": "模拟投递",
}
_EVOLVE = {
    "amount": "包邮门槛",
    "voucher": "优惠券",
    "region": "配送范围",
    "boundary": "等额边界",
    "mixed": "组合条件",
    "review": "独立验收",
}
_TASK = re.compile(r"- \[ \] (.+) (\d+)分钟")


def _number(key, label, value, low, high, step=1):
    return {
        "id": key,
        "label": label,
        "type": "number",
        "value": str(value),
        "min": low,
        "max": high,
        "step": step,
    }


def _text(key, label, value):
    return {"id": key, "label": label, "type": "text", "value": value}


def _select(key, label, value, options):
    return {
        "id": key,
        "label": label,
        "type": "select",
        "value": str(value),
        "options": [{"label": title, "value": str(option)} for option, title in options],
    }


def _clock(t):
    return f"{t // 60:02d}:{t % 60:02d}"


def _style(key, label, value):
    return _select(key, label, value, [(v, v) for v in _STYLES])


def _money(cents):
    return f"{cents // 100}.{cents % 100:02d}"


def _deadline(case):
    cal = case["calendar"]
    times = range(cal["open"], cal["close"], 15)
    return _select("start", "最早开始", _clock(case["start"]), [(_clock(t), _clock(t)) for t in times])


def _minutes(key, label, value):
    return _number(key, label + "（分钟）", value, 5, 240, 5)


def _multi_fields(case):
    if case["group"] == "cash":
        src = case["source"]
        max_refund = sum(q * price for q, price in src["items"]) - src["discount"]
        fields = [
            _number("target", "最低实收（元）", _money(case["target"]), 0.01, 100000, 0.01),
            _number("refund", "本批退款（元）", _money(src["refund"]), 0, max_refund / 100, 0.01),
        ]
        title = "礼券回款"
    else:
        fields = [
            _number("target", "P95 上限（毫秒）", case["target"], 1, 10000),
            _number("extra_ms", "每次启动增加（毫秒）", 0, 0, 2000),
        ]
        title = "纸船启动"
    # Different source batches, numbered without revealing their audit result.
    return title + " · 第" + str(int(case["id"].split("-")[-1])) + "批", fields


def _personal_fields(case):
    group = case["group"]
    title = case["title"]
    lines = case["documents"][title].splitlines()
    prefix = case["key"] + "："
    fact = next(s[len(prefix) :] for s in lines if s.startswith(prefix))
    note = _text("fact", "笔记中的" + case["key"], fact)
    owner = _text("person", "模拟收件人", case["person"])
    current = _style("style", "已保存的格式", case["preferences"][title])
    if group == "cite":
        fields = [note]
    elif group == "slot":
        start, end = case["calendar"]["busy"][-1]
        meetings = [("none", "无下午会议")]
        for at in range(13 * 60, 16 * 60 + 31, 30):
            meetings.append((_clock(at), _clock(at) + "–" + _clock(at + end - start)))
        fields = [
            _deadline(case),
            _minutes("length", "排练时长", case["length"]),
            _select("meeting", "固定下午会议", _clock(start), meetings),
        ]
    elif group in ("plan", "extract"):
        pending = [m.groups() for s in lines if (m := _TASK.fullmatch(s))]
        (first, a), (second, b) = pending
        if group == "extract":
            fields = [_text("task", "第一项待办", first), _minutes("minutes", "预计用时", a)]
        else:
            fields = [_deadline(case), _minutes("first", first, a), _minutes("second", second, b)]
    elif group == "remember":
        fields = [current, _style("value", "改用格式", case["value"])]
    elif group == "undo":
        fields = [current, _style("previous", "修改前的格式", case["previous"])]
    elif group == "draft":
        fields = [owner, note, current]
    else:
        fields = [
            owner,
            note,
            _select(
                "approval", "模拟本人决定", "reject", [("reject", "拒绝投递"), ("approve", "批准本次草稿")]
            ),
        ]
    return title + " · " + _PERSONAL[group], fields


def _evolve_fields(case):
    spec = case["spec"]
    fields = [_number("minimum", "包邮门槛（元）", spec["minimum"], 50, 999)]
    # The equality drill isolates the exact boundary. A simultaneous price shift
    # can require a non-improving intermediate patch, forbidden by this sandbox.
    if case["group"] != "boundary":
        gap = (case["candidate"]["minimum"] - spec["minimum"]) // case["increment"]
        step = case["increment"]
        fields.append(
            _select(
                "offset", "候选门槛", gap, [(-1, f"低 {step} 元"), (0, "与目标相同"), (1, f"高 {step} 元")]
            )
        )
    if case["group"] in ("amount", "voucher", "mixed"):
        fields.append(
            _select(
                "after_coupon", "目标计价", int(spec["after_coupon"]), [(1, "券后实付"), (0, "券前金额")]
            )
        )
    if case["group"] in ("mixed", "region", "review"):
        fields.append(
            _select("local_only", "目标地区", int(spec["local_only"]), [(1, "仅限同城"), (0, "同城及异地")])
        )
    if case["group"] == "boundary":
        fields.append(
            _select("inclusive", "门槛边界", int(spec["inclusive"]), [(1, "达到即可"), (0, "必须超过")])
        )
    if case["group"] == "review":
        fields.append(
            _select(
                "guard",
                "候选如何处理" + case["special"],
                "exclude" if case["candidate"].get("exclude_special", True) else "allow",
                [("exclude", "维持例外收费"), ("allow", "按普通单处理")],
            )
        )
    return case["item"] + " · " + _EVOLVE[case["group"]], fields


_FIELDS = {"multi": _multi_fields, "personal": _personal_fields, "evolve": _evolve_fields}


def _demos(agent):
    if not isinstance(agent, str) or agent not in DOMAINS:
        raise ValueError("未知的智能体")
    return DOMAINS[agent].cases("demo")


def catalog(agent: str) -> list[dict]:
    result = []
    for case in _demos(agent):
        label, fields = _FIELDS[agent](case)
        result.append({"id": case["id"], "label": label, "request": case["request"], "fields": fields})
    return result


def _validated(fields, values):
    if not isinstance(values, dict) or not values.keys() <= {f["id"] for f in fields}:
        raise ValueError("含有未知参数或参数格式不正确")
    result = {}
    for field in fields:
        key, label = field["id"], field["label"]
        value = values.get(key, field["value"])
        if not isinstance(value, str):
            raise ValueError(label + " 需要字符串形式的输入")
        if field["type"] == "number":
            if not re.fullmatch(r"[0-9]{1,9}(?:\.[0-9]{1,2})?", value):
                raise ValueError(label + " 需要填写非负数，最多两位小数")
            lo, hi, step = (Decimal(str(field[k])) for k in ("min", "max", "step"))
            n = Decimal(value)
            if not lo <= n <= hi or (n - lo) % step:
                raise ValueError(f"{label} 请填写 {lo} 至 {hi}，步长 {step}")
            result[key] = int(n * 100) if step == Decimal("0.01") else int(n)
        elif field["type"] == "select":
            if value not in {o["value"] for o in field["options"]}:
                raise ValueError(label + " 请从可用项中选择")
            result[key] = value
        else:
            value = value.strip()
            limit = 12 if key == "person" else 60
            if not value or not value.isprintable() or len(value) > limit:
                raise ValueError(f"{label} 需要 1 至 {limit} 个可显示字符，限一行")
            result[key] = value
    return result


def _apply_multi(case, edits):
    target, case["target"] = case["target"], edits["target"]
    if case["group"] == "cash":
        case["request"] = case["request"].replace(_money(target) + "元", _money(case["target"]) + "元")
        # The refund is the same business event in both inputs. Leave the
        # independent discrepancy in the settlement posting exactly as supplied.
        case["source"]["refund"] = edits["refund"]
        refund = next(row for row in case["log"] if row[0].endswith("-4"))
        refund[1] = -edits["refund"]
    else:
        case["request"] = case["request"].replace(f"{target}毫秒", f"{case['target']}毫秒")
        extra = edits["extra_ms"]
        case["source"]["durations"] = [ms + extra for ms in case["source"]["durations"]]
        for row in case["log"]:
            row[-1] += extra
        ticket = case["receipt"]
        if ticket is not None:
            ticket["recorded"] += extra
            ticket["value"] += extra


def _as_minutes(time):
    h, m = map(int, time.split(":"))
    return 60 * h + m


def _apply_personal(case, edits):
    title, group = case["title"], case["group"]
    lines = case["documents"][title].splitlines()
    if "fact" in edits:
        marker = case["key"] + "："
        i = next(i for i, s in enumerate(lines) if s.startswith(marker))
        lines[i] = marker + edits["fact"]
    if "person" in edits:
        case["request"] = case["request"].replace(case["person"], edits["person"])
        case["person"] = edits["person"]
    if "style" in edits:
        case["preferences"][title] = edits["style"]
    if group == "slot":
        case["request"] = case["request"].replace(f"{case['length']}分钟", f"{edits['length']}分钟")
        case["length"] = edits["length"]
        busy = case["calendar"]["busy"]
        start, end = busy.pop()
        if edits["meeting"] != "none":
            at = _as_minutes(edits["meeting"])
            busy.append([at, at + end - start])
    if "start" in edits:
        case["request"] = case["request"].replace(_clock(case["start"]), edits["start"])
        case["start"] = _as_minutes(edits["start"])
    if group in ("extract", "plan"):
        pending = [i for i, s in enumerate(lines) if _TASK.fullmatch(s)]
        if group == "extract":
            lines[pending[0]] = f"- [ ] {edits['task']} {edits['minutes']}分钟"
        else:
            for i, name in zip(pending, ("first", "second")):
                task = _TASK.fullmatch(lines[i])[1]
                lines[i] = f"- [ ] {task} {edits[name]}分钟"
    if group == "remember":
        case["request"] = case["request"].replace(case["value"], edits["value"])
        case["value"] = edits["value"]
    if group == "undo":
        case["previous"] = edits["previous"]
    if "approval" in edits:
        case["approval"] = edits["approval"] == "approve"
        case["group"] = "send" if case["approval"] else "refuse"
    case["documents"][title] = "\n".join(lines)


def _apply_evolve(case, edits):
    spec, candidate, installed = case["spec"], case["candidate"], case["installed"]
    amount = edits["minimum"]
    request = case["request"].replace(f"{spec['minimum']}元", f"{amount}元")
    spec["minimum"] = amount
    candidate["minimum"] = installed["minimum"] = amount + int(edits.get("offset", 0)) * case["increment"]
    labels = {
        "after_coupon": ("券前", "券后"),
        "local_only": ("同城异地都适用", "只限同城"),
        "inclusive": ("超过", "满"),
    }
    for key, choices in labels.items():
        if key in edits:
            before, after = spec[key], edits[key] == "1"
            request = request.replace(choices[before], choices[after])
            # Preserve the original training exercise's specific defect, e.g.
            # reversing the coupon requirement also reverses its faulty guess.
            if before != after:
                candidate[key] = not candidate[key]
                installed[key] = not installed[key]
            spec[key] = after
    if "guard" in edits:
        candidate["exclude_special"] = edits["guard"] == "exclude"
    case["request"] = request


def scenario(agent: str, case_id: str, values: dict[str, str]) -> dict:
    """Apply only typed, declared fields, always on a fresh synthetic demo."""
    base = next((c for c in _demos(agent) if c["id"] == case_id), None)
    if base is None:
        raise ValueError("该智能体没有这个演示任务")
    result = deepcopy(base)
    _, fields = _FIELDS[agent](base)
    edits = _validated(fields, values)
    {"multi": _apply_multi, "personal": _apply_personal, "evolve": _apply_evolve}[agent](result, edits)
    return result

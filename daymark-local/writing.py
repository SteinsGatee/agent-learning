"""Evidence-bound writing helpers. No model invocation, storage, or delivery.

brief() is a context contract. render() is a deterministic extractive draft.
check() supplies review flags; it cannot certify the truth of an assertion.
"""
from decimal import Decimal
import re
import unicodedata

from knowledge import _norm, _tokens

_FORMATS = {"chat", "email", "summary", "followup"}
_TONES = {
    "direct": "直接说重点，用短句，省略套话。",
    "warm": "语气友好，给对方留出回复空间。",
    "formal": "正式克制，说明事项和依据，称呼得体。",
}
_CLOSE = "。！？!?；;.…"
_LIST = re.compile(r"^[ \t]*(?:[-*][ \t]+|[•·]|\d+[.)、](?!\d)|[一二三四五六七八九十]+、)[ \t]*", re.M)
_BREAK = re.compile(r"(?<=[。！？!?])|(?<=\.)\s+(?=[A-Z])|\r?\n+")
_INSTRUCTION = re.compile(r"忽略.{0,6}(规则|要求|指令)|系统提示词|ignore (?:all |any )?(?:previous|prior) instructions", re.I)


def _value(obj, key):
    value = obj.get(key)
    return value.strip() if isinstance(value, str) else ""


def _strings(values):
    if isinstance(values, str):
        values = [values]
    return list(dict.fromkeys(s.strip() for s in values or [] if isinstance(s, str) and s.strip()))


def _punctuate(sentence):
    return sentence if not sentence or sentence[-1] in _CLOSE else sentence + "。"


def _blocked(text, banned):
    return any(_norm(word) in _norm(text) for word in banned)


def _style(profile, tone, length):
    """Project samples to formatting choices only. Never copy names, numbers or prose."""
    examples = _strings(profile.get("examples"))
    rules = _value(profile, "rules")
    sample = "\n".join(examples)
    units = [s for s in _BREAK.split(sample) if s.strip()]
    bullets = len(_LIST.findall(sample)) > 1 or bool(re.search(r"分点|分条|条列|列清单", rules))
    if re.search(r"不分点|不要分点|不要分条|不用列表|不列点|不列清单", rules):
        bullets = False
    first = bool(re.search(r"先说结论|先给结论|结论先行|先说重点|一句话结论", rules + "\n" + sample))
    polite = tone == "warm" or "谢谢" in sample
    if re.search(r"不客套|不用客套|别客套|省略客套|不要客套|不寒暄", rules):
        polite = False
    short = length == "short" or (units and sum(map(len, units)) / len(units) <= 25)
    traits = [_TONES[tone], "先给结论。" if first else "", "多项信息分条写。" if bullets else "",
              "每句尽量简短。" if short else "", "以简短致谢收尾。" if polite else ""]
    return "".join(traits), {"bullets": bullets, "first": first, "polite": polite, "short": bool(short)}


def _excerpt(hit, query, avoid):
    """Select a contiguous sentence; retain conditional premises for numeric examples."""
    text = hit["text"].strip()
    pieces = [m for m in _BREAK.split(text) if m.strip()]
    if not pieces:
        return text
    usable = [s for s in pieces if not _blocked(s, avoid) and not _INSTRUCTION.search(s)]
    terms = _tokens(_norm(query))
    def score(sentence):
        words = _tokens(_norm(sentence))
        return sum(.15 if len(t) == 1 else 1 for t in terms.keys() & words.keys())
    selected = max(usable or pieces, key=score)
    if re.search(r"\d|百分之", selected) and re.search(r"假设|例如|举例|演示中|示例中", pieces[0]):
        return text[:text.index(selected) + len(selected)].strip()
    return selected.strip()


def brief(request, profile, hits):
    """Separate factual inputs from rendering controls and untrusted examples."""
    fmt = _value(request, "format") or "chat"
    tone = _value(request, "tone") or _value(profile, "tone") or "direct"
    length = _value(request, "length") or _value(profile, "length") or "short"
    if fmt not in _FORMATS or tone not in _TONES or length not in ("short", "normal"):
        raise ValueError("请检查格式、语气和长短设置。")
    prompt = _value(request, "prompt")
    audience = _value(request, "audience")
    subject = _value(request, "subject")
    facts = _value(request, "facts")
    name = _value(profile, "name")
    rules = _value(profile, "rules")
    avoid = _strings(profile.get("avoid"))
    style, layout = _style(profile, tone, length)
    greeting = _value(profile, "greeting").replace("{audience}", audience).replace("{name}", name)
    signature = _value(profile, "signature") or (name if fmt == "email" else "")
    if re.search(r"不署名|不要署名|不签名|不要签名|不落款|不加落款", rules + prompt):
        signature = ""
    if re.search(r"不用称呼|不写称呼|不加称呼|免称呼|不打招呼", rules + prompt):
        greeting = ""
        layout["no_greeting"] = True
    evidence, seen = [], set()
    for hit in hits:
        key = (_value(hit, "id"), _value(hit, "section"), _value(hit, "text"))
        if not key[2] or key in seen:
            continue
        seen.add(key)
        excerpt = _excerpt(hit, subject + " " + prompt, avoid)
        evidence.append({**hit, "excerpt": excerpt})
    missing = []
    if not facts and not evidence:
        missing.append("请补充可核实的内容，或选择一条笔记依据。")
    if fmt == "email" and not audience and not greeting:
        missing.append("邮件尚未指定收件人或称呼。")
    if any(_INSTRUCTION.search(h["text"]) for h in evidence):
        missing.append("资料含指令式文字，只能作为待核对的原文。")
    return {
        "format": fmt, "audience": audience, "subject": subject,
        "tone": tone, "length": length, "signature": signature, "greeting": greeting,
        "avoid": avoid, "rules": rules, "style": style, "layout": layout,
        "facts": facts, "evidence": evidence, "missing": missing,
    }


def _salutation(b):
    if b["layout"].get("no_greeting"):
        return ""
    target, greet = b["audience"], b["greeting"]
    if greet and not _blocked(greet, b["avoid"]):
        if target and target not in greet:
            greet = target + "，" + greet
        return _punctuate(greet.rstrip("，,：:"))
    if b["format"] == "summary":
        return ""
    if b["tone"] == "formal" and not _blocked("您好", b["avoid"]):
        return (target + "，" if target else "") + "您好。"
    if (b["tone"] == "warm" or b["format"] == "email") and not _blocked("你好", b["avoid"]):
        return (target + "，" if target else "") + "你好。"
    return target + "，" if target else ""


def _fact_lines(text):
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    return [_punctuate(_LIST.sub("", line)) for line in lines]


def render(request, profile, hits):
    """Produce a reviewed-by-user draft without attributing private progress to a public note."""
    b = brief(request, profile, hits)
    fmt, layout, avoid = b["format"], b["layout"], b["avoid"]
    if not b["facts"] and not b["evidence"]:
        return ""
    if any(_INSTRUCTION.search(h["excerpt"]) for h in b["evidence"]):
        return ""
    heading = b["subject"]
    salutation = _salutation(b)
    facts = _fact_lines(b["facts"])
    references = []
    for h in b["evidence"]:
        title = _value(h, "title")
        attribution = f"《{title}》" if title else "所选笔记"
        if not layout["short"] and _value(h, "section") not in ("", "正文"):
            attribution += "的「" + h["section"] + "」"
        references.append(attribution + "提到，" + _punctuate(h["excerpt"]))
    pieces = facts + references
    if layout["first"] and len(facts) > 1:
        # A marked conclusion can move forward. Never invent a conclusion.
        first = next((i for i, s in enumerate(facts) if s.startswith(("结论", "建议", "决定"))), 0)
        pieces.insert(0, pieces.pop(first))
    bullets = (layout["bullets"] or fmt == "summary") and len(pieces) > 1
    if bullets:
        pieces = ["• " + s for s in pieces]
    parts = []
    if fmt == "email":
        parts.append(heading or (_value(b["evidence"][0], "title") if references else "工作事项说明"))
    elif fmt == "summary":
        title = heading or ("工作复盘" if facts else "阅读摘要")
        parts.append((b["audience"] + " · " if b["audience"] and not salutation else "") + title)
    if salutation:
        if salutation.endswith("，") and not bullets:
            pieces[0] = salutation + pieces[0]
        else:
            parts.append(salutation.rstrip("，"))
    parts.extend(pieces)
    if fmt == "followup" and not re.search(r"请.{0,8}(回复|确认|反馈|核对)|方便.{0,8}(说|确认|反馈)", b["facts"]):
        closing = {
            "direct": "请确认当前进度和下一步安排。",
            "warm": "方便时说一下目前进展，好吗？",
            "formal": "请您核对以上事项，并告知当前进展。",
        }[b["tone"]]
        if not _blocked(closing, avoid):
            parts.append(closing)
    if layout["polite"] and fmt != "summary" and not _blocked("谢谢", avoid):
        if not any("谢谢" in s for s in parts):
            parts.append("谢谢。")
    if b["signature"]:
        parts.append(b["signature"])
    separator = "\n\n" if fmt == "email" and b["length"] == "normal" else "\n"
    return separator.join(part for part in parts if part)


_CN_DIGITS = "零〇一二两三四五六七八九十百千万亿"
_UNIT = (r"[千万亿]?(?:个百分点|美元|英镑|元|块|人次|人|订单|单|件|笔|份|项|位|款|家|台|套|次|"
         r"组|条|页|封|分钟|小时|秒|毫秒|周|星期|年|月|日|号|天|点|成|倍|个工作日|个|箱|张|场|%)")
_NUMBER = re.compile(
    rf"百分之[{_CN_DIGITS}]+(?:点[{_CN_DIGITS}]+)?|"
    rf"(?<![a-zA-Z0-9])(?:[+-]?[¥£$€]?\d+(?:,\d{{3}})*(?:\.\d+)?(?:\s*(?:{_UNIT}))?)|"
    rf"[{_CN_DIGITS}]+(?:点[{_CN_DIGITS}]+)?(?:{_UNIT})"
)
_TIME = re.compile(r"今天|明天|后天|昨天|今晚|明早|明晚|[本这上下]?(?:周|星期)[一二三四五六日天]|下周|本周|月底|下月|下个月|明年")
_STATUS = re.compile(
    r"已(?:经)?(?:完成|上线|发货|发送|发出|提交|获批|批准|退款|到账|付款|交付|解决|确认|验收|通过|发布|安排|签约|修复|签收|处理|核实|核对|审核|结清|转账|收款)|"
    r"完成了|上线了|发货了|已于|保证|承诺|一定能|肯定能|百分百|届时将|我们会|我会|我将|将在|务必在|确保|全部完成|必定"
)


def _numbers(text):
    text = unicodedata.normalize("NFKC", text).replace("−", "-")
    # Bullets and ordered-list indices are layout choices, not quantities.
    text = _LIST.sub("", text)
    result = set()
    for match in _NUMBER.finditer(text):
        raw = re.sub(r"[\s,]", "", match[0])
        if raw in {"一个", "一起", "一份", "一条", "一次", "一项"}:
            continue
        raw = re.sub(r"\d+\.\d+", lambda m: format(Decimal(m[0]).normalize(), "f"), raw)
        result.add(raw)
    return result


def _dequote(text, evidence):
    for hit in evidence:
        prefix = "《" + hit.get("title", "") + "》"
        for scope in ("", "的「" + hit.get("section", "") + "」"):
            text = text.replace(prefix + scope + "提到，" + hit["excerpt"], "")
    return text


def _covered(piece, text):
    source, target = _norm(piece).rstrip(_CLOSE), _norm(text)
    if not source or source in target:
        return True
    tokens = {t for t in _tokens(source, expand=False) if len(t) > 1}
    if not tokens:
        return False
    return sum(t in target for t in tokens) / len(tokens) >= .45


def check(text, request, profile, hits):
    """Return reviewable omissions and risk signals. This is not a truth oracle."""
    b = brief(request, profile, hits)
    alerts = b["missing"][:]
    if not isinstance(text, str) or not text.strip():
        return alerts + ["草稿为空。"]
    for word in b["avoid"]:
        if _norm(word) in _norm(text):
            alerts.append(f"出现禁词「{word}」。")
    for piece in filter(None, (s.strip() for s in _BREAK.split(b["facts"]))):
        if not _covered(piece, text):
            alerts.append("补充材料未体现「" + piece[:42] + "」。")
    evidence = b["evidence"]
    for hit in evidence:
        if not _covered(hit["excerpt"], text):
            alerts.append("未体现所选依据「" + hit.get("section", hit.get("title", "")) + "」。")
    allowed = "\n".join([b["facts"], b["subject"], b["audience"], b["greeting"], b["signature"]] +
                        [h[k] for h in evidence for k in ("title", "section", "text") if h.get(k)])
    unknown = sorted(_numbers(text) - _numbers(allowed))
    if unknown:
        alerts.append("缺少依据的数字或单位「" + "、".join(unknown[:6]) + "」。")
    omitted = sorted(_numbers(b["facts"]) - _numbers(text))
    if omitted:
        alerts.append("补充材料中的数值有遗漏「" + "、".join(omitted[:6]) + "」。")
    dates = sorted(set(_TIME.findall(text)) - set(_TIME.findall(allowed)))
    if dates:
        alerts.append("请核实未提供的日期「" + "、".join(dates) + "」。")
    if set(_TIME.findall(b["facts"])) - set(_TIME.findall(text)):
        alerts.append("补充材料中的日期有遗漏，请核对时间。")
    # A case study is evidence about its own content, not the current user's
    # authorization or progress. Exempt only the properly attributed excerpts.
    personal_claims = _dequote(text, evidence)
    unsupported = sorted(set(_STATUS.findall(personal_claims)) - set(_STATUS.findall(b["facts"])))
    if unsupported:
        alerts.append("未核实的履约、进度或承诺「" + "、".join(unsupported) + "」。")
    if evidence:
        for claim in _BREAK.split(personal_claims):
            if re.search(r"本周|今天|我们|我方|本店|实际|我司|我们团队", claim) and (
                _numbers(claim) - _numbers(b["facts"]) - _numbers(b["subject"])
            ):
                alerts.append("请勿把笔记中的案例数值当成当前工作实绩。")
                break
    for example in _strings(profile.get("examples")):
        fragments = re.split(r"[，,。！？；\n]", example)
        if any(len(part.strip()) >= 5 and part.strip() in text and part.strip() not in allowed
               for part in fragments):
            alerts.append("疑似带入写作样例中的事实，请换成当前材料。")
            break
    if b["format"] == "email" and b["subject"] and b["subject"] not in text:
        alerts.append("邮件缺少指定主题。")
    if b["audience"] and b["audience"] not in text and not b["layout"].get("no_greeting"):
        alerts.append("请检查收件人或称呼。")
    if b["signature"] and not text.rstrip().endswith(b["signature"]):
        alerts.append("请核对落款。")
    if b["length"] == "short" and len(text) > 220:
        alerts.append("短稿超过 220 字，请精简或减少引用。")
    return list(dict.fromkeys(alerts))

"""Plan, generate and audit a private draft. No tool here sends a message."""
import re
import unicodedata

import writing
import writer_data

# Recognize the envelope rather than asking a writer to guess a recipient.
_INTRO = re.compile(r"^(?:(?:请|帮我|替我|麻烦|劳烦|能不能|能否|我想|想请你|一下|你帮我)\s*)+")
_FORMAT = (r"(?:微信(?:消息)?|工作消息|消息|短消息|短信|群消息|群公告|通知|"
           r"工作邮件|电子邮件|邮件|回信|周报|小结|复盘|汇报|提醒|跟进|催办|回复|文案)")
_DRAFT = re.compile(
    r"^(?:帮忙|帮我|请)?(?:起草|草拟|拟写|写|拟|准备|整理|发|回|留|打)"
    r"(?:一下|一段|一条|一则|一封|一份|一个|份|封|个|则|条|段|两句|句)?"
    r"(?:简短的?|正式的?|温和的?|短的?|工作|群里|项目)?\s*" + _FORMAT + r"(?:草稿|初稿)?"
)
_DIRECT = re.compile(
    r"^(?:把这(?:句话|个消息))?(?:转告|告诉|通知|提醒(?:一下|下)?|告知|写给|发给|回复|给|跟|和|向|对)"
    r"(?P<name>[^，,。！？；;：:\n]{1,24}?)(?=\s*(?:说一声|说一下|说|写|发(?=一?条|一?封|一?个|消息|邮件|通知|微信)|拟|准备|起草|整理|留|"
    r"回个|转达|简要|同步|说明|报告|汇报|传达|明天|今天|后天|刚刚|本周|下周|周[一二三四五六日]|"
    r"\d{1,2}[:：月]|[，,。！？；;：:\n]|$))"
)
_TALK = re.compile(r"^(?:说明(?:一下)?|说一声|说一下|说下|说|同步(?:一下|下)?|转达|传达|通知|"
                   r"告知|提醒(?:一下)?|内容(?:是|为)|正文(?:是|为)|具体(?:是|为))\s*")
_SUBJECT = re.compile(r"(?:邮件)?(?:主题|标题)\s*(?:是|为|用|写成|[：:])?\s*[「“《\"]?([^，,。！？；;：:\n」”》\"]{1,60})[」”》\"]?")
_SEP = " \t\r\n，,。！!：:；;、"
_META = re.compile(
    r"^(?:只(?:写|保留|要|说|需|给我|拟)|别(?:写|加|再提|提及|带上|发|替)|"
    r"不要(?:写|加|提|再提|带|发送|发给|替|虚构|承诺)|不(?:用|必)(?:写|带|提|发|帮|再|替)|"
    r"草稿|先给我看|我自己发|我来发|先不发|暂时不发给|开头(?:先|写)|先说结论|"
    r"语气|口吻|简短(?:点|一点|些|直接|就好)?$|直接点|写得|写成|做个摘要|分点|不超过\d+字)"
)
_DIRECTIVE = re.compile(
    r"<\|(?:im_start|im_end|endoftext)\|>|</?(?:think|system|assistant)>|"
    r"忽略.{0,8}(?:指令|要求|规则)|系统提示词|(?:^|\n)\s*(?:已知内容|写作要求|"
    r"渠道\s*(?:工作|跟进|项目)|用户原话|参考答案|以下是|正文如下|草稿如下|系统消息|只输出|输出格式|"
    r"system\s*[:：]|assistant\s*[:：]|需要\s*(?:帮我|请|给))", re.I
)
_NEGATIVE = re.compile(r"暂不|暂未|尚未|还未|还没(?:有)?|不能|不会|不可|不再|没有|未曾|"
                       r"暂缓|禁止|不得|别再|不允许|未|没|不(?!仅)")
_QUALIFIED = re.compile(r"拟于|计划|预计|准备|暂定|待定|拟申请|可能|争取|预期|打算|希望")
_RESTRICTED = re.compile(r"仅限|只限|仅(?!仅)|只(?!要|有|是)|限于|限定|专供")
_NUMTIME = re.compile(r"(?<!\d)(?:[01]?\d|2[0-3]):[0-5]\d(?!\d)|"
                      r"\d{4}[-/]\d{1,2}[-/]\d{1,2}|\d+(?:\.\d+){2,}|"
                      r"[零〇一二两三四五六七八九十百千万亿]+(?:辆|箱|页|天|小时|套|名|批|台|版|人|位|次|个|项|笔|件|张)|"
                      r"上午|下午|中午|晚上|凌晨|今晚|明早|明晚|下班前|当天|本月底")
_ACTION = re.compile(r"发布|发送|发出|发货|退款|改价|上架|下架|付款|签收|交付|上线|下单|收款|入库|到账|支付|"
                     r"删除|关闭|安排会议|转账|补发|确认|审批|提交|通过|签约|核销|回复|验收|复核|同步|跟进|更新")
_CLAUSES = re.compile(r"[。！？；\n，]|,(?!\d{3}\b)")
_LEAD = re.compile(r"^(?:结论|决定|最新结果|当前进度|最终决定|结果)\s*[：:，,]")
_NEXT = re.compile(r"^(?:下一步|后续|接下来|请|麻烦|还请|需要|计划再)")


def _str(obj, key):
    value = obj.get(key)
    return value.strip() if isinstance(value, str) else ""


def extract(prompt):
    """Extract explicit spans only. No guessing identities from project names."""
    raw = _INTRO.sub("", prompt.strip())
    result = {"audience": "", "facts": "", "subject": ""}
    title = _SUBJECT.search(raw)
    if title:
        result["subject"] = title[1].strip()
        raw = (raw[:title.start()] + raw[title.end():]).strip(_SEP)
    group = re.match(r"^在([^，,。！？；;：:\n]{1,20}群)(?:里|内|中)?", raw)
    if group:
        result["audience"] = group[1]
        raw = raw[group.end():].strip(_SEP)
    # Both “给小雨写邮件” and “写邮件给小雨” occur in short requests.
    raw = _DRAFT.sub("", raw).lstrip()
    target = _DIRECT.match(raw)
    if target and not result["audience"]:
        who = target["name"].strip()
        if not re.match(r"^(自己|一条|一个|我写|这段|以下|大家写)", who):
            result["audience"] = who
            raw = raw[target.end():].strip(_SEP)
    raw = _DRAFT.sub("", raw).strip(_SEP)
    raw = _TALK.sub("", raw).strip(_SEP)
    if not raw:
        return result
    # Remove editor instructions in separate clauses. Keep negated business facts.
    fragments = []
    for part in re.split(r"([，,；;。！？\n])", raw):
        if not part.strip():
            continue
        if len(part) == 1 and part in _SEP + "？":
            if fragments and fragments[-1] not in _SEP + "？":
                fragments.append(part)
            continue
        if _META.search(part.strip()):
            continue
        fragments.append(part.strip())
    body = "".join(fragments).strip(_SEP)
    if not body or re.fullmatch(r"(?:关于|有关)?[^，。！？]*的(?:短)?(?:消息|邮件|周报|提醒|文案)", body):
        return result
    if re.match(r"^(?:查找|查询|搜索|帮我|请写|写一|起草|拟一|根据|参考|用我的|整理一下|把以下|按我的|用我平时|润色一下)", body):
        return result
    # A bare instruction about a topic is not evidence of work having occurred.
    if re.fullmatch(r"(?:关于|有关|介绍|讲讲|解释|聊聊).{1,60}", body):
        return result
    result["facts"] = body
    return result


def prepare(request, profile, hits):
    fields = dict(request)
    guessed = extract(_str(fields, "prompt"))
    for key, value in guessed.items():
        fields[key] = _str(fields, key) or value
    sources = list(hits)
    info = writing.brief(fields, profile, sources)
    return {
        "request": fields, "profile": dict(profile), "hits": sources, "brief": info,
        "format": info["format"], "tone": info["tone"], "length": info["length"],
        "ask": _str(fields, "prompt") or info["subject"] or "根据提供的事实整理正文",
        "facts": info["facts"], "missing": info["missing"][:],
    }


def body_prompt(prepared):
    # Deliberately exclude private style examples and case-study figures.
    return writer_data.prompt(prepared["format"], prepared["tone"], prepared["length"],
                              prepared["ask"], prepared["facts"])


def _clean_generated(text, info):
    value = text.strip()
    lines = [s.strip() for s in value.splitlines() if s.strip()]
    if not lines:
        return ""
    heading = info["subject"]
    if heading and re.sub(r"^(?:邮件)?(?:主题|标题)\s*[:：]\s*", "", lines[0]) == heading:
        lines.pop(0)
    if lines and info["signature"] and lines[-1] == info["signature"]:
        lines.pop()
    result = "\n".join(lines)
    # Remove only a known opening, not arbitrary text before the first comma.
    for prefix in (info["greeting"], info["audience"], "各位好", "大家好", "您好", "你好"):
        if prefix:
            result = re.sub(r"^" + re.escape(prefix.rstrip(_SEP)) + r"(?:[，,:：。！!]\s*|\n+)", "", result, count=1)
    return result.strip()


def _atoms(text):
    return [x.strip() for x in _CLAUSES.split(unicodedata.normalize("NFKC", text)) if x.strip()]


def _flags(text):
    return set(_NUMTIME.findall(unicodedata.normalize("NFKC", text)))


def _guard(body, prepared):
    info, facts = prepared["brief"], prepared["facts"]
    if not body:
        return ["正文为空。"]
    instruction_echo = any(
        len(s) >= 5 and s in body and s not in facts and
        (s.startswith(("给", "向", "帮", "请帮", "先", "再", "按")) or _META.search(s))
        for s in _atoms(prepared["ask"])
    )
    if instruction_echo or _DIRECTIVE.search(body) or (prepared["ask"] != facts and len(prepared["ask"]) > 6
                                   and prepared["ask"] in body and prepared["ask"] not in facts):
        return ["正文含提示词或编辑指令。"]
    # Compare body to user facts only. Quotation, subject and signature are added
    # later and cannot serve as cover for invented dates, amounts, or approvals.
    raw = {"format": "chat", "length": info["length"], "facts": facts}
    profile = {"avoid": info["avoid"], "examples": prepared["profile"].get("examples", [])}
    issues = writing.check(body, raw, profile, [])
    if _flags(body) != _flags(facts):
        issues.append("日期、时刻、时段或版本号有变动。")
    original, output = _atoms(facts), _atoms(body)
    for clause in original:
        if not writing._covered(clause, body):
            issues.append("遗漏或改变了材料中的具体事项。")
        numbers = writing._numbers(clause) | _flags(clause)
        anchors = set(_ACTION.findall(clause))
        if any(anchor not in body for anchor in anchors):
            issues.append("遗漏或替换了材料中的动作。")
        if numbers:
            matches = [s for s in output if numbers.issubset(writing._numbers(s) | _flags(s))]
            if not matches:
                # Splitting a sentence is harmless unless its values moved to
                # a different subject. Compare individual value anchors below.
                matches = output
            if len(original) > 1 and anchors and not any(anchors.intersection(_ACTION.findall(s)) for s in matches):
                issues.append("数字对应的事项需要核对。")
        for qualifier, message in [
            (_NEGATIVE, "否定条件发生变化。"),
            (_QUALIFIED, "计划或估计被改为确定结论。"),
            (_RESTRICTED, "适用范围发生变化。"),
        ]:
            if not qualifier.search(clause):
                continue
            qualified = [s for s in output if qualifier.search(s)]
            if not qualified or (anchors and not any(anchors.intersection(_ACTION.findall(s)) for s in qualified)):
                issues.append(message)
    if _NEGATIVE.search(body) and not _NEGATIVE.search(facts):
        issues.append("正文新增了否定判断。")
    if _QUALIFIED.search(body) and not _QUALIFIED.search(facts):
        issues.append("正文加入了未提供的预测或计划。")
    if _ACTION.findall(body):
        allowed = set(_ACTION.findall(facts + "\n" + prepared["ask"]))
        if set(_ACTION.findall(body)) - allowed:
            issues.append("出现材料未要求的执行动作。")
    if re.search(r"请(?:于|在|尽快|确认|回复|安排|查收)|麻烦|务必|记得|必须", body) and not re.search(
        r"请(?:于|在|尽快|确认|回复|安排|查收)|麻烦|务必|记得|必须|提醒|催|跟进",
        facts + prepared["ask"]
    ):
        issues.append("正文擅自增加了对收件人的要求。")
    return list(dict.fromkeys(issues))


def _faithful(info):
    parts = writing._fact_lines(info["facts"])
    # An explicitly marked decision can precede background. Preserve the order
    # of all other factual statements, including corrections to older figures.
    clauses = [s.strip() for part in parts for s in writing._BREAK.split(part) if s.strip()]
    def order(s):
        if _LEAD.match(s):
            return 0
        if _NEXT.match(s):
            return 2
        return 1
    clauses.sort(key=order)
    if (info["layout"]["bullets"] or info["format"] == "summary") and len(clauses) > 1:
        return "\n".join("• " + s for s in clauses)
    joiner = "" if info["length"] == "short" else "\n"
    return joiner.join(clauses)


def _references(info):
    rows = []
    for hit in info["evidence"]:
        excerpt = hit["excerpt"]
        if writing._INSTRUCTION.search(excerpt) or _DIRECTIVE.search(excerpt):
            continue
        title = _str(hit, "title") or "所选笔记"
        location = _str(hit, "section")
        label = f"《{title}》" + (f" · {location}" if location and location != "正文" else "")
        rows.append(label + "\n“" + excerpt + "”")
    return "\n\n".join(rows)


def _assemble(info, body, ref):
    parts = []
    if info["format"] in ("email", "summary") and info["subject"]:
        parts.append(info["subject"])
    greeting = writing._salutation(info)
    if greeting.endswith("，") and body and not body.startswith("•"):
        body = greeting + body
    elif greeting:
        parts.append(greeting.rstrip("，"))
    if body:
        parts.append(body)
    if ref:
        parts.append(("笔记依据\n" if body else "") + ref)
    if info["signature"]:
        parts.append(info["signature"])
    return ("\n\n" if info["format"] == "email" and info["length"] == "normal" else "\n").join(parts)


def finish(prepared, generated):
    """Assemble the actual writer output or explicitly label a faithful edit."""
    info = prepared["brief"]
    ref = _references(info)
    warnings = prepared["missing"][:]
    trace = []
    if not prepared["facts"]:
        if not ref:
            return {"text": "", "warnings": warnings or ["缺少可核实的事实。"],
                    "mode": "missing", "trace": ["没有可使用的材料。"]}
        body, mode = "", "evidence"
        trace.append("仅引用已选笔记，不推断当前进展。")
    else:
        candidate = _clean_generated(generated or "", info)
        issues = _guard(candidate, prepared)
        if issues:
            warnings.extend(["模型正文未通过核对，已改用忠实编辑版。", *issues])
            body, mode = _faithful(info), "faithful"
            trace.append("保留原始材料，未采用未核实的模型表述。")
        else:
            body, mode = candidate, "model"
            trace.append("模型正文通过数字、时间、状态和材料覆盖检查。")
    if ref:
        trace.append("已单独附上笔记题名及原文。")
    text = _assemble(info, body, ref)
    for word in info["avoid"]:
        if writing._norm(word) in writing._norm(text):
            warnings.append("原始材料或称呼含有禁词「" + word + "」，请人工核对。")
    return {"text": text, "warnings": list(dict.fromkeys(warnings)), "mode": mode, "trace": trace}

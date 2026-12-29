"""Local multi-agent work samples with independent evidence and a human review gate.

Cases contain input documents, not target decisions. Money is integer cents,
durations integer milliseconds. Two readers rendezvous on separate threads.
A reviewer compares their values; a source custodian can replace one row
from a scoped voucher. All outputs stay in memory.
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from dataclasses import dataclass
from random import Random
from threading import Barrier

NAME = "多智能体协作"
INSTRUCTION = (
    "按资料分工，再交叉查验。差异只补证一次，订正后再查；缺证或仍矛盾就转人工。"
    "一致后按门槛交付达标或整改简报，等于门槛算达标。"
)
ACTIONS = {
    "A": "并行核算回款",
    "B": "并行测算性能",
    "C": "交叉核验证据",
    "D": "调取原始凭证",
    "E": "交付达标简报",
    "F": "交付整改简报",
    "G": "转人工复核",
}


# Splits are scenario partitions. In addition to owners, titles and wording,
# they vary document volume, percentile, latency range and business setting.
@dataclass(frozen=True)
class Domain:
    seed: int
    price: int
    latency: int
    percentile: int
    samples: int
    cash: tuple[str, ...]
    speed: tuple[str, ...]
    cash_prompts: tuple[str, ...]
    speed_prompts: tuple[str, ...]


_DOMAINS = {
    "train": Domain(
        1807,
        1250,
        100,
        95,
        20,
        (
            "阿沐的手冲壶团购",
            "晓蓝的棉麻店秋促",
            "程岳的豆浆机预售",
            "小榆的露营灯直播",
            "清禾的积木套装拼单",
            "辛可的干花礼盒上新",
            "叶枝的果干礼袋专场",
            "石扬的陶杯补单",
        ),
        (
            "陆乔的飞梭竞速开局",
            "小舟的云港战场匹配",
            "珂然的雪径滑行读图",
            "阿阮的潜行关卡切换",
            "何帆的棋局回放启动",
            "安砚的像素小镇进图",
            "橙子的峡谷漂流加载",
            "季泽的港口防守配对",
        ),
        (
            "替{who}对账。扣掉折让和退款，实收至少要有{goal}。",
            "{who}本批销售想收够{goal}。请按折后扣退款的金额给出判断。",
            "查下{who}的到账情况，折让和退款都扣掉，底线是{goal}。",
            "{who}的结算目标是{goal}。请把优惠和退款从销售额里减掉再看。",
            "{who}能收到{goal}吗？按实收检查，别漏扣折让和退款。",
            "这批货属于{who}，要确认扣除折让、退款后有没有达到{goal}。",
        ),
        (
            "帮{who}做发布检查。{p} 耗时不得超过{goal}。",
            "{who}能否达到体验要求？{p} 延时上限是{goal}。",
            "核查{who}的耗时，{p} 在{goal}以内才能过线。",
            "给{who}出具性能结论，以 {p} 不高于{goal}为准。",
            "看一下{who}的设备延迟，{p} 最多允许{goal}。",
            "{who}准备验收。检查 {p} 是否超过{goal}。",
        ),
    ),
    "dev": Domain(
        2203,
        3840,
        325,
        90,
        30,
        ("郁竹的剧院门票", "赵衡的展馆联票"),
        ("晓梨的展厅导览首屏", "寒星的展品识别回显"),
        (
            "{who}卖完后，票款去掉优惠和退票还够{goal}吗？",
            "本场{who}要回收至少{goal}，请从票面金额扣减折扣与退票款。",
        ),
        (
            "{who}的响应时间预算为{goal}，用 {p} 检查是否超出。",
            "按 {p} 给{who}做一次速度验收，控制线设在{goal}。",
        ),
    ),
    "feedback": Domain(
        4321,
        8190,
        600,
        95,
        40,
        ("仲夏的云盘年卡", "黎安的字幕工具订阅", "晚照的排版会员包"),
        ("流萤的音轨合并处理", "徐雨的波形预览打开", "弯月的字幕渲染等待"),
        (
            "看{who}的续订进账。扣除折扣及退款后，要求达到{goal}。",
            "{who}还差多少钱到{goal}？以优惠和退款之后的到账为准。",
            "把{who}的折扣、退款都算上，检查净收能否守住{goal}。",
        ),
        (
            "{who}的等待时长有约定，{p} 不能慢于{goal}。",
            "本轮{who}只考核 {p}，请判断时延可否压在{goal}以内。",
            "拿{who}的实际计时来验收。若 {p} 高于{goal}就算超标。",
        ),
    ),
    "test": Domain(
        7109,
        15230,
        930,
        90,
        50,
        ("如风的羽球场预约", "江汐的游泳馆包场", "知远的壁球室预订", "微光的攀岩课报名"),
        ("望舒的智能门锁唤醒", "闻笙的穿戴设备配对", "星垣的巡检相机对焦", "岑岚的投影仪冷启动"),
        (
            "{who}月底核销，减免和撤订退款都扣完，应收下限{goal}，达到了吗？",
            "场地本期净入账要有{goal}。把{who}的优惠与退款一起核进去。",
            "请复查{who}的预订款，折扣和取消退款之后，最低要收{goal}。",
            "算出{who}最终到手多少。优惠和退款扣掉以后，及格线定为{goal}。",
        ),
        (
            "{who}的台架测试要交结果了，以 {p} 时延不超过{goal}为通过条件。",
            "对于{who}，验机看 {p} 响应，要在{goal}之内才合格。",
            "量产前检查{who}。{p} 最大允许耗时为{goal}。",
            "请给{who}的计时数据把关，{p} 超出{goal}就需要改进。",
        ),
    ),
    "demo": Domain(
        9277,
        2450,
        462,
        95,
        20,
        ("阿遥的烘焙坊礼券",),
        ("雾野的纸船解谜启动",),
        ("帮{who}查查，扣掉优惠与退款后，本周能收满{goal}吗？",),
        ("验收{who}的响应速度，要求 {p} 不高于{goal}。",),
    ),
}


def _money(cents: int) -> str:
    sign = "-" if cents < 0 else ""
    whole, fraction = divmod(abs(cents), 100)
    return f"{sign}{whole}.{fraction:02d}元"


def _rank(n: int, percentile: int) -> int:
    """One-based nearest-rank convention, including nonintegral n*p/100."""
    return (n * percentile + 99) // 100


def _payments(rng: Random, domain: Domain, serial: int):
    n = rng.randrange(3, 8)
    lines = [[rng.randint(1, 5), domain.price + rng.randrange(700)] for _ in range(n)]
    gross = sum(q * price for q, price in lines)
    discount, refund = rng.randrange(100, 977), rng.randrange(100, 1223)
    value = gross - discount - refund
    # The finance reader sees independently grouped settlement entries.
    first = gross // 3 + rng.randrange(100)
    second = (gross - first) // 2
    ledger = [
        [f"款{serial}-1", first],
        [f"款{serial}-2", second],
        [f"款{serial}-3", gross - first - second - discount],
        [f"款{serial}-4", -refund],
    ]
    source = {"items": lines, "discount": discount, "refund": refund}
    return source, ledger, rng.randrange(3), value, rng.randint(101, 719)


def _timings(rng: Random, domain: Domain, serial: int):
    # One reader has durations. The other only has start/end timestamps.
    # Perturb the order statistic itself, not a sample that cannot change it.
    n = domain.samples
    center = domain.latency + rng.randrange(57)
    durations = [center + i * 4 + rng.randrange(2) for i in range(n)]
    pivot = _rank(n, domain.percentile) - 1
    value = durations[pivot]
    records = []
    for i, duration in enumerate(durations):
        begin = 100000 + i * 8000 + rng.randrange(257)
        records.append([f"帧{serial}-{i + 1}", begin, begin + duration])
    rng.shuffle(durations)
    return {"durations": durations, "percentile": domain.percentile}, records, pivot, value, 2


def _example(rng, domain, split, kind, who, serial, issue, margin, phrase):
    cash = kind == "cash"
    source, log, pivot, value, offset = (
        _payments(rng, domain, serial) if cash else _timings(rng, domain, serial)
    )
    margin *= rng.randint(29, 519) if cash else rng.randint(1, 15)
    target = value - margin if cash else value + margin
    label = _money(target) if cash else f"{target}毫秒"
    request = phrase.format(who=who, goal=label, p=f"P{domain.percentile}")
    # A voucher can attest a replacement for one concrete posting only.
    receipt = None
    if issue != "clean":
        original = log[pivot][-1]
        log[pivot][-1] += rng.choice((-offset, offset))
        if issue != "missing":
            receipt = {
                "row": log[pivot][0],
                "recorded": log[pivot][-1],
                "value": original,
            }
            if issue == "stale":
                receipt["recorded"] += 1
            if issue == "conflict":
                receipt["value"] += 1
    rng.shuffle(log)
    return {
        "id": f"crew-{split}-{serial:03d}",
        "group": kind,
        "request": request,
        "target": target,
        "source": source,
        "log": log,
        "receipt": receipt,
    }


def cases(split: str) -> list[dict]:
    """Produce fresh JSON-serializable documents without gold action labels."""
    domain = _DOMAINS[split]
    rng = Random(domain.seed)
    result = []
    prompts = set()
    for kind, owners, phrases in [
        ("cash", domain.cash, domain.cash_prompts),
        ("speed", domain.speed, domain.speed_prompts),
    ]:
        for i, who in enumerate(owners):
            issue = "missing" if i % 2 == 0 else "stale"
            variants = [
                ("clean", 1),
                ("clean", -1),
                ("repair", 1),
                ("repair", -1),
                (issue, 1),
                ("conflict", -1),
            ]
            if split == "demo":
                variants = (
                    [("clean", 1), ("repair", -1), ("missing", 1)]
                    if kind == "cash"
                    else [("clean", -1), ("repair", 0), ("conflict", -1)]
                )
            else:
                # Boundary cases: a value exactly at the threshold passes.
                slot = i % 2 * 2
                variants[slot] = (variants[slot][0], 0)
            rng.shuffle(variants)
            order = list(range(len(variants)))
            rng.shuffle(order)
            for j, (problem, margin) in enumerate(variants):
                variant = _example(
                    rng,
                    domain,
                    split,
                    kind,
                    who,
                    len(result) + 1,
                    problem,
                    margin,
                    phrases[order[j] % len(phrases)],
                )
                # Avoid accidental duplicate prompts if thresholds coincide.
                while variant["request"] in prompts:
                    variant = _example(
                        rng,
                        domain,
                        split,
                        kind,
                        who,
                        len(result) + 1,
                        problem,
                        margin,
                        phrases[order[j] % len(phrases)],
                    )
                prompts.add(variant["request"])
                result.append(variant)
    rng.shuffle(result)
    return result


@dataclass(frozen=True)
class Finding:
    role: str
    value: int
    count: int


def _read_source(source: dict) -> Finding:
    if "items" in source:
        lines = source["items"]
        subtotal = sum(q * price for q, price in lines)
        return Finding("订单员", subtotal - source["discount"] - source["refund"], len(lines))
    samples = sorted(source["durations"])
    k = _rank(len(samples), source["percentile"])
    return Finding("设备员", samples[k - 1], len(samples))


def _read_log(log: list, percentile: int | None) -> Finding:
    if percentile is None:
        return Finding("出纳员", sum(amount for _, amount in log), len(log))
    histogram = {}
    for _, begin, end in log:
        sample = end - begin
        histogram[sample] = histogram.get(sample, 0) + 1
    # Use cumulative counts, independent of the sorted sample reader.
    remaining = _rank(len(log), percentile)
    for duration in sorted(histogram):
        remaining -= histogram[duration]
        if remaining <= 0:
            return Finding("日志员", duration, len(log))
    raise ValueError("缺少完整计时数据")


def _rendezvous(barrier, operation, *args):
    barrier.wait()
    return operation(*args)


class Session:
    """Finite, local sandbox. Actions authorize only in-memory writes."""

    def __init__(self, case):
        self.case = deepcopy(case)
        self.done = False
        self.success = False
        self.summary = ""
        self.report = None
        self.attempts = 0
        self.stage = "start"
        self.evidence = None
        self.history = []
        self.receipt_used = False
        self._line = ""
        self._gap = None
        self._proof = ""

    def observe(self) -> str:
        # No generated branch codes, answer labels or future receipts in view.
        if self.done:
            return self.case["request"] + "\n" + self.summary
        if self.stage == "start":
            source = self.case["source"]
            if "items" in source:
                line = f"资料：{len(source['items'])}行订单、折让、退款与银行入账流水。尚无成员读数。"
            else:
                line = f"资料：{len(source['durations'])}次设备耗时与日志起止时刻。尚无成员读数。"
        else:
            line = self._line
        return self.case["request"] + "\n" + line

    @property
    def _cash(self):
        return "items" in self.case["source"]

    def _show(self, value):
        return _money(value) if self._cash else f"{value}毫秒"

    def _dispatch(self):
        source, log = self.case["source"], self.case["log"]
        # Each reader receives its own input. Neither receives the decision target.
        barrier = Barrier(2)
        with ThreadPoolExecutor(max_workers=2, thread_name_prefix="desk") as pool:
            left = pool.submit(_rendezvous, barrier, _read_source, source)
            right = pool.submit(_rendezvous, barrier, _read_log, log, source.get("percentile"))
            self.evidence = (left.result(), right.result())
        self.stage = "read"
        return self._readings("两位成员各自读完资料，尚未比对。")

    def _readings(self, message):
        a, b = self.evidence
        return (
            f"{a.role}({a.count})报{self._show(a.value)}，"
            f"{b.role}({b.count})报{self._show(b.value)}。{message}"
        )

    def _reconcile(self):
        a, b = self.evidence
        self._gap = a.value - b.value
        if self._gap:
            if self.receipt_used:
                self.stage = "unresolved"
                return self._readings("订正后再次比对，仍有差异，凭证已用完。")
            self.stage = "disputed"
            return self._readings("复核发现差异，原始单据尚未查询。")
        self.stage = "verified"
        difference = a.value - self.case["target"]
        threshold = "回款底线" if self._cash else "耗时上限"
        if difference:
            change = ("高于" if difference > 0 else "低于") + threshold + self._show(abs(difference))
        else:
            change = "正好等于" + threshold
        return f"复核完成，两份读数一致，为{self._show(a.value)}，{change}。"

    def _supplement(self):
        self.receipt_used = True
        ticket = self.case.get("receipt")
        if ticket is None:
            self.stage = "unresolved"
            self._proof = "未找到原始单据"
            return self._readings("档案员未找到原始单据，差异无法消除。")
        row = next((r for r in self.case["log"] if r[0] == ticket["row"]), None)
        if row is None or row[-1] != ticket["recorded"]:
            self.stage = "unresolved"
            self._proof = "凭证与当前记录不匹配"
            return self._readings("档案员发现旧值与凭证不符，本次无法订正。")
        row[-1] = ticket["value"]
        revised = _read_log(self.case["log"], self.case["source"].get("percentile"))
        self.evidence = self.evidence[0], revised
        self.stage = "updated"
        self._proof = ticket["row"] + " 已按凭证订正"
        return self._readings(f"档案员凭原单订正了{ticket['row']}，新结果尚未比对。")

    def _finalize(self, letter):
        a, b = self.evidence
        if letter == "G":
            valid = self.stage == "unresolved" and self.receipt_used and a.value != b.value
            if not valid:
                return self._reject("证据尚未达到人工移交条件。")
            outcome = "人工待核"
            reason = self._proof + "，两方差额" + self._show(abs(a.value - b.value))
            value = None
        else:
            if not (self.stage == "verified" and self._gap == 0 and a.value == b.value):
                return self._reject("未得到两方一致的复核记录。")
            # Verification at the write boundary is independent of oracle().
            margin = a.value - self.case["target"] if self._cash else self.case["target"] - a.value
            if (letter == "E" and margin < 0) or (letter == "F" and margin >= 0):
                return self._reject("提交的结论与门槛不符。")
            outcome = "达标" if letter == "E" else "需整改"
            reason = "实收" if self._cash else f"P{self.case['source']['percentile']} 耗时"
            reason += (
                self._show(a.value)
                + ("，底线" if self._cash else "，上限")
                + self._show(self.case["target"])
            )
            value = a.value
        self.report = {
            "outcome": outcome,
            "value": value,
            "target": self.case["target"],
            "unit": "分" if self._cash else "毫秒",
            "evidence": [{"role": f.role, "value": f.value, "count": f.count} for f in (a, b)],
            "proof": self._proof or "两方原始读数相符",
        }
        self.done = self.success = True
        self.stage = "closed"
        self.summary = f"本地简报 · {outcome}。{reason}。"
        return self.summary

    def _reject(self, message):
        self.done = True
        self.success = False
        self.stage = "closed"
        self.summary = message + "未交付。"
        return self.summary

    def step(self, letter) -> str:
        if self.done:
            return self.summary
        self.attempts += 1
        prior = self.stage
        if letter not in ACTIONS:
            output = self._reject("动作无效。")
        elif letter in ("E", "F", "G"):
            output = self._finalize(letter) if self.evidence else self._reject("还没有成员提交结果。")
        elif self.stage == "start" and letter == ("A" if self._cash else "B"):
            output = self._dispatch()
        elif self.stage in ("read", "updated") and letter == "C":
            output = self._reconcile()
        elif self.stage == "disputed" and letter == "D":
            output = self._supplement()
        else:
            output = "资料类型或处理阶段不匹配，已有证据未改变。"
        if self.stage != prior:
            self._line = output
        if not self.done and self.attempts >= 8:
            output = self._reject("已用完八步。")
        self.history.append((letter, output))
        return output

    def oracle(self) -> str:
        """Used by the corpus builder and evaluator, never by step()."""
        if self.done:
            raise RuntimeError("会话已结束")
        if self.stage == "start":
            return "A" if self._cash else "B"
        if self.stage in ("read", "updated"):
            return "C"
        if self.stage == "disputed":
            return "D"
        if self.stage == "unresolved":
            return "G"
        if self.stage == "verified":
            value = self.evidence[0].value
            ok = value >= self.case["target"] if self._cash else value <= self.case["target"]
            return "E" if ok else "F"
        raise RuntimeError("未知的会话阶段")

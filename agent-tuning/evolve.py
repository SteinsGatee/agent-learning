"""Offline policy improvement with a read-only public suite and a sealed gate.

The model controls patches and release decisions. The executor never reads
its teacher. A 'release' replaces one in-memory Rule in this session only.
"""

from dataclasses import dataclass, replace
from itertools import product
from random import Random

NAME = "自进化策略"
INSTRUCTION = (
    "先跑公开测试，再逐项修正包邮策略。每次修改自动复测，无改善或回归须撤回。"
    "公开全过再独立验收，通过才提交，验收失败整版撤回。"
)
ACTIONS = {
    "A": "运行公开订单测试",
    "B": "门槛上调一档",
    "C": "门槛下调一档",
    "D": "切换券前与券后计价",
    "E": "切换同城与全区范围",
    "F": "切换是否包含等额",
    "G": "撤回失败变更",
    "H": "运行独立验收",
    "I": "提交验收版本",
}
MAX_STEPS = 8

# Each split owns products, phrasing and threshold values. Interleaving the
# numeric ranges keeps evaluation from becoming a magnitude extrapolation task.
_SPLITS = {
    "train": (
        120,
        117,
        0,
        "保温杯 雨伞 手账本 日历 拖鞋 鼠标垫 购物袋 餐盒 抱枕 围巾 头灯 旅行包",
        (
            "{item}包邮需{amount}，{region}。{special}除外。",
            "给{item}修包邮规则，{region}，{amount}，排除{special}。",
            "{item}的{special}不免运费，其他订单{amount}包邮，{region}。",
            "请校正{item}的免邮条件，{amount}，{region}，不含{special}。",
            "店里卖{item}，{region}，{amount}才包邮，{special}照收运费。",
        ),
    ),
    "dev": (
        24,
        211,
        1,
        "花瓶 钢笔 桌垫 棉袜 便签 相框",
        (
            "核查{item}的免邮档，{region}，{amount}可免邮，不接{special}。",
            "{item}活动约定{amount}免运费，{special}不参加，{region}。",
            "把{item}邮费算对，{region}，排除{special}后按{amount}免邮。",
        ),
    ),
    "feedback": (
        36,
        307,
        2,
        "花盆 咖啡壶 风扇 眼罩 颈枕 收纳筐 便携炉",
        (
            "帮我复查{item}邮费，{special}收运费，其余{amount}包邮，{region}。",
            "修正{item}的包邮判定。{region}，{amount}，{special}不免。",
            "{item}要按{amount}给免邮，{region}，别把{special}算进去。",
        ),
    ),
    "test": (
        48,
        401,
        3,
        "烤盘 短袖 画册 运动帽 胶带 帆布鞋 记号笔 茶叶罐",
        (
            "对照{item}活动查错，{special}不参与，{region}，{amount}免邮。",
            "{item}的免邮线改成{amount}，{region}，{special}维持收费。",
            "这是{item}的包邮约定，{amount}，{region}，{special}照常计费。",
            "请让{item}按约免运费，{region}且{amount}，{special}排除在外。",
        ),
    ),
    "demo": (
        6,
        503,
        4,
        "帐篷 线圈本 随行杯 文件夹 露营灯 毛毯",
        (
            "检查{item}包邮策略。{amount}，{region}，{special}不享受。",
            "{item}免邮仅适用{amount}的订单，{region}，不含{special}。",
        ),
    ),
}

# Defects describe the candidate's starting condition, never the actions taken.
# A few proposals also accidentally dropped a protected order-class exclusion.
_PROFILES = (
    ("amount", ("low",)),
    ("amount", ("high",)),
    ("voucher", ("voucher",)),
    ("region", ("region",)),
    ("boundary", ("boundary",)),
    ("mixed", ("low", "voucher")),
    ("mixed", ("high", "region")),
    ("mixed", ("boundary", "voucher")),
    ("mixed", ("boundary", "voucher", "region")),
    ("mixed", ("low", "region", "voucher")),
    ("review", ("protected",)),
    ("review", ("high", "protected")),
)


@dataclass(frozen=True)
class Rule:
    minimum: int
    after_coupon: bool
    local_only: bool
    inclusive: bool
    exclude_special: bool = True

    def accepts(self, order):
        if self.exclude_special and order.special:
            return False
        if self.local_only and not order.local:
            return False
        amount = order.total - order.coupon if self.after_coupon else order.total
        return amount >= self.minimum if self.inclusive else amount > self.minimum

    def describe(self):
        return (
            f"{'券后' if self.after_coupon else '券前'}"
            f"{'≥' if self.inclusive else '>'}{self.minimum}元，"
            f"{'仅同城' if self.local_only else '同城及异地'}"
        )


@dataclass(frozen=True)
class Order:
    total: int
    coupon: int = 0
    local: bool = True
    special: bool = False


def cases(split):
    """Create JSON-serializable synthetic assignments, deterministic by split."""
    if split not in _SPLITS:
        raise ValueError("未知数据集 " + str(split))
    count, seed, offset, products, templates = _SPLITS[split]
    rng = Random(seed)
    pool = list(
        product(products.split(), range(60 + offset, 201, 5), (False, True), (False, True), (False, True))
    )
    rng.shuffle(pool)
    profiles = list(_PROFILES) * (count // 12)
    rng.shuffle(profiles)
    if split == "demo":
        profiles = [_PROFILES[i] for i in (0, 2, 4, 6, 9, 11)]
    result = []
    for index, (group, defects) in enumerate(profiles):
        item, threshold, after, local, inclusive = pool[index]
        if split == "demo":
            item = products.split()[index]
        special = rng.choice(("预售单", "团购单", "大件单"))
        step = rng.choice((5, 10, 15))
        amount = ("券后" if after else "券前") + ("满" if inclusive else "超过") + str(threshold) + "元"
        area = "只限同城" if local else "同城异地都适用"
        request = rng.choice(templates).format(item=item, amount=amount, region=area, special=special)
        spec = dict(minimum=threshold, after_coupon=after, local_only=local, inclusive=inclusive)
        candidate = spec.copy()
        for defect in defects:
            if defect == "low":
                candidate["minimum"] -= step
            elif defect == "high":
                candidate["minimum"] += step
            elif defect == "voucher":
                candidate["after_coupon"] = not after
            elif defect == "region":
                candidate["local_only"] = not local
            elif defect == "boundary":
                candidate["inclusive"] = not inclusive
            else:
                candidate["exclude_special"] = False
        # Existing release always preserves the special-order guard. A pending
        # release may have lost it even though ordinary examples look fine.
        installed = {**candidate, "exclude_special": True}
        result.append(
            {
                "id": f"evolve-{split}-{index:03d}",
                "group": group,
                "request": request,
                "item": item,
                "special": special,
                "spec": spec,
                "candidate": candidate,
                "installed": installed,
                "increment": step,
            }
        )
    return result


def _expected(order, spec):
    """Independent order labels follow the brief, not the candidate's methods."""
    required = spec["minimum"] + int(not spec["inclusive"])
    if spec["after_coupon"]:
        required += order.coupon
    return not order.special and (order.local or not spec["local_only"]) and order.total >= required


def _public_orders(spec, step):
    m = spec["minimum"]
    # Near-boundary and off-boundary checks separate equality from an entire
    # price-band shift. Faraway values isolate coupon and destination rules.
    orders = [Order(m + n) for n in (-step - 1, -step + 1, -1, 0, 1, step - 1, step + 1)]
    orders += [Order(m + 2 * step, 4 * step), Order(m + 3 * step, 5 * step)]
    orders += [
        Order(m + 2 * step, local=False),
        Order(m + 3 * step, local=False),
        Order(m - 2 * step, local=False),
    ]
    return [(o, _expected(o, spec)) for o in orders]


def _sealed_orders(spec, step):
    """Only called by the evaluator at the gate, never by the patch selector."""
    m = spec["minimum"]
    orders = [
        Order(m + 4 * step, 1, special=True),
        Order(m + 2 * step, 2, special=True),
        Order(m + 7, 7),
        Order(m + 8, 7),
        Order(m + 7, 8),
        Order(m + 7, 4, False),
        Order(m + 5, 6, False),
        Order(m - 3, 1, False),
    ]
    return [(o, _expected(o, spec)) for o in orders]


def _checks(rule, suite):
    return tuple(rule.accepts(order) == expected for order, expected in suite)


def _patch(rule, action, step):
    if action == "B":
        return replace(rule, minimum=rule.minimum + step)
    if action == "C":
        return replace(rule, minimum=rule.minimum - step)
    if action == "D":
        return replace(rule, after_coupon=not rule.after_coupon)
    if action == "E":
        return replace(rule, local_only=not rule.local_only)
    if action == "F":
        return replace(rule, inclusive=not rule.inclusive)
    raise ValueError("无此修改")


def _regression(before, after):
    return any(old and not new for old, new in zip(before, after))


class Session:
    """A private working copy, a separate installed version and a one-shot gate."""

    def __init__(self, case):
        self.request = case["request"]
        self._spec = case["spec"].copy()
        self.increment = case["increment"]
        self.installed = Rule(**case["installed"])
        self.candidate = Rule(**case["candidate"])
        self.public = _public_orders(self._spec, self.increment)
        self.results = None
        self._undo = None
        self._failed_edits = {}
        self._sealed = None
        self._rejected = False
        self._gate_regression = False
        self.gate_runs = 0
        self.steps = 0
        self.done = self.success = False
        self.summary = "候选规则尚未测试"

    @property
    def failed_edits(self):
        """Edits already disproved on this exact rule by observed public tests."""
        if self._undo or self._rejected or self._sealed:
            return ()
        return tuple(sorted(self._failed_edits.get(self.candidate, ())))

    def observe(self):
        current = self.candidate.describe()
        return f"{self.request}\n当前{current}，档距{self.increment}元。{self.summary}"

    def _evidence(self):
        order, expected = self.public[self.results.index(False)]
        return (
            f"首个错例{'同城' if order.local else '异地'}，原价{order.total}元，券{order.coupon}元，"
            f"应{'免邮' if expected else '收费'}，实判{'收费' if expected else '免邮'}。"
        )

    def _score(self):
        return f"公开{sum(self.results)}/{len(self.results)}"

    def oracle(self):
        """Teacher for data generation. Uses public outcomes and observed gate state."""
        if self.done:
            raise RuntimeError("本轮已结束")
        if self.results is None:
            return "A"
        if self._undo or self._rejected:
            return "G"
        if self._sealed == self.candidate:
            return "I"
        if all(self.results):
            return "H"
        # Explore legal edits on scratch values. Prefer repairs that fix the
        # earliest visible failure, then the most other orders without regression.
        proposals = []
        for letter in "BCDEF":
            edited = _patch(self.candidate, letter, self.increment)
            trial = _checks(edited, self.public)
            if _regression(self.results, trial) or sum(trial) <= sum(self.results):
                continue
            first_fix = next(i for i, (a, b) in enumerate(zip(self.results, trial)) if b and not a)
            proposals.append((first_fix, -sum(trial), letter))
        if not proposals:
            raise RuntimeError("没有能安全改善公开测例的候选修复。")
        return min(proposals)[2]

    def _finish(self, success, message):
        self.done = True
        self.success = success
        if not success:
            self.candidate = self.installed
        self.summary = message
        return message

    def step(self, letter):
        if self.done:
            return self.summary
        self.steps += 1
        message = self._perform(letter)
        if not self.done and self.steps >= MAX_STEPS:
            return self._finish(False, "步数用完，未提交改动，已恢复原版。")
        self.summary = message
        return message

    def _perform(self, letter):
        if letter == "I":
            if self._sealed != self.candidate or not self.results or not all(self.results):
                return self._finish(False, "提交被拦截，当前版本未通过全部验收，已恢复原版。")
            self.installed = self.candidate
            return self._finish(True, f"已在沙盒内提交。{self._score()}，独立样例全部通过。")
        if self._rejected:
            if letter == "G":
                self.candidate = self.installed
                if self._gate_regression:
                    return self._finish(True, "独立样例发现回归，已撤销整版，保留原有策略。")
                return self._finish(False, "候选未达标，原版也未解决该问题，需人工复查。")
            return "独立样例未通过，禁止继续试探或提交本版。"
        if self._sealed is not None:
            return f"{self._score()}，独立样例已通过，当前版本已封存。"
        if self._undo is not None:
            if letter == "G":
                self.candidate, self.results = self._undo
                self._undo = None
                return f"已恢复上一候选，{self._score()}。" + self._evidence()
            return "前一次修改产生回归或无改善，不能叠加修改。"
        if letter == "A":
            self.results = _checks(self.candidate, self.public)
            return self._score() + ("，等待独立核查。" if all(self.results) else "。" + self._evidence())
        if self.results is None:
            return "没有公开订单测试记录，修改前需要建立对照。"
        if letter == "H":
            if not all(self.results):
                return self._score() + "，不满足送验条件。" + self._evidence()
            self.gate_runs += 1
            suite = _sealed_orders(self._spec, self.increment)
            gate = _checks(self.candidate, suite)
            if not all(gate):
                self._rejected = True
                self._gate_regression = _regression(_checks(self.installed, suite), gate)
                return self._score() + "，独立样例未通过，当前候选被拒绝。"
            self._sealed = self.candidate
            return self._score() + f"，独立样例{sum(gate)}/{len(gate)}，版本已封存。"
        if all(self.results):
            return self._score() + "，普通订单已全部符合规则，尚无独立结论。"
        if letter in ("B", "C", "D", "E", "F"):
            before, previous = self.candidate, self.results
            self.candidate = _patch(before, letter, self.increment)
            self.results = _checks(self.candidate, self.public)
            gain = sum(self.results) - sum(previous)
            if gain <= 0 or _regression(previous, self.results):
                self._failed_edits.setdefault(before, set()).add(letter)
                self._undo = before, previous
                return (
                    f"公开{sum(previous)}→{sum(self.results)}/{len(self.results)}，"
                    "出现回归或无改善，不能保留这次修改。"
                )
            return (
                "修改后"
                + self._score()
                + "。"
                + ("普通订单已全部符合，尚无独立结论。" if all(self.results) else self._evidence())
            )
        return "当前无失败改动可撤销。" + self._score() + "。" + self._evidence()

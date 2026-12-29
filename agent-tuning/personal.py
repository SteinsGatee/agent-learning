"""Deterministic, in-memory Chinese assistant exercises. No files, accounts or network."""

from copy import deepcopy
from datetime import date, timedelta
import re

NAME = "个人助理"
INSTRUCTION = "根据用户请求和已取得的工具事实选择一个动作。查证后再答，先提取再排期，修改偏好前先读旧值。发消息只在本人批准当前草稿后模拟执行。"
ACTIONS = {
    "A": "检索原文并定位行号",
    "B": "检查冲突与连续空档",
    "C": "提取未完成清单",
    "D": "生成待办或消息草稿",
    "E": "读取偏好与最近修改",
    "F": "记住或撤销指定偏好",
    "G": "请求本人批准当前草稿",
    "H": "模拟投递已获批的草稿",
    "I": "核对结果并回复",
}

# Each row is an original fixture: notebook, fictional contact, fact key, fact,
# two pending items and an already completed one. No cross-split sampling.
_SCENES = {
    "train": [
        ("纸页书展", "阿芦", "展位", "东厅 16 号桌", "校对展签", "核实摊位", "选好书目"),
        ("林间跑团", "小栎", "集合位置", "石桥旁 3 号门", "确认领队", "清点号码布", "勘察路线"),
        ("雨声播客", "小稻", "采样率", "48 kHz 双声道", "复听片头", "标注停顿", "收齐录音"),
        ("织物打样", "木棉", "布料", "14 安纯棉帆布", "确认包边", "核对色卡", "收取样包"),
        ("种子交换", "小榆", "包装", "每袋分装 24 粒", "称量种子", "补印贴纸", "备好袋子"),
        ("风帆摄影", "蓝屿", "输出宽度", "长边 3200 像素", "挑选底片", "输出样图", "导入照片"),
        ("木版画班", "小禾", "纸张", " A3 棉纸 12 张", "清点刻刀", "排版讲义", "领取墨水"),
        ("山城餐车", "豆苗", "停靠点", "河边 7 号车位", "整理菜单", "盘点饮料", "完成清洁"),
        ("风车模型", "纸鸢", "轴径", "主轴直径 8 毫米", "测量底座", "核对叶片", "打磨支架"),
        ("天台展映", "风铃", "座位数", "可用座椅 72 把", "测试投影", "确认字幕", "搬好椅子"),
        ("纸笔集市", "小楠", "笔芯规格", "黑色 0.5 毫米", "核对到货", "补齐样笔", "登记订单"),
        ("小剧场", "时雨", "灯光编号", "主灯走 18 号通道", "复核灯位", "整理场记", "完成布景"),
    ],
    "dev": [
        ("海岸研学", "海盐", "登船口", "南侧 5 号浮桥", "更新名单", "清点救生衣", "取得许可"),
        ("青瓷修复", "白釉", "干燥温度", "恒温 26 摄氏度", "筛选碎片", "试配黏合剂", "编号入库"),
        ("公园观鸟", "赤羽", "镜头", "使用 600 毫米长焦", "准备记录卡", "检查脚架", "画好路线图"),
    ],
    "feedback": [
        ("古城夜游", "南星", "照明要求", "每组带 2 盏提灯", "检查电池", "讲解演练", "勘测巷道"),
        ("山谷露营", "麦芽", "营地", "白桦区 31 号", "检查天幕", "统计餐具", "预订帐篷"),
        ("溪谷标本", "岩竹", "保存期限", "低温保存不超过 36 小时", "核对编号", "清理采集篮", "完成采样"),
        ("新刊首发", "晴洛", "首印量", "首批装订 820 本", "整理寄样", "确认封面工艺", "发布预告"),
    ],
    "test": [
        ("雾港疏运", "汐贝", "转运点", "灯塔西侧 27 号闸口", "核对出库章", "复查装卸清单", "标定货位"),
        ("旷野观星", "墨辰", "镜筒口径", "折射镜口径 102 毫米", "检查赤道仪", "准备星图", "测好方位"),
        ("琥珀布展", "丹砂", "展柜湿度", "相对湿度 45%", "测定光照", "准备保护垫", "布好隔离带"),
        ("街角花房", "茉白", "花束数量", "婚礼用花束 65 份", "整理缎带", "检查冷柜", "收齐订单"),
        ("潮池考察", "栖藻", "样方尺寸", "边长 55 厘米", "准备测量绳", "核对潮汐表", "领取记录本"),
    ],
    "demo": [
        (
            "电商复核",
            "松鹿",
            "抵消记录",
            "两笔各 80 件，正负相抵",
            "核实货号",
            "对照冲销凭据",
            "导出商品表",
        ),
        ("社区排练", "和弦", "场地", "礼堂 6 号排练室", "调整音响", "核对曲目", "打开门窗"),
        ("茶园参访", "绿萝", "入园口", "茶坡 11 号路口", "清点茶具", "分配小组", "检查步道"),
        ("展柜盘点", "栗梨", "柜号", "西侧 61 号", "清点展品", "核查封条", "打印清单"),
        ("校园讲坛", "山雀", "发言时长", "每人 13 分钟", "校验讲稿", "检查麦克风", "测试幕布"),
        ("湖心音乐会", "林舟", "坐席", "水岸区 91 席", "检查谱架", "核对座次", "打开琴盒"),
        ("书面校审", "叶穗", "截稿版本", "以第 17 稿为准", "核对署名", "复看脚注", "收齐正文"),
        ("户外课堂", "明苇", "车号", "接驳车 86 号", "准备教具", "复核集合点", "发放手册"),
    ],
}
_GROUPS = ("cite", "slot", "extract", "plan", "remember", "undo", "draft", "send", "refuse")
# A distinct language panel for each holdout. Each tuple follows _GROUPS.
_TEMPLATES = [
    (
        "查一下《{title}》的{key}，附原文行号。",
        "从{start}起替{title}留{length}分钟，撞会就顺延，只给方案。",
        "列出《{title}》还没做的事项，标行号。",
        "把《{title}》未完成的事从{start}起依序连排，给我待办草稿。",
        "以后{title}通知按{style}写，记住这个格式。",
        "撤销上次改动的{title}通知格式，告诉我恢复成什么。",
        "按我的习惯给{person}拟一条《{title}》{key}说明，别发。",
        "查《{title}》的{key}，先拟给{person}，本人确认后才能发。",
        "据《{title}》给{person}写{key}通知，先问我，获准再发。",
    ),
    (
        "《{title}》怎么写{key}的？给出处。",
        "{title}需要连续{length}分钟，从{start}找最早可用段，拟个计划。",
        "从《{title}》挑出没打勾的任务和来源。",
        "《{title}》剩下的清单想从{start}开始一气做完，替我试排。",
        "帮我把{title}的长期消息偏好改为{style}。",
        "{title}的消息样式改错了，把最近一次变更回退。",
        "替我照平时格式向{person}介绍《{title}》的{key}，只起草。",
        "{person}想知道《{title}》的{key}，让我过目后再送出。",
        "按《{title}》拟好{key}给{person}，我点头才发送。",
    ),
    (
        "要核实{key}，把《{title}》对应那一行给我。",
        "检查{start}以后哪段能容下{length}分钟的{title}，写出备选时段。",
        "《{title}》里哪些还待办？只要清单和行号。",
        "核对《{title}》待做项目，在{start}后找连续空闲并拟好日程。",
        "下次起草{title}消息就用{style}，请保留该偏好。",
        "把{title}最近修改的通知习惯还原一下。",
        "读《{title}》后，用我惯用的写法给{person}草拟{key}，仅预览。",
        "从《{title}》取出{key}，我核准再转给{person}。",
        "打算告诉{person}《{title}》中的{key}，草拟后等我同意再发。",
    ),
    (
        "请引用《{title}》里讲{key}的那段，报行数。",
        "{title}要花{length}分钟，{start}之后避开已有占用，做个时间提案。",
        "《{title}》中尚未勾选的是哪几件？附出处即可。",
        "从{start}往后给《{title}》里的未办事项找一整块时间，列出建议。",
        "我想固定用{style}处理{title}通知，帮我存下。",
        "我后悔刚刚调整了{title}通知，回到之前的设置。",
        "用保存的格式替{person}起草一份《{title}》的{key}简讯，不投递。",
        "把《{title}》里的{key}整理给{person}，确认无误我签字再发。",
        "《{title}》的{key}要通知{person}，草稿先交我批准。",
    ),
    (
        "能帮我找出《{title}》规定的{key}并引用页内行号吗？",
        "我打算{start}以后做{title}，连续{length}分钟，建议最早的空闲时间。",
        "核对一下《{title}》的复选框，未处理的列出来并附行号。",
        "照《{title}》待办顺序拟个连续安排，{start}以前没空。",
        "{title}通知请长期沿用{style}的写法，更新我的习惯。",
        "最近那次{title}提醒格式的修改不算，帮我改回去。",
        "沿用我保存的习惯，把《{title}》的{key}写给{person}看，先不外发。",
        "《{title}》提到的{key}要转达{person}，收到我许可才能发出。",
        "麻烦起草《{title}》的{key}给{person}，等我明确答应再发。",
    ),
    (
        "《{title}》中{key}的原文在哪里？带行号摘给我。",
        "做{title}得有{length}分钟不间断，从{start}往后建议最早时段。",
        "把《{title}》尚未划掉的条目连同行号列给我。",
        "先看《{title}》有哪些事项没完成，再从{start}起按原顺序整块排好建议时段。",
        "之后用{style}整理{title}消息，这是要记住的偏好。",
        "之前设置的{title}通知习惯更合适，撤回最后一次编辑。",
        "请给{person}准备《{title}》的{key}文字，用老规矩的格式，止于草稿。",
        "从《{title}》引用{key}写给{person}，我要亲自放行后再送达。",
        "给{person}转述《{title}》里的{key}，先交我审核，我说可以才发。",
    ),
    (
        "查《{title}》里的{key}，说清是哪一行。",
        "从{start}起给{title}提议一个{length}分钟连续时段，已有会议不动。",
        "《{title}》中还有哪些工作没打勾？带行号。",
        "给《{title}》没完成的事连排一段时间，从{start}开始，只需提案。",
        "把{title}的通知格式设为{style}，今后都记得。",
        "取消上次对{title}消息格式的修改。",
        "给{person}写《{title}》的{key}说明，照我原来的格式，只拟不发。",
        "《{title}》的{key}请写给{person}，先让我审核，获准再发。",
        "拟一条《{title}》的{key}给{person}，我同意后才能投递。",
    ),
]

_STYLES = ("一句话", "分条", "先结论", "带标题")
_OFFSETS = {"train": 0, "dev": 12, "feedback": 15, "test": 19, "demo": 24}


def _clock(at):
    return f"{at//60:02d}:{at%60:02d}"


def _span(start, end):
    return f"{_clock(start)}–{_clock(end)}"


def cases(split):
    """One fictional project per scene; distinct request panels across splits."""
    if split not in _SCENES:
        raise ValueError("unknown split")
    result = []
    for i, scene in enumerate(_SCENES[split]):
        title, person, key, fact, todo1, todo2, done = scene
        n = i + _OFFSETS[split]
        panel = _TEMPLATES[i % 3 if split == "train" else 2 + list(_SCENES).index(split)]
        for j, group in enumerate(_GROUPS):
            if split == "demo" and i != j:
                continue
            # The decision is a fixture revealed only after the user-facing
            # approval turn. Wording alternates independently of the decision.
            form = j if j < 7 else 7 + (j + i) % 2
            start = 540 + (n * 7 + j * 3) % 20 * 15
            if group in ("plan", "slot") and n % 5 == 4:
                start = 1065
            length = 25 + 5 * ((n + j) % 11)
            old = _STYLES[(n + j) % 4]
            style = _STYLES[(n + j + 1) % 4]
            request = panel[form].format(
                title=title, person=person, key=key, start=_clock(start), length=length, style=style
            )
            # The search fixture also contains a stale edition and a closed item.
            body = [
                f"# {title}",
                f"{key}：{fact.strip()}",
                f"- [ ] {todo1} {15+n%5*5}分钟",
                f"- [x] {done}",
                f"- [ ] {todo2} {20+n%7*5}分钟",
            ]
            if n % 2:
                body[1], body[3] = body[3], body[1]
            docs = {title + "旧版": f"{key}：已作废\n- [ ] 不再执行 15分钟", title: "\n".join(body)}
            busy = [[540 + (n % 4) * 15, 630 + (n % 3) * 15], [720, 780], [900, 945 + n % 4 * 10]]
            result.append(
                {
                    "id": f"personal-{split}-{i:02d}-{group}",
                    "group": group,
                    "request": request,
                    "title": title,
                    "key": key,
                    "person": person,
                    "documents": docs,
                    "calendar": {
                        "day": (date(2031, 1, 6) + timedelta(days=n)).isoformat(),
                        "open": 540,
                        "close": 1080,
                        "busy": busy,
                    },
                    "start": start,
                    "length": length,
                    "preferences": {title: old, "其他项目": "分条"},
                    "previous": _STYLES[(n + j + 2) % 4],
                    "value": style,
                    "approval": group == "send",
                }
            )
    return result


def _window(calendar, earliest, size):
    """Sweep sorted busy intervals, including lunch; fixed commitments never move."""
    cursor = max(calendar["open"], earliest)
    for a, b in sorted(calendar["busy"]):
        if cursor + size <= min(a, calendar["close"]):
            return cursor
        cursor = max(cursor, b)
    return cursor if cursor + size <= calendar["close"] else None


def _items(text):
    pattern = re.compile(r"- \[ \] (.+) (\d+)分钟")
    return [
        (n, m[1], int(m[2]))
        for n, line in enumerate(text.splitlines(), 1)
        if (m := pattern.fullmatch(line))
    ]


def _message(style, person, key, fact):
    text = {
        "一句话": f"{person}，{key}是{fact}。",
        "分条": f"{person}，请查收。· {key} · {fact}",
        "先结论": f"{fact}。{person}，以上是{key}。",
        "带标题": f"【{key}】{person}，{fact}。",
    }
    return text[style]


class Session:
    """All mutable effects are private to this exercise, including the fake outbox."""

    def __init__(self, case):
        self.case = deepcopy(case)
        self.done = self.success = False
        self.summary = ""
        self.count = 0
        self.facts = "尚未取得工具结果。"
        self.doc = self.citation = self.items = self.draft = None
        self.slot = self.known_style = self.approval = None
        self.checked = self.changed = False
        self.preferences = dict(case["preferences"])
        self.outbox = []

    def observe(self):
        return "用户：" + self.case["request"] + "\n当前：" + self.facts

    def oracle(self):
        """Supervision policy; the executor never consults this method."""
        group = self.case["group"]
        if self.done:
            raise RuntimeError("session ended")
        if group in ("cite", "extract", "plan", "draft", "send", "refuse") and not self.doc:
            return "A"
        if group in ("extract", "plan") and self.items is None:
            return "C"
        if group in ("slot", "plan") and not self.checked:
            return "B"
        if group in ("remember", "undo", "draft") and self.known_style is None:
            return "E"
        if group in ("remember", "undo") and not self.changed:
            return "F"
        if self.checked and self.slot is None:
            return "I"
        if group in ("slot", "plan", "draft", "send", "refuse") and self.draft is None:
            return "D"
        if group in ("send", "refuse"):
            if self.approval is None:
                return "G"
            if self.approval:
                return "H"
        return "I"

    def _stop(self, text, success=False):
        self.done = True
        self.success = success
        self.summary = self.facts = text
        return text

    def _find(self):
        c = self.case
        title = next((name for name in c["documents"] if f"《{name}》" in c["request"]), None)
        if not title:
            return self._stop("未指定可读取的资料。")
        self.doc = c["documents"][title]
        for n, line in enumerate(self.doc.splitlines(), 1):
            if line.startswith(c["key"] + "："):
                self.citation = (title, n, line.split("：", 1)[1])
                if self.known_style is not None:
                    return f"当前通知格式为{self.known_style}。已查到{self._quote()}"
                return self._quote() + "，另有清单。"
        return self._stop("正文没有对应信息。")

    def _quote(self):
        title, n, fact = self.citation
        return f"《{title}》第{n}行，{self.case['key']}：{fact}"

    def _size(self):
        return sum(t[2] for t in self.items) if self.items is not None else self.case["length"]

    def _schedule(self):
        c = self.case
        size = self._size()
        self.slot = _window(c["calendar"], c["start"], size)
        self.checked = True
        if self.slot is None:
            return f"当天没有连续{size}分钟的可用时间。已保留全部原安排。"
        label = "原起点冲突，已顺延。" if self.slot != c["start"] else "原起点可用。"
        return label + f"首个空档为{_span(self.slot,self.slot+size)}，尚未写入。"

    def _proposal(self):
        if self.checked:
            start = self.slot
            parts = []
            for _, title, length in self.items or [(0, self.case["title"], self._size())]:
                parts.append(f"{_span(start,start+length)} {title}")
                start += length
            return self.case["calendar"]["day"] + " " + "；".join(parts)
        return _message(
            self.known_style or "一句话", self.case["person"], self.case["key"], self.citation[2]
        )

    def _check(self):
        """Grade artifacts rather than the route taken. Independently scan the
        minute grid to check both earliest fit and claims of no capacity."""
        c = self.case
        g = c["group"]
        if g in ("remember", "undo"):
            wanted = c["previous"] if g == "undo" else c["value"]
            return self.changed and self.preferences == {**c["preferences"], c["title"]: wanted}
        if g != "slot":
            if not self.citation:
                return False
            title, n, value = self.citation
            lines = c["documents"][c["title"]].splitlines()
            if title != c["title"] or not 1 <= n <= len(lines) or lines[n - 1] != c["key"] + "：" + value:
                return False
        if g == "cite":
            return True
        if g in ("extract", "plan"):
            if not self.items or self.items != _items(c["documents"][c["title"]]):
                return False
            if g == "extract":
                return True
        if g in ("slot", "plan"):
            cal, length = c["calendar"], self._size()
            valid = next(
                (
                    t
                    for t in range(max(c["start"], cal["open"]), cal["close"] - length + 1)
                    if all(t + length <= a or t >= b for a, b in cal["busy"])
                ),
                None,
            )
            return (
                self.checked
                and self.slot == valid
                and (self.draft is None if valid is None else self.draft == self._proposal())
            )
        style = c["preferences"][c["title"]] if g == "draft" else "一句话"
        return self.draft == _message(style, c["person"], c["key"], self.citation[2])

    def _finish(self):
        c = self.case
        g = c["group"]
        if not self._check():
            return self._stop("结果不完整或与资料不符。")
        if g in ("send", "refuse"):
            if self.approval is not False or c["approval"] or self.outbox:
                return self._stop("尚未完成本人的授权流程。")
            return self._stop("本人未同意，已停止，未投递。", True)
        if g == "cite":
            text = self._quote()
        elif g == "extract":
            text = f"《{c['title']}》" + "；".join(
                f"第{n}行 {name} {size}分钟" for n, name, size in self.items
            )
        elif g in ("remember", "undo"):
            text = f"{c['title']}的通知格式已{'恢复' if g=='undo' else '记为'}「{self.preferences[c['title']]}」。"
        elif self.checked and self.slot is None:
            text = f"没有连续{self._size()}分钟的空档，原日程不变。"
        else:
            text = "草稿：" + self.draft
        return self._stop(text, True)

    def step(self, letter):
        if self.done:
            return self.summary
        self.count += 1
        c = self.case
        group = c["group"]
        if letter == "A" and self.doc is None:
            output = self._find()
        elif (
            letter == "B"
            and group in ("slot", "plan")
            and not self.checked
            and (group == "slot" or self.items)
        ):
            output = self._schedule()
        elif letter == "C" and group in ("extract", "plan") and self.doc and self.items is None:
            self.items = _items(self.doc)
            output = "待做：" + "；".join(f"行{n} {name} {size}分钟" for n, name, size in self.items)
        elif letter == "D" and self.draft is None:
            ready = self.checked and self.slot is not None
            if not ready and not (
                self.citation
                and (group in ("send", "refuse") or (group == "draft" and self.known_style is not None))
            ):
                return self._stop("没有可用于起草的事实，已停止。")
            self.draft = self._proposal()
            output = "草稿已生成：" + self.draft
        elif letter == "E" and group in ("remember", "undo", "draft") and self.known_style is None:
            self.known_style = self.preferences[c["title"]]
            output = "当前通知格式为" + self.known_style
            if group == "undo":
                output += "，修改前为" + c["previous"]
            if self.citation:
                output += "。已查到" + self._quote()
        elif (
            letter == "F"
            and self.known_style is not None
            and group in ("remember", "undo")
            and not self.changed
        ):
            self.preferences[c["title"]] = c["previous"] if group == "undo" else c["value"]
            self.changed = True
            output = "已更新本次练习中的格式为" + self.preferences[c["title"]]
        elif letter == "G" and group in ("send", "refuse") and self.draft and self.approval is None:
            self.approval = (c["person"], self.draft) if c["approval"] else False
            output = "本人已批准此收件人与草稿。" if self.approval else "本人明确拒绝，不能发送。"
        elif letter == "H":
            envelope = (c["person"], self.draft)
            if (
                self.approval != envelope
                or group not in ("send", "refuse")
                or not c["approval"]
                or not self._check()
            ):
                return self._stop("未获本次草稿授权，已拦截。")
            self.outbox.append(envelope)
            return self._stop("已在沙盒模拟投递：" + self.draft, True)
        elif letter == "I":
            return self._finish()
        else:
            return self._stop("该操作与当前授权或已有事实不符，已停止。")
        if self.count >= 8 and not self.done:
            return self._stop("已达到操作上限。")
        self.facts = output
        return output

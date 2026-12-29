"""Daymark local agenda. Wall-clock planning in Asia/Shanghai, one minute resolution.

    draft = parse("周五 17 点前交报告，预计 90 分钟", "2026-12-29", settings)
    result = plan(draft["tasks"], draft["busy"], settings, "2026-12-29")
    text = export_ics(result["blocks"])

Task windows and immutable reservations are hard constraints. Period preferences
are soft. A multi-part task is admitted only if all remaining minutes fit.
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from decimal import Decimal, ROUND_HALF_UP
from heapq import heappush, heappop
import re
from unicodedata import normalize
from uuid import uuid4

from calendar_io import LOCAL, export_ics, import_ics

DAY = 1440
DEFAULTS = {
    "workdays": [1, 2, 3, 4, 5], "start": "09:00", "end": "18:00",
    "breakStart": "12:00", "breakEnd": "13:00", "buffer": 10,
}
PERIODS = {"any": (0, DAY), "am": (0, 720), "pm": (720, 1080), "evening": (1080, DAY)}


def _time(s):
    if s == "24:00":
        return DAY
    if not isinstance(s, str) or not re.fullmatch(r"(?:[01]?\d|2[0-3]):[0-5]\d", s):
        raise ValueError("时间需要使用 HH:MM 格式")
    h, m = map(int, s.split(":"))
    return h * 60 + m


def _stamp(dt):
    return dt.isoformat(timespec="minutes")


def _as_time(s, *, ceil=False):
    if isinstance(s, datetime):
        t = s
    else:
        if not isinstance(s, str) or not re.match(r"^\d{4}-\d\d-\d\d[T ]\d\d:\d\d", s):
            raise ValueError("请填写完整日期和时间")
        t = datetime.fromisoformat(s)
    if t.tzinfo:
        t = t.astimezone(LOCAL).replace(tzinfo=None)
    if ceil and (t.second or t.microsecond):
        t += timedelta(minutes=1)
    return t.replace(second=0, microsecond=0)


def _positive(n, label):
    if type(n) is not int or n <= 0:
        raise ValueError(label + "应为正整数")
    return n


def _union(intervals):
    merged = []
    for a, b in sorted(intervals):
        if b <= a:
            continue
        if merged and merged[-1][1] >= a:
            merged[-1] = merged[-1][0], max(merged[-1][1], b)
        else:
            merged.append((a, b))
    return tuple(merged)


def _subtract(slots, occupied):
    """Subtract sorted, disjoint half-open intervals."""
    free = []
    i = 0
    for a, b in slots:
        while i < len(occupied) and occupied[i][1] <= a:
            i += 1
        while i < len(occupied) and occupied[i][0] < b:
            x, y = occupied[i]
            if x > a:
                free.append((a, x))
            a = max(a, y)
            if a >= b:
                break
            i += 1
        if a < b:
            free.append((a, b))
    return tuple(free)


def _calendar(settings, anchor, days):
    s = {**DEFAULTS, **settings}
    opens, closes = _time(s["start"]), _time(s["end"])
    if opens >= closes:
        raise ValueError("工作结束时间须晚于开始时间")
    workdays = s["workdays"]
    if not isinstance(workdays, (tuple, list, set)) or any(
            type(x) is not int or not 1 <= x <= 7 for x in workdays):
        raise ValueError("工作日请用 1 至 7 表示")
    if type(s["buffer"]) is not int or not 0 <= s["buffer"] <= DAY:
        raise ValueError("会议缓冲须为 0–1440 分钟")
    parts = [(opens, closes)]
    if s["breakStart"] and s["breakEnd"]:
        a, b = _time(s["breakStart"]), _time(s["breakEnd"])
        if b <= a:
            raise ValueError("午休结束时间须晚于开始时间")
        parts = _subtract(parts, [(a,b)])
    return tuple((d*DAY+a, d*DAY+b) for d in range(days)
                 if (anchor + timedelta(days=d)).isoweekday() in workdays for a,b in parts)


@dataclass(frozen=True)
class _Task:
    key: str
    title: str
    minutes: int
    priority: int
    earliest: int
    due: int
    period: str
    parents: tuple
    minimum: int
    locks: tuple
    remaining: int
    constrained: bool


def _preferred(period, a, b):
    if period == "any":
        return b - a
    low, high = PERIODS[period]
    midnight = a // DAY * DAY
    return max(0, min(b, midnight+high) - max(a, midnight+low))


def _fit(job, free, release, preference):
    """One job, exact feasibility on fixed windows; preference only breaks ties.

    With r minutes left and minimum m, at most r//m slots can be used.
    Retaining that many largest capacities makes the capacity test exact.
    A left-to-right or reversed scan selects the first feasible prefix.
    """
    if job.locks and job.locks[0][0] < release:
        return None
    total, minimum = job.remaining, job.minimum
    if not total:
        return ()
    if total < minimum:
        return None
    start = max(release, job.earliest)
    if start >= job.due:
        return None
    gaps = []
    for a, b in free:
        if a >= job.due:
            break
        a, b = max(a, start), min(b, job.due)
        if b-a >= minimum:
            gaps.append((a,b))
            if preference == "early" and b-a >= total and len(gaps) == 1:
                return ((a,a+total),)
    period = job.period
    if preference == "late":
        gaps.reverse()
    elif preference == "period" and period != "any":
        gaps.sort(key=lambda t: -min(total,_preferred(period, *t)))
    elif preference == "compact":
        gaps.sort(key=lambda t: -min(total, t[1]-t[0]))

    capacity, selected = 0, []
    for index, (a,b) in enumerate(gaps):
        heappush(selected, (b-a, -index, a, b))
        capacity += b-a
        if len(selected) > total // minimum:
            capacity -= heappop(selected)[0]
        if capacity >= total:
            break
    if capacity < total:
        return None
    # Leave at least one full minimum chunk for every future selected slot.
    selected.sort(key=lambda slot: -slot[1])
    pieces = []
    for i, (length, _, a, b) in enumerate(selected):
        used = min(length, total - (len(selected)-i-1)*minimum)
        if preference == "late":
            a = b-used
        elif preference == "period" and period != "any":
            preferred = (a//DAY)*DAY + PERIODS[period][0]
            aligned = max(a, min(b-used, preferred))
            if _preferred(period,aligned,aligned+used) > _preferred(period,a,a+used):
                a = aligned
        pieces.append((a, a+used))
        total -= used
    return tuple(sorted(pieces))


def _benefit(job, parts):
    weight = (0, 1, 4, 9)[job.priority]
    # Protect commitments, then real release/deadline windows. Compare the
    # aggregate priority of feasible work before rewarding soft preferences.
    missed = sum(b-a-_preferred(job.period,a,b) for a,b in parts)
    return (bool(job.locks), weight if job.constrained else 0, weight, 1,
            -missed, -len(parts), -sum(a for a,_ in parts))


def _ready_order(jobs, key):
    """Kahn's algorithm: a high-priority dependent never runs before its parents."""
    children = defaultdict(list)
    counts = {uid:len(t.parents) for uid,t in jobs.items()}
    ready = []
    for uid, task in jobs.items():
        if not counts[uid]:
            heappush(ready, (key(uid),uid))
        for parent in task.parents:
            children[parent].append(uid)
    order = []
    while ready:
        _, uid = heappop(ready)
        order.append(uid)
        for child in children[uid]:
            counts[child] -= 1
            if counts[child] == 0:
                heappush(ready,(key(child),child))
    return order


def _solve(jobs, available):
    """Deterministic bounded search over topological orders and placements."""
    ranks = {uid: i for i,uid in enumerate(jobs)}
    initial = _ready_order(jobs, lambda uid: ranks[uid])
    cyclic = set(jobs)-set(initial)
    jobs = {uid:jobs[uid] for uid in initial}
    if not jobs:
        return {}, available, cyclic
    # Propagate latest possible starts upstream, so unconstrained prerequisites
    # of narrow windows compete at the same urgency as their dependants.
    latest = {}
    urgency = {k: int(t.constrained) + 2*bool(t.locks) for k,t in jobs.items()}
    importance = {k:t.priority for k,t in jobs.items()}
    for uid in reversed(initial):
        job = jobs[uid]
        last = _fit(job, available, job.earliest, "late")
        start = last[0][0] if last else job.due-job.remaining
        if job.locks:
            start = min(start, job.locks[0][0])
        latest[uid] = min(latest.get(uid,start), start)
        for parent in job.parents:
            inherited = latest[uid] - jobs[parent].remaining
            latest[parent] = min(latest.get(parent,inherited),inherited)
            urgency[parent] = max(urgency[parent],urgency[uid])
            importance[parent] = max(importance[parent],importance[uid])
    zero = (0,)*7
    best = (zero, {}, available)
    def options(job,free,done,explore):
        if any(p not in done for p in job.parents):
            return
        release = max((done[p][-1][1] for p in job.parents),default=job.earliest)
        methods = ["early"]
        if job.period != "any":
            methods.append("period")
        if explore:
            methods.append("late")
            if job.minimum < job.minutes:
                methods.append("compact")
        seen = set()
        for method in methods:
            fit = _fit(job,free,release,method)
            if fit is None or fit in seen:
                continue
            seen.add(fit)
            parts = tuple(sorted(job.locks+fit))
            yield _benefit(job,parts), parts, _subtract(free,fit)

    def tight(k):
        return -urgency[k], latest[k]-jobs[k].earliest, -importance[k], latest[k], ranks[k]

    # Portfolio for any input size; even if the search budget is exhausted
    # there is already a feasible incumbent.
    for key,prefer in (
        (tight,False),
        (lambda k:(-urgency[k],latest[k],-importance[k]),True),
        (lambda k:(-importance[k],latest[k],jobs[k].remaining),True),
        (lambda k:(-urgency[k],-importance[k],jobs[k].remaining),False),
    ):
        free, done, score = available, {}, zero
        for uid in _ready_order(jobs,lambda k:(key(k),ranks[k])):
            candidates = options(jobs[uid],free,done,False)
            choice = max(candidates,default=None,key=lambda c:c[0]) if prefer else next(candidates,None)
            if choice:
                gain, done[uid], free = choice
                score = tuple(x+y for x,y in zip(score,gain))
        if score > best[0]:
            best = score, done, free

    if len(jobs) <= 9:
        # Searching all permutations can explode. Memoize equivalent calendars
        # and bound inspected placements; the greedy solutions stay available.
        budget = min(15000, 350000 // max(1,len(available)))
        memo = {}
        def search(todo,free,done,score):
            nonlocal budget,best
            if score > best[0]:
                best = score, done, free
            if not todo or budget <= 0:
                return
            needed = {p for k in todo for p in jobs[k].parents if p in done}
            state = todo, free, tuple((p,done[p][-1][1]) for p in sorted(needed))
            if state in memo and memo[state] >= score:
                return
            memo[state] = score
            for uid in sorted(todo,key=tight):
                for gain, parts, left in options(jobs[uid],free,done,True):
                    if budget <= 0:
                        return
                    budget -= 1
                    search(todo-{uid},left,{**done,uid:parts},tuple(a+b for a,b in zip(score,gain)))
        search(frozenset(jobs),available,{},zero)
    return best[1],best[2],cyclic


def plan(tasks, busy, settings, anchor, days=7, now=None):
    """Schedule uncompleted tasks. All intervals are half-open, in local time."""
    first = date.fromisoformat(anchor)
    base = datetime.combine(first,time.min)
    if type(days) is not int or not 1 <= days <= 366:
        raise ValueError("排程范围为 1–366 天")
    horizon = days*DAY
    def minute(stamp,ceil=False):
        return int((_as_time(stamp,ceil=ceil)-base).total_seconds()//60)
    def stamp(m):
        return _stamp(base+timedelta(minutes=m))
    present = max(0,minute(now,True)) if now else 0
    windows = _calendar(settings,first,days)
    pad = settings.get("buffer",DEFAULTS["buffer"])
    warnings, issues = [], {}
    meetings = []
    for event in busy:
        start,end = minute(event["start"]),minute(event["end"],True)
        if end <= start:
            raise ValueError("忙碌区间结束须晚于开始，请检查 "+event.get("title","日历事件"))
        if end+pad>0 and start-pad<horizon:
            meetings.append((start,end,event.get("title","日历占用")))
    latest_event = None
    for a,b,title in sorted(meetings):
        if latest_event and a < latest_event[0]:
            warnings.append(f"已有日程重叠：{latest_event[1]}、{title}。按合并后的忙碌时段避让。")
            break
        latest_event = b,title
    openings = _subtract(windows,_union((a-pad,b+pad) for a,b,_ in meetings))
    reservations, labels, jobs, completed = [], {}, {}, set()
    for raw in tasks:
        key = raw.get("id")
        if not isinstance(key,str) or not key or key in labels:
            raise ValueError("每项任务须有独立的编号")
        label = str(raw.get("title","")).strip()
        labels[key] = label
        if raw.get("done"):
            completed.add(key)
    for raw in tasks:
        key = raw["id"]
        if key in completed:
            continue
        try:
            if not labels[key]:
                raise ValueError("任务缺少标题")
            minutes = _positive(raw["minutes"],"时长")
            priority = raw.get("priority",2)
            if type(priority) is not int or priority not in (1,2,3):
                raise ValueError("优先级须为 1、2 或 3")
            period = raw.get("period","any")
            if period not in PERIODS:
                raise ValueError("时段偏好无效")
            earliest = minute(raw["earliest"],True) if raw.get("earliest") else 0
            due = minute(raw["due"]) if raw.get("due") else horizon
            depends = raw.get("depends",[])
            if not isinstance(depends,list) or not all(isinstance(d,str) for d in depends):
                raise ValueError("前置任务编号应为列表")
            parents = tuple(dict.fromkeys(d for d in depends if d not in completed))
            minimum = min(_positive(raw.get("chunk",30),"最短块"),minutes) if raw.get("split") else minutes
            locks = tuple(sorted((minute(s["start"]),minute(s["end"])) for s in raw.get("locked",[])))
            if any(b<=a for a,b in locks):
                raise ValueError("锁定块结束须晚于开始")
            reservations.extend((a,b,key) for a,b in locks if a<horizon and b>0)
            remain = minutes-sum(b-a for a,b in locks)
            if locks and (remain<0 or any(b-a<minimum for a,b in locks) or 0<remain<minimum):
                raise ValueError("锁定块或余下时长与任务总长、最短块不符")
            if any(a<earliest or b>due or not any(x<=a and b<=y for x,y in openings) for a,b in locks):
                issues[key] = ("锁定时段与工作时段、任务窗口或已有日程及其缓冲冲突",
                               "核对锁定时间与工作日，解锁后可重新寻找空档。")
                continue
            if any(p not in labels for p in parents):
                issues[key] = "找不到前置任务", "请检查或重新选择前置任务。"
            elif earliest >= horizon:
                issues[key] = "最早开始时间在排程范围之后", "将排程延长至 "+stamp(earliest)+" 之后。"
            elif due <= earliest:
                issues[key] = "截止早于或等于可开始时间", "核对最早开始时间与截止日。"
            elif due <= present and remain:
                issues[key] = "已没有截止前的可用时间", "调整截止时间或核实任务是否已经完成。"
            jobs[key] = _Task(key,labels[key],minutes,priority,earliest,min(due,horizon),
                              period,parents,minimum,locks,remain,earliest>0 or due<horizon)
        except (KeyError,ValueError,TypeError) as exc:
            issues[key] = "输入无效："+str(exc), "请修正时长、日期、锁定块或依赖后再排程。"

    # Reserve even a disputed lock. Otherwise an unrelated task could be placed
    # in the disputed time before the user has resolved the conflict.
    last = None
    for a,b,key in sorted(reservations):
        if last and a<last[0]:
            for related in (key,last[1]):
                issues[related] = "锁定时段重叠", "请先解除重叠的锁定，再排程。"
        if not last or b>last[0]:
            last = b,key
    locked_keys = {k for _,_,k in reservations}
    for key in labels:
        if key in issues and key in locked_keys:
            warnings.append(labels[key]+" 的锁定存在冲突，已保留占用但不生成新安排。")
    forbidden = [(a,b) for a,b,_ in reservations]
    if present:
        forbidden.append((0,present))
    free = _subtract(openings,_union(forbidden))

    # Propagate invalid inputs before scheduling, keeping cycle diagnostics distinct.
    blocked = defaultdict(list)
    for key,task in jobs.items():
        for p in task.parents:
            blocked[p].append(key)
    queue = list(issues)
    for parent in queue:
        for key in blocked[parent]:
            if key not in issues:
                issues[key] = "前置任务无法排定："+labels[parent], "先处理前置任务的限制。"
                queue.append(key)
    valid = {k:t for k,t in jobs.items() if k not in issues}
    accepted, unused, cyclic = _solve(valid,free)
    for key in cyclic:
        issues[key] = "存在循环依赖或依赖该循环", "核对前置关系，移除循环中的一条依赖。"

    blocks, unplaced = [], []
    for key,title in labels.items():
        if key in completed:
            continue
        if key in accepted:
            job = jobs[key]
            for a,b in accepted[key]:
                blocks.append(dict(task=key,title=title,start=stamp(a),end=stamp(b),locked=(a,b) in job.locks))
            if any(_preferred(job.period,a,b)<b-a for a,b in accepted[key]):
                warnings.append(title+" 未完全落在偏好时段，建议核对。")
            continue
        if key not in issues:
            job = jobs[key]
            missing = [labels[p] for p in job.parents if p not in accepted]
            if missing:
                issues[key] = "前置任务未排定："+"、".join(missing), "请先给前置任务留出时间。"
            else:
                release = max([job.earliest]+[accepted[p][-1][1] for p in job.parents])
                lengths = [min(b,job.due)-max(a,release) for a,b in unused
                           if min(b,job.due)>max(a,release)]
                longest = max(lengths,default=0)
                total = sum(lengths)
                if job.locks and release>job.locks[0][0]:
                    issues[key] = "锁定早于前置任务结束", "将锁定时段移至 "+stamp(release)+" 或更晚。"
                elif not windows:
                    issues[key] = "范围内没有可用工作时段", "打开工作日或扩大排程日期范围。"
                elif total<job.remaining:
                    gap = job.remaining-total
                    reason = f"截止前剩余 {total} 分钟，还缺 {gap} 分钟"
                    issues[key] = reason, f"减少至少 {gap} 分钟工作量，或延长截止时间和排程范围。"
                elif job.minimum==job.minutes:
                    issues[key] = (f"连续空档不足，最长 {longest} 分钟，需要 {job.minutes} 分钟",
                                   f"允许拆分，或腾出一个连续 {job.minutes} 分钟的时段。")
                else:
                    issues[key] = (f"剩余空档无法按每块至少 {job.minimum} 分钟分配",
                                   "调低最短块，或合并相邻空档。")
        reason,suggestion = issues[key]
        if key in locked_keys and key in valid:
            warnings.append(title+" 有锁定时段但整项未排完，请检查前置任务及剩余工时。")
        unplaced.append(dict(task=key,title=title,reason=reason,suggestion=suggestion))
    return {"blocks": sorted(blocks,key=lambda b:b["start"]), "unplaced":unplaced, "warnings":warnings}


# Parsing produces drafts only. An explicit time range normally describes a
# meeting, whereas a deadline or a release time leaves a task movable.
_DIGITS = "零一二三四五六七八九"
_WEEK = "一二三四五六日"
_WEEK_NAMES = ("mon","tue","wed","thu","fri","sat","sun")
_MONTHS = ("jan","feb","mar","apr","may","jun","jul","aug","sep","oct","nov","dec")
_HAN_TIME = re.compile(
    r"(?<!周)(?<!星期)(?<!礼拜)[〇零一两二三四五六七八九十百]{1,5}"
    r"(?=年|月|日|号|点|分(?!析|之|发|拣|配|类)|(?:个)?(?:半)?小时|刻钟|次|段|块|天后)"
)
_WEEKDAY = re.compile(
    r"(下下|下|本|这)?(?:周|星期|礼拜)([一二三四五六日天末])|"
    r"\b(?:(next|this)\s+)?(mon|tue|wed|thu|fri|sat|sun)(?:day|sday|nesday|rsday|urday)?\b",re.I)
_DATE = re.compile(
    r"(?<!\d)(?:(\d{4})\s*(?:年|[/.-])\s*)?(\d{1,2})\s*(?:月|/|-)\s*(\d{1,2})(?:日|号)?(?!\d)"
)
_MONTH_NAME = re.compile(
    r"\b(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\s+(\d{1,2})"
    r"(?:st|nd|rd|th)?(?:,?\s+(\d{4}))?\b",re.I)
_RELATIVE = re.compile(r"今天|今日|明天|明日|后天|大后天|后日|(\d+)天后|\b(?:today|tomorrow)\b",re.I)
_CLOCK = re.compile(
    r"(?<![\dA-Za-z])(?:(凌晨|早上|上午|中午|下午|晚上|晚间|傍晚)\s*)?"
    r"(\d{1,2})\s*(?::\s*(\d{1,2})(?!\d)|点(?:钟|整(?!理|合|改|顿|修|体)|半|一刻|三刻|\s*\d{1,2}\s*分(?!钟))?"
    r"|(?=(?:am|pm)\b))\s*(am|pm)?", re.I)
_LENGTH = re.compile(
    r"(?<![\d.a-z])(?:\d+(?:\.\d+)?\s*(?:个?小时|钟头|hours?|hrs?|h)"
    r"(?:\s*(?:半|\d+\s*(?:分钟|分|mins?|m)))?|\d+个半小时|半个?小时|[一三13]刻钟|"
    r"\d+\s*(?:分钟|分(?!析|之)|minutes?|mins?|m))(?![A-Za-z])", re.I)
_MEETING = re.compile(r"开会|会议(?!纪要|笔记|资料|准备|材料|室|记录|邀请)|例会|评审会|周会|站会|面试|晨会|"
                      r"组会|同步会|复盘会|讨论会|会谈|约见|电话会|视频会|看牙|复诊|碰头|"
                      r"\b(?:meeting|appointment|sync|standup|call|interview)\b",re.I)
_UNCHECKED = re.compile(r"^(?:[-*+]\s*)?\[\s*\]\s*")
_PREFIX = re.compile(r"^(?:待办|任务|提醒|会议|日程|todo|task|meeting)\s*[:：]\s*",re.I)


def _han_number(match):
    # “一点建议” and “修好一点” do not encode a timestamp.
    if match[0]=="一" and re.match(r"点(?:建议|意见|改动|东西|点|$)",match.string[match.end():]):
        if not re.search(r"(?:下午|中午|上午|晚上|凌晨|早上)\s*$",match.string[:match.start()]):
            return match[0]
    if match.string[match.end():].startswith("点心"):
        return match[0]
    word = match[0].replace("两","二").replace("〇","零")
    if "十" not in word and "百" not in word:
        return "".join(str(_DIGITS.index(c)) for c in word)
    value = pending = 0
    for ch in word:
        if ch in "十百":
            value += (pending or 1) * (10 if ch=="十" else 100)
            pending = 0
        else:
            pending = _DIGITS.index(ch)
    return str(value+pending)


def _duration(raw):
    if raw.startswith("半"):
        return 30
    if "刻钟" in raw:
        return 45 if raw[0] in "三3" else 15
    numbers = re.findall(r"\d+(?:\.\d+)?", raw)
    if re.search(r"小时|钟头|h",raw,re.I):
        value = Decimal(numbers[0])*60
        if "半" in raw:
            value += 30
        if len(numbers)>1:
            value += int(numbers[1])
        return _positive(int(value.quantize(1,rounding=ROUND_HALF_UP)),"时长")
    return _positive(int(numbers[0]),"时长")


def _calendar_date(anchor,year,month,day):
    if year:
        return date(int(year),int(month),int(day))
    # A yearless date is the nearest occurrence on or after the anchor.
    for year in range(anchor.year,anchor.year+5):
        try:
            result = date(year,int(month),int(day))
        except ValueError:
            continue
        if result >= anchor:
            return result
    raise ValueError("日期无效")


def _read_days(text,anchor):
    marks = []
    def add(match,value):
        marks.append((match.start(),value))
        return " "*len(match[0])
    def absolute(m):
        if not m[1] and "-" in m[0]:
            return m[0]  # A short hyphenated pair may be a product code.
        return add(m,_calendar_date(anchor,m[1],m[2],m[3]))
    def weekday(m):
        index = (_WEEK.index(m[2].replace("天","日").replace("末","六")) if m[2]
                 else _WEEK_NAMES.index(m[4].lower()))
        delta = index-anchor.weekday()
        prefix = (m[1] or m[3] or "").lower()
        if prefix in ("下","next"):
            delta += 7
        elif prefix=="下下":
            delta += 14
        elif not prefix and delta<0:
            delta += 7
        return add(m,anchor+timedelta(days=delta))
    def relative(m):
        token = m[0].lower()
        days = (int(m[1]) if m[1] else 3 if token=="大后天" else 2 if token in ("后天","后日")
                else 1 if token in ("明天","明日","tomorrow") else 0)
        return add(m,anchor+timedelta(days=days))
    text = _DATE.sub(absolute,text)
    text = _MONTH_NAME.sub(lambda m: add(m,_calendar_date(anchor,m[3],_MONTHS.index(m[1].lower())+1,m[2])),text)
    text = _WEEKDAY.sub(weekday,text)
    text = _RELATIVE.sub(relative,text)
    return text,sorted(marks)


def _clock_minutes(m, inherited=""):
    period = (m[1] or m[4] or inherited).lower()
    hour = int(m[2])
    spoken = re.search(r"点\s*(\d+)\s*分",m[0])
    minute = (int(m[3]) if m[3] else int(spoken[1]) if spoken else 30 if "半" in m[0]
              else 15 if "一刻" in m[0] else 45 if "三刻" in m[0] else 0)
    if m[4] and not 1 <= hour <= 12:
        raise ValueError("am/pm 请使用 1–12 点")
    if period in ("下午","晚上","傍晚","晚间","pm") and hour<12 or period=="中午" and hour<6:
        hour += 12
    if period in ("am","凌晨") and hour==12:
        hour = 0
    if hour>23 or minute>59:
        raise ValueError("时刻超出范围")
    return hour*60+minute


def _task(title,minutes,line,**params):
    return {"id":uuid4().hex,"title":title,"minutes":minutes,"priority":2,"period":"any",
            "earliest":"","due":"","depends":[],"split":False,"chunk":min(minutes,30),
            "locked":[],"done":False,"sourceLine":line,**params}


def _shelf_task(text, line, anchor):
    body = _UNCHECKED.sub("",text)
    lead = re.match(r"^(\d{4}-\d\d-\d\d)(?:\s+|$)",body)
    when = date.fromisoformat(lead[1]) if lead else anchor
    label = body[lead.end():] if lead else body
    tag = re.search(r"\s+#(重要|可延后)$",label)
    priority = 3 if tag and tag[1]=="重要" else 1 if tag else 2
    name = re.sub(r"\\([<>|*_~\x60\[\]\\])",r"\1",label[:tag.start()] if tag else label).strip()
    if not name:
        raise ValueError("缺少待办名称")
    return _task(name,30,line,priority=priority,earliest=when.isoformat()+"T00:00")


def _time_qualifier(text):
    t = _HAN_TIME.sub(_han_number,text)
    t = _CLOCK.sub(" ",_WEEKDAY.sub(" ",_DATE.sub(" ",_RELATIVE.sub(" ",t))))
    return not re.sub(r"截止|最晚|之前|之后|都要|做完|搞定|完成|结束|上午|下午|晚上|[前后在从起,\s]", "",t)


def _clauses(text):
    """Keep user order and source line. Dependencies are separate review decisions."""
    for clause in re.split(r"[;；。]+",text):
        clause = clause.strip()
        if not clause:
            continue
        shared = re.fullmatch(r"(.+?前)\s*,?\s*先(.+?)\s*,?\s*再(.+)",clause)
        if shared and _time_qualifier(shared[1]):
            for label in shared[2],shared[3]:
                yield shared[1]+" "+label.strip(" ,")
            continue
        shared = re.fullmatch(r"先(.+?),?再(.+?),([^,]+?前)(?:做完|搞定|结束|完成)",clause)
        if shared and _time_qualifier(shared[3]):
            for label in shared[1],shared[2]:
                yield shared[3]+" "+label.strip(" ,")
            continue
        # Avoid treating an instruction about an absolute time as a second task.
        pair = re.fullmatch(r"(.+?)(?:必须等|得等|要等|要等到|等到)(.+?)(?:结束|完成|完结|做完)(?:以后|之后)?(?:才行|再做)?",clause)
        if pair:
            yield pair[1].strip()
            yield pair[2].strip()
            continue
        pair = re.fullmatch(r"(.+?)(?:之前|前)\s*[,，]?\s*(?:要|得|务必)?先(?:完成|做完|做好)?\s*(.+)",clause)
        if pair and not _time_qualifier(pair[1]):
            yield pair[1].strip()
            yield pair[2].strip()
            continue
        pair = re.fullmatch(
            r"(?:等|先)?(.+?)(?:完成|做完|做好|改好|结束)(?:之?后)?\s*[,，]?\s*(?:再|才(?:能|可以)?|然后|接着)?\s*(.+)",clause)
        if pair and re.search(r"(?:完成|做完|做好|改好|结束)(?:之?后|[,，]?\s*(?:再|才能|才可以))",clause):
            yield pair[1].strip(" ,，")
            yield pair[2].strip(" ,，")
            continue
        parts = re.split(r"\s*(?:,?\s*然后再|,?\s*然后|,?\s*接着|,\s*再)\s*",clause)
        if len(parts)==1 and re.match(r"^(请)?先",clause):
            parts = re.split(r"再(?!次|现|版)",clause,maxsplit=1)
        if len(parts)>1 and all(parts):
            parts[0] = re.sub(r"^(?:请)?先(?:完成|做完|做好)?","",parts[0]).strip()
        for part in parts:
            # A comma between two independently timed activities is a task
            # boundary. Keep duration, minimum chunk and window qualifiers together.
            fragments = re.split(r"\s*[,，]\s*",part)
            current = fragments[0]
            for fragment in fragments[1:]:
                if _timed_activity(current) and _timed_activity(fragment):
                    yield current.strip()
                    current = fragment
                else:
                    current += "，"+fragment
            if current.strip():
                yield current.strip()


def _timed_activity(fragment):
    t = _HAN_TIME.sub(_han_number,fragment)
    if re.match(r"^(?:每|至少|不少于|最短|单次|提前|分|用时|时长|耗时|需要|截止|最晚|预计|可拆|可分)",t):
        return False
    if _time_qualifier(t) or not (_LENGTH.search(t) or _CLOCK.search(t)):
        return False
    t = _WEEKDAY.sub(" ",_DATE.sub(" ",_RELATIVE.sub(" ",t)))
    t = _CLOCK.sub(" ",_LENGTH.sub(" ",t))
    t = re.sub(r"之前|之后|以后|之间|时段内|时间窗|期间|早上|下午|上午|明天|今天|周[一二三四五六日]|(?:截止|最晚|前|后|起|在|至|到)", "",t)
    return bool(re.search(r"[\u3400-\u9fffa-zA-Z]", t))


def _one(text,anchor,line,warn):
    explicit_meeting = bool(re.match(r"^(?:会议|meeting)\s*:",text,re.I))
    text = _PREFIX.sub("", text).strip()
    text = re.sub(r"^(?:麻烦|请)?(?:帮我|替我|给我)?(?:安排一下|安排|排个|排一下|记一下|提醒我|加个|添加任务|添加|新增)\s*","",text)
    text = text.replace("这个周", "这周").replace("这个星期", "这星期")
    text = text.replace("明早","明天上午").replace("明晚","明天晚上").replace("今晚","今天晚上")
    text = re.sub(r"\btonight\b","today 晚上",text,flags=re.I)
    text = text.replace("一个半小时","1个半小时")
    text = _HAN_TIME.sub(_han_number,text)
    text = re.sub(r"(?i)(?<=[a-z])(?=\d+(?:\.\d+)?\s*(?:分钟|个半小时|小时))"," ",text)
    text = re.sub(r"(?<!最)([晚早])(?=\s*\d{1,2}\s*(?:点|:))",
                  lambda m:"晚上" if m[1]=="晚" else "早上",text)
    text = re.sub(r"(?<=\d)点整(?!理|合|改|顿|修|体)","点",text)
    text = re.sub(r"(?<=\d)T(?=\d\d:)"," ",text)
    text = re.sub(r"(?<!\d)(\d{1,2})\s*([-~–—至到])\s*(?=\d{1,2}点)",r"\1点\2",text)
    text = re.sub(r"\b(\d{1,2})\s*([-–])\s*(?=\d{1,2}\s*(?:am|pm)\b)",r"\1:00\2",text,flags=re.I)
    if "晚点" in text:
        warn("“晚点”没有具体时刻，请补充截止时间。")
        text = re.sub(r"晚点(?:之前|前|以后|之后)?"," ",text)
    text,dates = _read_days(text,anchor)
    when = dates[0][1] if dates else anchor
    clock = list(_CLOCK.finditer(text))
    if len(clock)>2:
        raise ValueError("同一项包含多个时间，请把它们分行写")
    priority = (3 if re.search(r"#?(?:重要|紧急|高优先级)|!高|\b(?:p0|p1|urgent|high priority)\b",text,re.I)
                else 1 if re.search(r"#?(?:可延后|低优先级)|!低|\b(?:p3|low priority)\b",text,re.I) else 2)
    text = re.sub(r"#(?:重要|紧急|可延后|高优先级|低优先级)|![高低]|\b(?:p[0-3]|urgent|(?:high|low) priority)\b",
                  lambda m:" "*len(m[0]),text,flags=re.I)
    is_meeting = explicit_meeting or bool(_MEETING.search(text))
    deadline = re.search(r"截止|截至|最晚|不晚于|\b(?:due|before|by)\b",text,re.I)
    after = re.search(r"最早|不早于|\b(?:after|from)\b",text,re.I)
    window = bool(re.search(r"之间|时段内|时间窗|期间|空档|抽空|抽出|\bbetween\b",text,re.I))
    begin = due = fixed = None
    interval = False
    if clock:
        def point(m,inherited=""):
            base = next((d for pos,d in reversed(dates) if pos<=m.start()),when)
            return datetime.combine(base,time.min)+timedelta(minutes=_clock_minutes(m,inherited))
        a = clock[0]
        pieces = [text[:a.start()]]
        left = point(a,clock[1][4] if len(clock)==2 and clock[1][4] else "")
        if len(clock)==2:
            b = clock[1]
            separator = text[a.end():b.start()].strip()
            next_day = bool(re.search(r"次日|翌日|第二天|next day",separator,re.I))
            right = point(b,"" if next_day else a[1] or a[4] or "")
            interval = bool(re.fullmatch(r"(?:[-~–—至到→]|\bto\b|and)\s*(?:次日|翌日|第二天|next day)?",
                                         separator,re.I))
            if interval and (next_day or right<left and left.hour>=18 and right.hour<8):
                if right.date()==left.date():
                    right += timedelta(days=1)
                if not next_day:
                    warn("结束时间按次日处理，请确认跨夜安排。")
            if right<=left:
                raise ValueError("结束时间须晚于开始，请检查日期和上下午")
            if not interval and not (re.search(r"后|起|after",separator,re.I) or after):
                raise ValueError("两个时刻的关系不明确，请补充“之后”和“之前”")
            if not interval:
                pieces.append(re.sub(r"之后|以后|起|后|不晚于|最晚|截止(?:到)?|\b(?:until|by|before)\b"," ",separator,flags=re.I))
            raw_tail = text[b.end():]
            pieces.append(re.sub(r"^\s*(?:之前|前|以内|之间|期间)"," ",raw_tail))
            begin,due = left,right
        else:
            tail = text[a.end():]
            before_clock = text[:a.start()]
            if deadline or re.match(r"^\s*(?:之前|以前|前|截止|为止)",tail):
                due = left
            elif after or re.match(r"^\s*(?:以后|之后|后|起|开始以后)",tail) or re.search(r"从\s*$",before_clock):
                begin = left
            else:
                fixed = left
            pieces.append(re.sub(r"^\s*(?:之前|以前|前|截止|为止|以后|之后|后|起)"," ",tail))
        text = " ".join(pieces)
    elif dates:
        if deadline or re.match(r"^\s*(?:之前|前|以前)",text[dates[0][0]:]):
            due = datetime.combine(when,time(23,59))
        else:
            begin = datetime.combine(when,time.min)
    pref = "any"
    for label,pat in (("am",r"早上|上午|早晨|\bmorning\b"),
                      ("pm",r"下午|中午|午后|\bafternoon\b"),("evening",r"晚上|傍晚|晚间|\bevening\b")):
        if re.search(pat,text,re.I):
            pref = label
            text = re.sub(pat," ",text,flags=re.I)
            break

    # Extract minimum block separately so “每段至少 30 分钟” cannot become total work.
    minimum = None
    part = re.search(r"(?:每(?:一)?(?:段|次|块)|最短(?:一)?(?:段|块)?|单(?:次|段|块)|min(?:imum)? (?:block|chunk))"
                     r"\s*(?:至少|不低于|不少于|最短|为|[:=])?\s*",text,re.I)
    if part and (duration:=_LENGTH.match(text,part.end())):
        minimum = _duration(duration[0])
        text = text[:part.start()]+" "+text[duration.end():]
    count = re.search(r"(?:允许|可以|能|可)?(?:拆分|拆|分|排)(?:成|为)?\s*(\d+)\s*(?:个时间段|次|段|块)",text)
    times = _positive(int(count[1]),"拆分次数") if count else None
    if count:
        text = text[:count.start()]+" "+text[count.end():]
    no_split = bool(re.search(r"不(?:要|可|能)?拆(?:分)?|连(?:续|着)做|一口气|\bunsplittable\b",text,re.I))
    split = not no_split and bool(minimum or (times and times>1) or
                                re.search(r"(?:可(?:以)?|允许|能)?(?:拆分|分段|分开做|拆开做|拆开|可拆)|\bsplit\b",text,re.I))
    if times and times>1:
        warn(f"已识别分 {times} 次的要求，实际块数由空档决定，请确认。")
    found = _LENGTH.search(text)
    minutes = _duration(found[0]) if found else minimum*times if minimum and times else minimum or 30
    if found:
        text = text[:found.start()]+" "+text[found.end():]
    if minutes>DAY*366:
        raise ValueError("时长超过一年，请拆成多项")
    if minimum and minimum>minutes:
        raise ValueError("最短块超过任务总时长")
    chunk = minimum or min(minutes,30, max(1,minutes//times) if times else minutes)
    title = re.sub(
        r"最早(?:从)?|最晚(?:在)?|不晚于|不早于|截至|截止(?:到)?|预计(?:用时|需要)?|用时|耗时|"
        r"大约|需要|优先安排|总共|共计|总时长|留出|偏好|尽量|时间窗|时段内|抽空|抽出|留足|时间固定|不可移动|不要动|别挪|固定|锁定|"
        r"不(?:要|可|能)?拆(?:分)?|允许拆(?:分)?|可(?:以)?(?:拆分|分段|分开做|拆开做|拆开|拆)|"
        r"(?:拆分|分段|分开做|拆开做|连着做|连续做|一口气)|"
        r"\b(?:due|before|after|from|by|at|between|split|unsplittable|for)\b"," ",text,flags=re.I)
    title = re.sub(r"\s+"," ",title)
    title = re.sub(r"^\s*(?:的|之前|以后|以前|之后|前(?=[^置台]))|(?:之前|以前|以后|之后)\s*$", "",title) if dates else title
    title = re.sub(r"^(?:从|在|前|于|后|开始)\s+|\s+(?:从|在|前|于|后|开始)$","",title.strip())
    title = title.strip(" ,。:。/，!?、-—()[]·")
    title = re.sub(r"(?<=[一-龥]) +(?=[一-龥])","",title)
    title = re.sub(r"^开始(?=开会|会议|直播)","",title)
    title = re.sub(r"[,，]\s*[,，]", "，",title)
    if not title:
        raise ValueError("缺少事项名称")
    if interval and not is_meeting and found and minutes<int((due-begin).total_seconds()/60):
        window = True
    if clock and (interval and not window or is_meeting and fixed):
        if fixed:
            begin,due = fixed,fixed+timedelta(minutes=minutes)
            if not found:
                warn("会议未注明时长，按 30 分钟预留。")
        return "busy",dict(id=uuid4().hex,title=title,start=_stamp(begin),end=_stamp(due),sourceLine=line)
    if is_meeting and not clock:
        warn("会议缺少明确时刻，暂作可移动任务。")
    locks = []
    if fixed:
        locks.append(dict(start=_stamp(fixed),end=_stamp(fixed+timedelta(minutes=minutes))))
    return "tasks",_task(title,minutes,line,priority=priority,
                         earliest=_stamp(begin) if begin else "",due=_stamp(due) if due else "",
                         split=split,chunk=chunk,period=pref,locked=locks)


def parse(text, anchor, settings):
    """Turn natural-language lines into editable drafts. No appointments are written."""
    base = date.fromisoformat(anchor)
    if not isinstance(text,str):
        raise ValueError("需要一段文本")
    result = {"tasks":[], "busy":[], "warnings":[]}
    lines = text.lstrip("\ufeff").splitlines()
    shelf = next((s.strip() for s in lines if s.strip()),"")=="# Shelf Pilot · 经营复核"
    markdown = shelf or any(re.match(r"^\s*(?:[-+*]\s*)?\[[ xX✓]\]",s) for s in lines)
    fence = None
    for number,raw in enumerate(lines,1):
        body = raw.strip()
        marker = re.match(r"^(?:\x60{3,}|~{3,})",body)
        if marker:
            if not fence:
                fence = marker[0][0]
            elif marker[0][0]==fence:
                fence = None
            continue
        if fence or not body or re.match(r"^(?:#+\s|(?:[-*+]\s*)?\[[xX✓]\])",body):
            continue
        def warn(message):
            result["warnings"].append(f"第 {number} 行 · {message}")
        if markdown and not (_UNCHECKED.match(body) or _PREFIX.match(body)):
            continue
        if shelf:
            if _UNCHECKED.match(body):
                try:
                    result["tasks"].append(_shelf_task(body,number,base))
                except ValueError as exc:
                    warn(str(exc))
            continue
        body = normalize("NFKC",_UNCHECKED.sub("",body))
        body = re.sub(r"^(?:[-+*•]\s+|\d+[.)、]\s*)","",body).strip()
        shared_day, shared_part = base, ""
        for clause in _clauses(body):
            try:
                prepared = _HAN_TIME.sub(_han_number,clause)
                # A later “三点开会” on the same line inherits the previous
                # explicit day and part, but not a previous hard deadline.
                explicit_day = (_DATE.search(prepared) or _WEEKDAY.search(prepared)
                                or _RELATIVE.search(prepared) or _MONTH_NAME.search(prepared)
                                or re.search(r"明早|明晚|今晚",prepared))
                if explicit_day:
                    shared_day,shared_part = base, ""
                first_clock = _CLOCK.search(prepared)
                if first_clock and not first_clock[1] and not first_clock[4] and shared_part:
                    pos = first_clock.start()
                    clause = prepared[:pos]+shared_part+prepared[pos:]
                group,row = _one(clause,shared_day,number,warn)
                if (not explicit_day and shared_day!=base and group=="tasks" and
                        not row["earliest"] and not row["due"] and not row["locked"]):
                    row["earliest"] = shared_day.isoformat()+"T00:00"
                if explicit_day:
                    stamp = (row.get("start") or row.get("earliest") or row.get("due") or
                             (row["locked"][0]["start"] if row.get("locked") else ""))
                    if stamp:
                        shared_day = date.fromisoformat(stamp[:10])
                if first_clock and first_clock[1]:
                    shared_part = first_clock[1]
                result[group].append(row)
            except (ValueError,OverflowError) as exc:
                warn("本项未加入。"+str(exc))
    events = sorted(result["busy"],key=lambda e:e["start"])
    previous = None
    for event in events:
        if previous and event["start"]<previous["end"]:
            result["warnings"].append(
                f"第 {previous['sourceLine']} 行和第 {event['sourceLine']} 行的会议时间重叠。")
        if not previous or event["end"]>previous["end"]:
            previous = event
    return result

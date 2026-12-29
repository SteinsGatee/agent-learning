"""Read calendar text into Shanghai busy windows and serialize planned blocks.

No network or calendar account access. Overlapping events are kept as separate
records, since the planner can union them without discarding their titles.
"""
from datetime import UTC, date, datetime, time, timedelta
from uuid import NAMESPACE_URL, uuid5
from zoneinfo import ZoneInfo

from icalendar import Calendar, Event
import recurring_ical_events


LOCAL = ZoneInfo("Asia/Shanghai")
_ONE_MINUTE = timedelta(minutes=1)


def _local(t):
    if not isinstance(t, datetime):
        t = datetime.combine(t, time.min)
    return t.astimezone(LOCAL) if t.tzinfo else t.replace(tzinfo=LOCAL)


def _many(value):
    return value if isinstance(value, list) else [value]


def _uid(*parts):
    return uuid5(NAMESPACE_URL, "daymark/" + "/".join(map(str, parts))).hex


def _check_rule(event):
    for rule in _many(event.get("RRULE", [])):
        # Avoid unbounded work on sub-hour schedules before they are expanded.
        if str(rule.get("FREQ", [""])[0]).upper() in {"MINUTELY", "SECONDLY"}:
            raise ValueError("请先把按分钟或秒重复的事件展开成普通日程。")
        if int(rule.get("INTERVAL", [1])[0]) < 1 or int(rule.get("COUNT", [1])[0]) < 1:
            raise ValueError("重复间隔和次数必须是正数。")
        if len(rule.get("BYSECOND", [])) > 1 or len(rule.get("BYMINUTE", [])) > 4:
            raise ValueError("重复事件过密，请缩小导入范围或使用普通日程。")


def _events(calendar):
    """Turn cancelled exceptions without DTSTART into explicit exclusions."""
    masters, removed, keep = {}, [], []
    for event in calendar.subcomponents:
        if event.name != "VEVENT":
            keep.append(event)
            continue
        uid = str(event.get("UID", ""))
        if str(event.get("STATUS", "")).upper() == "CANCELLED":
            if "RECURRENCE-ID" in event:
                removed.append((uid, event.decoded("RECURRENCE-ID")))
            continue
        if event.errors or "DTSTART" not in event:
            raise ValueError("存在缺失或损坏的日历时间，请核对原始文件。")
        for prop in ("DTSTART", "DTEND", "RECURRENCE-ID"):
            if prop in event and event[prop].params.get("TZID"):
                stamp = event.decoded(prop)
                if isinstance(stamp, datetime) and stamp.tzinfo is None:
                    raise ValueError("无法识别日历时区 " + str(event[prop].params["TZID"]))
        if _local(event.end)<_local(event.start):
            raise ValueError("存在结束早于开始的日历记录。")
        _check_rule(event)
        if not uid:
            uid = _uid(event.start, event.end, event.get("SUMMARY", ""))
            event["UID"] = uid
        if "RECURRENCE-ID" not in event:
            masters[uid] = event
        keep.append(event)
    for uid, stamp in removed:
        if uid in masters:
            masters[uid].add("EXDATE", stamp)
    calendar.subcomponents = keep


def import_ics(content: str, anchor: str, days: int = 28) -> list[dict]:
    """Expand events overlapping [anchor, anchor + days), for up to 366 days."""
    if not isinstance(content, str) or not content.strip():
        raise ValueError("请粘贴或导入非空 ICS 文本。")
    if type(days) is not int or not 1 <= days <= 366:
        raise ValueError("日历展开范围为 1–366 天。")
    start = _local(date.fromisoformat(anchor))
    stop = start + timedelta(days=days)
    rows = {}

    def add(uid, title, a, b):
        a, b = _local(a), _local(b)
        if b < a:
            raise ValueError("存在结束早于开始的日历记录。")
        if b == a or b <= start or a >= stop:
            return
        # Conservatively round outwards: do not expose a busy partial minute.
        a = a.replace(second=0, microsecond=0)
        if b.second or b.microsecond:
            b += _ONE_MINUTE
        b = b.replace(second=0, microsecond=0)
        key = _uid(uid, a.isoformat(), b.isoformat())
        rows[key] = {
            "id": key,
            "title": " ".join(str(title).split()) or "日历占用",
            "start": a.strftime("%Y-%m-%dT%H:%M"),
            "end": b.strftime("%Y-%m-%dT%H:%M"),
        }

    try:
        cal = Calendar.from_ical(content.lstrip("\ufeff").strip())
        if cal.name != "VCALENDAR":
            raise ValueError("需要完整的 VCALENDAR。")
        if str(cal.get("METHOD", "")).upper() == "CANCEL":
            return []
        _events(cal)
        for event in recurring_ical_events.of(cal).between(start, stop):
            if str(event.get("TRANSP", "")).upper() == "TRANSPARENT":
                continue
            if str(event.get("STATUS", "")).upper() == "CANCELLED":
                continue
            add(event.get("UID"), event.get("SUMMARY", ""), event.start, event.end)
        for group in cal.walk("VFREEBUSY"):
            for period in _many(group.get("FREEBUSY", [])):
                if str(period.params.get("FBTYPE", "BUSY")).upper() != "FREE":
                    add(group.get("UID"), "日历占用", period.start, period.end)
    except (AttributeError, IndexError, KeyError, TypeError, OverflowError, ValueError) as exc:
        raise ValueError("无法解析 ICS。"+str(exc)) from exc
    return sorted(rows.values(), key=lambda row: (row["start"], row["end"], row["id"]))


def export_ics(blocks: list[dict]) -> str:
    """Export only schedule blocks, with stable per-task part IDs and UTC times."""
    cal = Calendar()
    cal.add("PRODID", "-//Daymark//Local Agenda//ZH")
    cal.add("VERSION", "2.0")
    stamp = datetime.now(UTC).replace(microsecond=0)
    parts = {}
    for block in sorted(blocks, key=lambda x: (x["start"], x["end"])):
        a, b = (_local(datetime.fromisoformat(block[k])) for k in ("start", "end"))
        if b <= a:
            raise ValueError("安排的结束时间必须晚于开始。")
        key = block.get("task") or block.get("id") or block["title"]
        parts[key] = parts.get(key, 0) + 1
        event = Event()
        event.add("UID", _uid(key, parts[key]) + "@daymark.local")
        event.add("DTSTAMP", stamp)
        event.add("DTSTART", a.astimezone(UTC))
        event.add("DTEND", b.astimezone(UTC))
        event.add("SUMMARY", block["title"])
        cal.add_component(event)
    return cal.to_ical().decode("utf-8")

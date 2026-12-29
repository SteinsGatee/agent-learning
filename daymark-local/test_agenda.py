"""Independent feasibility and scoring tests for Daymark. All fixtures are synthetic."""
import copy
from collections import defaultdict
from datetime import date, datetime, timedelta
from functools import lru_cache
import random
import unittest

from agenda import plan, parse, import_ics, export_ics


DAY = "2026-12-28"  # Monday
SETTINGS = {"workdays":[1,2,3,4,5], "start":"09:00", "end":"18:00",
            "breakStart":"12:00", "breakEnd":"13:00", "buffer":10}


def at(clock, offset=0):
    return (date.fromisoformat(DAY)+timedelta(days=offset)).isoformat()+"T"+clock


def slot(start,end,offset=0):
    return {"start":at(start,offset),"end":at(end,offset)}


def task(name,minutes,**kwargs):
    return {"id":name, "title":name, "minutes":minutes, "priority":2,
            "period":"any", "earliest":"", "due":"", "depends":[], "split":False,
            "chunk":15, "locked":[], "done":False, **kwargs}


stamp = datetime.fromisoformat


class Agenda(unittest.TestCase):
    def check(self,tasks,events=(),days=1,settings=SETTINGS,now=None):
        inputs = copy.deepcopy((tasks,events,settings))
        result = plan(tasks,events,settings,DAY,days,now)
        self.assertEqual(inputs,(tasks,events,settings))
        lookup={t["id"]:t for t in tasks}
        actual=defaultdict(list)
        busy = [(stamp(e["start"])-timedelta(minutes=settings["buffer"]),
                 stamp(e["end"])+timedelta(minutes=settings["buffer"])) for e in events]
        last=None
        for block in result["blocks"]:
            a,b=stamp(block["start"]),stamp(block["end"])
            t=lookup[block["task"]]
            self.assertLess(a,b)
            self.assertFalse(t["done"])
            self.assertTrue(last is None or a>=last)
            last=b
            self.assertLessEqual(stamp(DAY),a)
            self.assertLessEqual(b,stamp(DAY)+timedelta(days=days))
            self.assertIn(a.isoweekday(),settings["workdays"])
            self.assertTrue(a.date()==b.date())
            self.assertGreaterEqual(a.strftime("%H:%M"),settings["start"])
            self.assertLessEqual(b.strftime("%H:%M"),settings["end"])
            if settings["breakStart"]:
                self.assertTrue(b.strftime("%H:%M")<=settings["breakStart"] or
                                a.strftime("%H:%M")>=settings["breakEnd"])
            self.assertTrue(all(b<=x or a>=y for x,y in busy))
            if t["earliest"]:
                self.assertGreaterEqual(a,stamp(t["earliest"]))
            if t["due"]:
                self.assertLessEqual(b,stamp(t["due"]))
            if not block["locked"] and now:
                self.assertGreaterEqual(a,stamp(now))
            actual[t["id"]].append(block)
        pending={r["task"] for r in result["unplaced"]}
        self.assertEqual(pending|set(actual),{t["id"] for t in tasks if not t["done"]})
        self.assertFalse(pending & set(actual))
        self.assertTrue(all(t["reason"] and t["suggestion"] for t in result["unplaced"]))
        for key,blocks in actual.items():
            job=lookup[key]
            minutes=[(stamp(b["end"])-stamp(b["start"])).total_seconds()//60 for b in blocks]
            self.assertEqual(sum(minutes),job["minutes"])
            if len(blocks)>1:
                self.assertTrue(job["split"])
                self.assertGreaterEqual(min(minutes),job["chunk"])
            self.assertEqual(sorted((b["start"],b["end"]) for b in blocks if b["locked"]),
                             sorted((b["start"],b["end"]) for b in job["locked"]))
            for pred in job["depends"]:
                if not lookup[pred]["done"]:
                    self.assertIn(pred,actual)
                    self.assertLessEqual(actual[pred][-1]["end"],blocks[0]["start"])
        return result

    def test_priority_cannot_displace_only_viable_window(self):
        tasks=[task("flex",170,priority=3),task("meeting prep",45,priority=1,
              earliest=at("09:15"),due=at("10:00"))]
        result=self.check(tasks)
        self.assertEqual(result["blocks"][0]["task"],"meeting prep")
        self.assertEqual(len(result["blocks"]),2)

    def test_deadline_inherits_through_a_chain_even_with_a_large_backlog(self):
        tasks=[task("end",30,due=at("10:15"),depends=["draft"]),
               task("draft",30,depends=["read"]),task("read",15,depends=["done"]),
               task("done",80,done=True)]
        tasks.extend(task(f"regular{i}",60,priority=3) for i in range(40))
        result=self.check(tasks)
        self.assertEqual([b["task"] for b in result["blocks"][:3]],["read","draft","end"])

    def test_now_busy_buffers_and_preferred_period(self):
        events=[dict(id="m",title="A",**slot("10:00","10:40")),
                dict(id="n",title="B",**slot("10:10","10:45"))]
        result=self.check([task("a",55),task("b",70,period="pm")],events,now=at("09:11")+":19")
        self.assertTrue(result["warnings"])
        self.assertEqual(result["blocks"][0]["start"],at("10:55"))
        self.assertEqual(result["blocks"][1]["start"],at("13:00"))
        now=self.check([task("confirm",10)],now=at("09:05")+":12")
        self.assertEqual(now["blocks"][0]["start"],at("09:06"))

    def test_hard_deadlines_override_soft_time_preferences(self):
        result=self.check([task("a",30,period="evening",due=at("11:00"))])
        self.assertEqual(len(result["blocks"]),1)
        self.assertTrue(result["warnings"])
        evening=self.check([task("b",90,period="evening")],settings={**SETTINGS,"end":"20:00"})
        self.assertEqual(evening["blocks"][0]["start"],at("18:00"))

    def test_minimum_preserved_when_greedy_would_leave_a_tiny_tail(self):
        s={**SETTINGS,"buffer":0,"end":"11:00"}
        events=[slot("10:00","10:20")]
        r=self.check([task("A",80,split=True,chunk=30)],events,settings=s)
        self.assertEqual(len(r["blocks"]),2)
        bad=self.check([task("B",80,split=True,chunk=45)],events,settings=s)
        self.assertEqual(len(bad["unplaced"]),1)
        self.assertIn("至少 45 分钟",bad["unplaced"][0]["reason"])
        contiguous=self.check([task("C",80)],events,settings=s)
        self.assertIn("连续",contiguous["unplaced"][0]["reason"])

    def test_cross_year_window_and_unfinished_parts(self):
        job=task("translate",180,earliest=at("16:00",3),due=at("10:00",4),split=True,chunk=30)
        result=self.check([job],days=5)
        self.assertEqual(result["blocks"][0]["start"],"2026-12-31T16:00")
        self.assertEqual(result["blocks"][-1]["end"],"2027-01-01T10:00")
        limited=self.check([job],days=4)
        self.assertFalse(limited["blocks"])
        self.assertIn("60 分钟",limited["unplaced"][0]["reason"])

    def test_multiple_locked_dates_past_blocks_and_unlocked_remainder(self):
        job=task("check",125,split=True,chunk=25,
                 locked=[slot("09:15","10:00"),slot("09:30","10:00",1)])
        tasks=[job,task("approval",15,depends=["check"])]
        result=self.check(tasks,days=2,now=at("10:10"))
        self.assertEqual(sum(x["locked"] for x in result["blocks"]),2)
        self.assertEqual(result["blocks"][-1]["task"],"approval")

    def test_conflicting_locks_are_not_moved_or_double_booked(self):
        jobs=[task("a",60,locked=[slot("10:00","11:00")]),
              task("b",30,locked=[slot("10:30","11:00")]),task("other",120)]
        r=self.check(jobs)
        self.assertEqual(len(r["unplaced"]),2)
        self.assertTrue(r["warnings"])
        self.assertGreaterEqual(r["blocks"][0]["start"],at("13:00"))
        r=self.check([jobs[0]], [slot("09:30","09:55")])
        self.assertEqual(len(r["unplaced"]),1)
        self.assertIn("冲突",r["unplaced"][0]["reason"])

    def test_duplicate_ids_invalid_lock_cycles_and_missing_dependency(self):
        with self.assertRaises(ValueError):
            plan([task("X",30),task("X",55)],[],SETTINGS,DAY)
        jobs=[task("cycle1",20,depends=["cycle2"]),task("cycle2",15,depends=["cycle1"]),
              task("missing",15,depends=["absent"]),task("bad",0),
              task("night",60,locked=[{"start":at("23:30"),"end":at("00:30",1)}]),
              task("invalid-child",20,depends=["bad"]),task("safe",60)]
        r=self.check(jobs,days=3)
        self.assertEqual(len(r["unplaced"]),6)
        self.assertEqual(r["blocks"][0]["task"],"safe")
        self.assertTrue(any("循环" in x["reason"] for x in r["unplaced"]))

    def test_daylight_ics_overlap_and_date_without_work(self):
        ics = export_ics([dict(task="busy",title="晨会",start=at("23:20",-1),end=at("09:45"))])
        busy = import_ics(ics,DAY,1)
        result=self.check([task("draft",90)],busy)
        self.assertEqual(result["blocks"][0]["start"],at("09:55"))
        bad=self.check([task("none",60)],settings={**SETTINGS,"workdays":[]})
        self.assertEqual(bad["blocks"],[])

    def test_random_small_instances_match_independent_exact_occupancy_dp(self):
        # All tasks have an explicit deadline. Small ten-minute grids let us
        # independently enumerate every starting minute and optional skip.
        rng=random.Random(31415)
        clock=lambda v: at(f"09:{v:02d}")
        settings={**SETTINGS,"start":"09:00","end":"09:10","buffer":0}
        weights=[0,1,4,9]
        for _ in range(80):
            jobs=[]
            candidates=[]
            for i in range(4):
                start=rng.randrange(0,7)
                due=rng.randrange(start+1,11)
                size=rng.randint(1,4)
                priority=rng.randint(1,3)
                jobs.append(task(str(i),size,priority=priority,earliest=clock(start),due=clock(due)))
                candidates.append([((1<<size)-1)<<p for p in range(start,due-size+1)])
            @lru_cache(None)
            def score(i,mask):
                if i==len(jobs):
                    return 0
                value=score(i+1,mask)
                for candidate in candidates[i]:
                    if mask&candidate==0:
                        value=max(value,weights[jobs[i]["priority"]]+score(i+1,mask|candidate))
                return value
            block=rng.randrange(10)
            result=self.check(jobs,[slot(f"09:{block:02d}",f"09:{block+1:02d}")],settings=settings)
            obtained=sum(weights[jobs[int(row["task"])]["priority"]] for row in result["blocks"])
            self.assertEqual(obtained,score(0,1<<block))

    def test_random_mix_of_locks_dependencies_busy_and_cross_day_work(self):
        rng=random.Random(341)
        for _ in range(24):
            jobs=[]
            for i in range(25):
                start=rng.randint(0,4)
                due=rng.randint(start+1,7)
                jobs.append(task(str(i),rng.randrange(1,12)*15,priority=rng.randint(1,3),
                                 split=bool(i%2),chunk=15,
                                 earliest=at("10:05",start),due=at("15:35",due),
                                 depends=[str(rng.randrange(i))] if i>0 and i%4==0 else [],
                                 period=rng.choice(["any","am","pm"])))
            jobs.append(task("pin",30,locked=[slot("09:00","09:30")]))
            result=self.check(jobs,[slot("10:30","10:45",n) for n in range(7)],days=7)
            self.assertTrue(result["blocks"])



class NaturalLanguage(unittest.TestCase):
    def read(self,text):
        return parse(text,DAY,SETTINGS)

    def task(self,text):
        draft=self.read(text)
        self.assertEqual(len(draft["tasks"]),1,msg=(text,draft))
        self.assertFalse(draft["busy"])
        return draft["tasks"][0]

    def test_deadline_earliest_locked_and_soft_preference(self):
        task=self.task("周五 17 点前提交合同 40分钟 #重要")
        self.assertEqual((task["due"],task["title"],task["minutes"],task["priority"]),
                         ("2027-01-01T17:00","提交合同",40,3))
        self.assertFalse(task["locked"])
        start=self.task("下午2点之后整理PPT60分钟")
        self.assertEqual((start["earliest"],start["minutes"],start["title"]),
                         (at("14:00"),60,"整理PPT"))
        self.assertFalse(start["locked"])
        slot_task=self.task("明天上午九点十五分读书半小时")
        self.assertEqual(slot_task["locked"],[slot("09:15","09:45",1)])
        soft=self.task("明天晚上写总结45分钟")
        self.assertEqual((soft["period"],soft["earliest"]),("evening",at("00:00",1)))
        self.assertFalse(soft["locked"])

    def test_ambiguous_or_impossible_input_is_surfaced(self):
        p=self.read("晚点之前提交日报\n2027-02-29 10:00 开会\n明天25:00 复盘\n签收30分钟")
        self.assertEqual([t["title"] for t in p["tasks"]],["提交日报","签收"])
        self.assertFalse(p["tasks"][0]["due"])
        self.assertFalse(p["tasks"][0]["locked"])
        self.assertEqual(p["tasks"][1]["sourceLine"],4)
        self.assertEqual(len(p["warnings"]),3)
        self.assertIn("第 1 行",p["warnings"][0])

    def test_mobile_punctuation_and_durations(self):
        t=self.task("明早九点半前交稿，预计一个半小时 ＃重要")
        self.assertEqual((t["minutes"],t["due"],t["priority"]),(90,at("09:30",1),3))
        t=self.task("明天１４：３０之后做排版 １．５小时 #可延后")
        self.assertEqual((t["minutes"],t["earliest"],t["priority"]),(90,at("14:30",1),1))
        self.assertEqual(self.task("整理文件一小时半")["minutes"],90)
        self.assertEqual(self.task("校对一刻钟")["minutes"],15)
        self.assertEqual(self.task("校对三刻钟")["minutes"],45)
        self.assertEqual(self.task("准备材料 1h30m")["minutes"],90)
        self.assertEqual(self.task("明天下午三点一刻预约取件45分钟")["locked"][0]["start"],at("15:15",1))
        self.assertEqual(self.task("录音 18:05 15分钟")["locked"][0]["end"],at("18:20"))

    def test_split_minimum_and_contiguous_explicit_window(self):
        entry=self.task("上午写代码 2小时，可拆分，每段至少45分钟")
        self.assertEqual((entry["split"],entry["chunk"],entry["minutes"]),(True,45,120))
        p=self.read("排版分两次，每次三十分钟")
        self.assertTrue(p["warnings"])
        self.assertEqual((p["tasks"][0]["minutes"],p["tasks"][0]["chunk"]),(60,30))
        self.assertFalse(self.task("整理素材 90分钟，不要拆分")["split"])
        entry=self.task("明天下午 2 点到 4 点之间，写 1 小时方案")
        self.assertEqual((entry["earliest"],entry["due"],entry["minutes"]),(at("14:00",1),at("16:00",1),60))
        entry=self.task("14:00 后、17:00 前写提案 45分钟")
        self.assertEqual((entry["earliest"],entry["due"]),(at("14:00"),at("17:00")))

    def test_relationship_clauses_keep_source_order_and_line_numbers(self):
        lines=["先起草文档 45分钟，再校对 20分钟",
               "文件审查 20分钟完成才能提交 10分钟",
               "统计 25分钟做好后复核 10分钟",
               "月报 30分钟交给审核前，先完成数据核对 45分钟",
               "发版必须等验收完成", "发布之前得先审稿"]
        result=self.read("\n".join(lines))
        self.assertFalse(result["warnings"])
        self.assertEqual([x["minutes"] for x in result["tasks"]],
                         [45,20,20,10,25,10,30,45,30,30,30,30])
        self.assertEqual([x["sourceLine"] for x in result["tasks"]],[i//2+1 for i in range(12)])
        self.assertTrue(all(not x["depends"] for x in result["tasks"]))
        names=[x["title"] for x in result["tasks"]]
        self.assertEqual(names[:6],["起草文档","校对","文件审查","提交","统计","复核"])
        self.assertEqual(names[-4:],["发版","验收","发布","审稿"])

    def test_eng_zh_cross_year_and_overnight(self):
        p=self.read("Friday 5pm project meeting for 45 minutes\n"
                    "Jan 2 2027 at 2pm dentist appointment for 1h\n"
                    "明晚11点至次日1点 值班\n"
                    "next Monday 2-3pm team sync\n"
                    "1月5日 9:10–10:20 小组会")
        self.assertEqual([(b["start"],b["end"]) for b in p["busy"]],[
            ("2027-01-01T17:00","2027-01-01T17:45"),
            ("2027-01-02T14:00","2027-01-02T15:00"),
            (at("23:00",1),at("01:00",2)),
            ("2027-01-04T14:00","2027-01-04T15:00"),
            ("2027-01-05T09:10","2027-01-05T10:20"),
        ])
        t=self.task("Review deck by Friday 5pm 45 min")
        self.assertEqual(t["due"],"2027-01-01T17:00")
        self.assertEqual((t["minutes"],t["title"]),(45,"Review deck"))
        self.assertEqual(self.task("明天上午10点15分写稿1小时30分钟")["minutes"],90)

    def test_busy_overlap_and_source(self):
        result=self.read("10:00-11:00 例会\n10:30-11:10 面试\n录音 30分钟")
        self.assertEqual([r["sourceLine"] for r in result["busy"]],[1,2])
        self.assertEqual([r["sourceLine"] for r in result["tasks"]],[3])
        self.assertIn("重叠",result["warnings"][0])

    def test_markdown_and_shelf_pilot_documents(self):
        raw="# 书展\n海报用 A2\n- [ ] 16:00 前 核对印刷文件 45分钟 #重要\n- [x] 已完成\n~~~\n- [ ] 代码块\n~~~\nTODO: 整理照片 1小时"
        result=self.read(raw)
        self.assertEqual([t["title"] for t in result["tasks"]],["核对印刷文件","整理照片"])
        self.assertEqual(result["tasks"][0]["due"],at("16:00"))
        self.assertEqual(result["tasks"][1]["sourceLine"],8)
        shelf=("# Shelf Pilot · 经营复核\n\n"
               "- [ ] 2027-01-06 46000M P1 A\\_B 净额变化 −¥20.56 #可延后\n"
               "  依据 · 2011-12-05 的订单\n  行动 · 当天核对\n- [x] 已做")
        item=self.task(shelf)
        self.assertEqual(item["minutes"],30)
        self.assertEqual(item["earliest"],"2027-01-06T00:00")
        self.assertEqual(item["title"],"46000M P1 A_B 净额变化 −¥20.56")
        self.assertEqual(item["sourceLine"],3)
        self.assertEqual(item["priority"],1)

    def test_shared_deadline_and_mobile_same_line_period(self):
        d=self.read("周五 17:00 前，先核对报价30分钟，再签单15分钟")
        self.assertEqual([r["minutes"] for r in d["tasks"]],[30,15])
        self.assertEqual([r["due"] for r in d["tasks"]],["2027-01-01T17:00"]*2)
        self.assertFalse(d["warnings"])
        p=self.read("明天下午两点开会一小时，三点整理笔记30分钟")
        self.assertEqual(p["busy"][0]["end"],at("15:00",1))
        self.assertEqual(p["tasks"][0]["title"],"整理笔记")
        self.assertEqual(p["tasks"][0]["locked"],[slot("15:00","15:30",1)])
        span=self.read("周二晚8点线上讨论会一小时")["busy"][0]
        self.assertEqual(span["start"],at("20:00",1))

    def test_not_every_number_is_a_clock_or_duration(self):
        self.assertFalse(self.task("为活动订两点心")["locked"])
        self.assertEqual(self.task("记录一点建议")["title"],"记录一点建议")
        d=self.task("下周二写代码 3 小时，能拆成两块，每块 90 分钟")
        self.assertEqual((d["title"],d["minutes"],d["chunk"]),("写代码",180,90))

    def test_calendar_day_is_assigned_to_each_explicit_window(self):
        p=self.task("今天15:00之后，周五17:00之前，完成复核 2小时")
        self.assertEqual((p["earliest"],p["due"]),(at("15:00"),"2027-01-01T17:00"))
        d=self.read("周二下午写报告90分钟，周四下午做演讲40分钟")
        self.assertEqual([(x["minutes"],x["earliest"]) for x in d["tasks"]],
                         [(90,at("00:00",1)),(40,at("00:00",3))])


if __name__ == "__main__":
    unittest.main()

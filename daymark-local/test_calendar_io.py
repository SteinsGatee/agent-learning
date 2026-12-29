import unittest

from icalendar import Calendar
from calendar_io import export_ics, import_ics


def ics(*events, header=""):
    body = "".join("BEGIN:VEVENT\n" + event + "\nEND:VEVENT\n" for event in events)
    return f"BEGIN:VCALENDAR\nVERSION:2.0\n{header}{body}END:VCALENDAR\n"


class Calendars(unittest.TestCase):
    def test_exdate_override_cancelled_and_transparent(self):
        sample = ics(
            "UID:r\nDTSTART:20310106T013000Z\nDURATION:PT1H\nSUMMARY:例会\n"
            "RRULE:FREQ=DAILY;COUNT=6\nEXDATE:20310107T013000Z",
            "UID:r\nRECURRENCE-ID:20310108T013000Z\nSTATUS:CANCELLED",
            "UID:r\nRECURRENCE-ID:20310109T013000Z\nDTSTART:20310109T070000Z\n"
            "DTEND:20310109T073000Z\nSUMMARY:换时段",
            "UID:task\nDTSTART:20310109T130000\nDURATION:PT2H\nTRANSP:TRANSPARENT",
            "UID:cancel\nDTSTART:20310110T120000\nDURATION:PT2H\nSTATUS:CANCELLED",
        )
        rows = import_ics(sample, "2031-01-06")
        self.assertEqual([r["start"] for r in rows], [
            "2031-01-06T09:30", "2031-01-09T15:00", "2031-01-10T09:30", "2031-01-11T09:30",
        ])
        self.assertEqual(rows[1]["title"], "换时段")
        self.assertEqual(rows[1]["end"], "2031-01-09T15:30")
        self.assertEqual(len({x["id"] for x in rows}), 4)
        self.assertEqual(import_ics(sample, "2031-01-09", 2), rows[1:3])

    def test_daylight_saving_time_and_local_floating_events(self):
        sample = ics(
            "UID:ny\nDTSTART;TZID=America/New_York:20260306T090000\n"
            "DTEND;TZID=America/New_York:20260306T093000\nRRULE:FREQ=WEEKLY;COUNT=2",
            "UID:local\nDTSTART:20260305T103000\nDURATION:PT15M\nSUMMARY:本地会议",
        )
        rows = import_ics(sample,"2026-03-05")
        self.assertEqual([x["start"] for x in rows], [
            "2026-03-05T10:30","2026-03-06T22:00","2026-03-13T21:00",
        ])

    def test_all_day_cross_year_exclusive_boundaries_and_partial_minutes(self):
        source = ics(
            "UID:all\nDTSTART;VALUE=DATE:20270101\nSUMMARY:元旦",
            "UID:night\nDTSTART:20261231T231500\nDTEND:20270101T011500",
            "UID:next\nDTSTART:20270102T000000\nDURATION:PT20M",
            "UID:before\nDTSTART:20261231T230000\nDURATION:PT1H",
            "UID:sec\nDTSTART:20270101T101055\nDTEND:20270101T102001",
        )
        self.assertEqual([(x["start"],x["end"]) for x in import_ics(source,"2027-01-01",1)],[
            ("2026-12-31T23:15","2027-01-01T01:15"),
            ("2027-01-01T00:00","2027-01-02T00:00"),
            ("2027-01-01T10:10","2027-01-01T10:21"),
        ])

    def test_120_days_and_bound(self):
        source = ics("UID:all\nDTSTART;VALUE=DATE:20261229\nRRULE:FREQ=DAILY")
        self.assertEqual(len(import_ics(source,"2026-12-29",120)),120)
        for days in (0,-1,367):
            with self.assertRaises(ValueError):
                import_ics(source,"2026-12-29",days)
        for text in ["bad",ics("UID:missing"),ics("UID:repeat\nDTSTART:20261229T102000\nRRULE:FREQ=SECONDLY")]:
            with self.assertRaises(ValueError):
                import_ics(text,"2026-12-29")

    def test_time_zone_header_rdate_and_reversed_event(self):
        event = "UID:a\nDTSTART:20270101T090000\nDTEND:20270101T100000"
        source = ics(event+"\nRDATE:20270104T090000",header="X-WR-TIMEZONE:America/New_York\n")
        rows=import_ics(source,"2027-01-01")
        self.assertEqual([r["start"] for r in rows],["2027-01-01T22:00","2027-01-04T22:00"])
        with self.assertRaises(ValueError):
            import_ics(ics(event.replace("T100000","T080000")),"2027-01-01")
        with self.assertRaises(ValueError):
            import_ics(ics("UID:a\nDTSTART;TZID=Invalid/Wonder:20270101T090000\nDURATION:PT1H"),"2027-01-01")

    def test_freebusy_mixed_intervals(self):
        sample = ics(header=(
            "BEGIN:VFREEBUSY\nUID:status\n"
            "FREEBUSY;FBTYPE=FREE:20310106T010000Z/PT1H\n"
            "FREEBUSY;FBTYPE=BUSY:20310106T030000Z/PT45M,20310106T070000Z/20310106T080000Z\n"
            "END:VFREEBUSY\n"
        ))
        rows=import_ics(sample,"2031-01-06")
        self.assertEqual([x["end"] for x in rows],["2031-01-06T11:45","2031-01-06T16:00"])

    def test_roundtrip_unicode_and_escaping_stable_per_task_ordinal(self):
        name = "新年工作室，台账;文档,发布\\周报"*6
        blocks = [
            dict(task="a",title=name,start="2026-12-31T23:15",end="2027-01-01T00:45"),
            dict(task="a",title=name,start="2027-01-01T12:00",end="2027-01-01T12:45"),
        ]
        text = export_ics(blocks)
        self.assertTrue(text.endswith("\r\n"))
        self.assertNotIn("ATTENDEE",text)
        self.assertNotIn("ORGANIZER",text)
        self.assertTrue(all(len(row.encode())<=75 for row in text.split("\r\n")))
        rows = import_ics(text,"2026-12-31",2)
        self.assertEqual([(e["start"],e["end"],e["title"]) for e in rows],
                         [(e["start"],e["end"],e["title"]) for e in blocks])
        def uids(data):
            return [str(x["UID"]) for x in Calendar.from_ical(data).walk("VEVENT")]
        self.assertEqual(len(set(uids(text))),2)
        blocks[0]["start"]="2026-12-31T23:10"
        self.assertEqual(uids(export_ics(blocks[::-1])),uids(text))


if __name__ == "__main__":
    unittest.main()

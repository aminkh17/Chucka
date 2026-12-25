import datetime as dt
import unittest

import priority


def job(company):
    return {"company": company, "role": "Engineer", "stage": "Interview 1 completed",
            "last": dt.date(2026, 11, 25), "temp": "HOT", "next": "Await response"}


def project(name):
    return {"name": name, "status": "active", "open": 4, "done": 2,
            "updated": dt.date(2026, 12, 21), "explicit": None, "due": None}


def task(text, raw=None, source="Tasks.md"):
    return {"text": text, "raw": raw or text, "due": None, "project": "",
            "source": source, "mtime": dt.date(2026, 12, 21)}


class WorkingDayTests(unittest.TestCase):
    def test_weekends_and_australian_holidays_are_not_working_days(self):
        self.assertEqual(priority.public_holiday(dt.date(2026, 12, 25)), "Christmas Day")
        self.assertFalse(priority.is_working_day(dt.date(2026, 12, 25)))
        self.assertEqual(priority.public_holiday(dt.date(2026, 12, 26)), "Boxing Day")
        self.assertEqual(priority.public_holiday(dt.date(2026, 12, 28)),
                         "Boxing Day (observed)")
        self.assertEqual(priority.public_holiday(dt.date(2026, 4, 3)), "Good Friday")
        self.assertEqual(priority.public_holiday(dt.date(2026, 11, 3)), "Melbourne Cup Day")
        self.assertIsNone(priority.public_holiday(dt.date(2026, 12, 24)))
        self.assertTrue(priority.is_working_day(dt.date(2026, 12, 24)))
        self.assertEqual(priority.non_working_day(dt.date(2026, 10, 24)), "weekend")
        self.assertFalse(priority.is_working_day(dt.date(2026, 10, 24)))

    def test_holiday_top3_skips_job_lane_and_job_hunting_task(self):
        jobs = [job("Zinc Group")]
        projects = [project("Magic"), project("Yurdum")]
        tasks = {"learn": [], "write": [], "review": [],
                 "other": [task("Apply to jobs on Seek and Indeed",
                                raw="Apply to jobs #job", source="Job Hunting/Jobs.md"),
                           task("Review the dataset updates")]}
        holiday = priority.build_payload(jobs, projects, tasks, dt.date(2026, 12, 25))
        self.assertFalse(holiday["working_day"])
        self.assertNotIn("JOB", [t["lane"] for t in holiday["top3"]])
        self.assertNotIn("Apply to jobs on Seek and Indeed",
                         [t["title"] for t in holiday["top3"]])
        self.assertEqual(holiday["top3"][0]["title"], "Magic")
        weekday = priority.build_payload(jobs, projects, tasks, dt.date(2026, 12, 24))
        self.assertTrue(weekday["working_day"])
        self.assertEqual([t["lane"] for t in weekday["top3"]], ["JOB", "PROJECT", "TASK"])
        self.assertEqual(weekday["top3"][2]["title"], "Apply to jobs on Seek and Indeed")


if __name__ == "__main__":
    unittest.main()

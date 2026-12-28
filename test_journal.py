import os
import tempfile
import unittest
from datetime import date, datetime
from pathlib import Path
from unittest.mock import patch
from xml.etree import ElementTree

import dashboard as dash
import get_up as app
import sources as src


class Journal(unittest.TestCase):
    def test_first_late_duplicate_and_cross_year(self):
        now = datetime(2027,1,1,22,10,tzinfo=app.zone)
        rows = [{"body":"今天的起床时间是--2026-01-01 06:00:00。"}]
        with patch.object(src,"issue",return_value={"number":4}), patch.object(
                src,"comments",return_value=rows), patch.object(src,"api") as send:
            self.assertTrue(app.checkin(now))
            rows.append(send.call_args.args[1])
            self.assertFalse(app.checkin(now))
            send.assert_called_once()

    def test_bot_issue_and_foreign_comments(self):
        bot = {"login":"github-actions[bot]"}
        with patch.object(src,"pages",return_value=[dict(user=bot,title="GET UP",number=3),
                dict(user={"login":"guest"},body="text")]):
            self.assertEqual(src.issue("GET UP")["number"],3)
            self.assertEqual(len(list(src.comments({"number":3}))),1)

    def test_no_garmin_needed(self):
        with patch.dict(os.environ,{"GARMIN_SNAPSHOT":""}):
            self.assertEqual(app.private_metrics(date.today()),"")

    def test_snapshot_whitelist(self):
        with patch.dict(os.environ,{"GARMIN_SNAPSHOT":'{"date":"2027-01-01","hrv":50,"sleep":99}'}):
            self.assertEqual(app.private_metrics(date(2027,1,1)),"HRV 50 ms")
            self.assertEqual(app.private_metrics(date(2027,1,2)),"")

    def test_calendar(self):
        for y,n in [(2027,365),(2028,366),(2012,366)]:
            svg = ElementTree.fromstring(dash.heatmap(y,{}))
            self.assertEqual(len(svg.findall(".//{*}rect")),n+7)

    def test_report(self):
        first = date(2027,1,1)
        times = {first:360,first+dash.DAY:480,first+4*dash.DAY:660}
        self.assertEqual(dash.streak(times),(1,2))
        with tempfile.TemporaryDirectory() as folder:
            from contextlib import chdir
            with chdir(folder):
                dash.render(2027,date(2027,12,31),app.cfg,times,{first:3.2},{},src.repo)
                text = Path("README.md").read_text()
                self.assertIn("100.0%",text)
                self.assertIn("有 1 天在 07:00 前打卡",text)
                self.assertIn("3.20 km",text)
                self.assertIn("2027-12-01 — 2027-12-31",Path("reports.md").read_text())

    def test_refresh_and_failure(self):
        with patch.dict(os.environ,{"GITHUB_TOKEN":"fake","TG_TOKEN":""}), patch.object(
                app,"datetime") as dt, patch.object(app,"checkin") as check, patch.object(
                src,"issue",return_value={}), patch.object(src,"runs",side_effect=TimeoutError), patch.object(
                src,"notify") as notify, patch.object(app,"render") as render:
            dt.now.return_value=datetime(src.year,2,1,6,tzinfo=app.zone)
            with self.assertRaises(SystemExit):
                app.main("refresh")
            check.assert_not_called()
            with self.assertRaises(SystemExit):
                app.main("record")
            check.assert_called_once()
            notify.assert_called_once()
            render.assert_not_called()

    def test_seven_cutoff(self):
        d = date(2026,1,1)
        text,_ = dash.summary(d,d+dash.DAY,{d:419,d+dash.DAY:420},{},{})
        self.assertIn("早起 1 天",text)

    def test_excerpt_and_weather(self):
        self.assertEqual(dash.excerpt("2026第四十周\n\n* 跑步"),"跑步")
        self.assertEqual(src.chinese_weather({"weatherDesc":[{"value":"Smoky haze"}]}),"霾")

    def test_gap(self):
        svg = dash.trends(2026,date(2026,3,31),{date(2026,1,1):360,date(2026,3,1):420},{})
        ElementTree.fromstring(svg)
        self.assertNotIn("<line",svg)

    def test_tracks(self):
        log = src.RunLog()
        log.tracks = [(date(2026,1,1),5.4,"_p~iF~ps|U_ulLnnqC_mqNvxq`@")]
        svg = dash.routes(2026,date(2026,1,2),log)
        ElementTree.fromstring(svg)
        self.assertIn("<polyline",svg)
        self.assertNotIn("_p~iF",svg)

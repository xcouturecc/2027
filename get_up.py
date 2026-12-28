import json
import os
import sys
import tomllib
from datetime import datetime, date
from pathlib import Path
from zoneinfo import ZoneInfo

import sources as src
from dashboard import excerpt, DAY, clock, countdown, render, streak, summary

cfg = tomllib.loads(Path("journal.toml").read_text())
zone = ZoneInfo(cfg["timezone"])


def checkin(now):
    item = src.issue("GET UP", create=True)
    day = now.date()
    since = (day-DAY).isoformat()+"T00:00:00Z"
    if day in src.records(src.comments(item, since=since)):
        print("今天已记录")
        return False
    src.api(f"issues/{item['number']}/comments",
            {"body":f"今天的起床时间是--{now:%Y-%m-%d %H:%M:%S}。"})
    return True


def private_metrics(day):
    # Only accept a dated snapshot from a pre-existing sync. Never initiate a device sync.
    data = json.loads(src.env("GARMIN_SNAPSHOT") or "{}")
    if data.get("date") != str(day):
        return ""
    return " · ".join(f"{label} {data[k]}{unit}" for k,label,unit in
        [("hrv","HRV"," ms"),("bodyBattery","身体电量",""),("restingHeartRate","静息心率"," bpm")]
        if type(data.get(k)) in (int,float) and 0 <= data[k] <= 500)


def main(mode):
    now = datetime.now(zone)
    year = src.year
    today = now.date()
    if mode == "preview":
        Path("preview").mkdir(exist_ok=True)
        os.chdir("preview")
        render(year,date(year,1,1)-DAY,cfg,{},None,{},src.repo)
        return
    if mode not in ("record","refresh") or not src.env("GITHUB_TOKEN"):
        raise SystemExit("请使用 preview 本地预览，写入需由工作流触发")
    if mode == "record" and today.year != year:
        raise SystemExit("年份不符，请切换到当年仓库")
    if today.year < year or today > date(year+1,1,2):
        return
    fresh = mode == "record" and checkin(now)
    if fresh:
        parts = [f"✅ 起床打卡 · {now:%Y-%m-%d %H:%M}", src.env("MESSAGE","")[:300],
                 *countdown(cfg,today), src.optional("佳明快照",lambda: private_metrics(today))]
        src.notify("\n\n".join(filter(None,parts)))
    item = src.issue("GET UP")
    times = {d:m for d,m in src.records(src.comments(item)).items() if d.year==year}
    book = src.issue("周志", create=True)
    weeks = {}
    for row in src.comments(book):
        d = datetime.fromisoformat(row["created_at"]).astimezone(zone).date()
        if d.year == year and row["user"]["login"] == src.owner:
            weeks[d] = (row["html_url"], excerpt(row["body"]))
    runs = src.optional("跑步汇总",lambda:src.runs(cfg["running"]))
    if fresh and (src.env("TG_TOKEN") or src.env("DINGTALK_WEBHOOK")):
        stats,_ = summary(date(year,1,1),today,times,runs,weeks)
        delta = ""
        if today-DAY in times and today in times:
            diff = times[today]-times[today-DAY]
            delta = f"比昨天{'晚' if diff>0 else '早'} {abs(diff)} 分钟" if diff else "与昨天同一时间"
        km = ""
        if runs is not None:
            weekly = sum(v for d,v in runs.items() if today-today.weekday()*DAY <= d <= today)
            km = f"🏃 跑步记录\n昨日 {runs.get(today-DAY,0):.2f} km · 本周 {weekly:.2f} km"
        wake, sport = stats.split("\n\n")
        parts = [f"☀️ 早安 · 今年第 {now.timetuple().tm_yday} 天",
                 f"⏰ 连续打卡 {streak(times)[0]} 天" + (f" · {delta}" if delta else "")
                 + "\n" + wake.replace(" · 早起","\n早起"),
                 km + "\n" + "年度" + sport if km else sport]
        for icon, detail in zip(["🌤️","💻","📅","📖","🍃","🌏"],src.extras(today,zone)):
            if detail:
                parts.append(f"{icon} {detail}")
        src.notify("\n\n".join(filter(None,parts)))
    if runs is None:
        raise SystemExit("跑量暂不可用，保留上次报表，打卡记录不受影响")
    render(year,today,cfg,times,runs,weeks,src.repo)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv)>1 else "preview")

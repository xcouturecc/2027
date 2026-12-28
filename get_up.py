import json
import os
import sys
import tomllib
from datetime import datetime, date
from pathlib import Path
from zoneinfo import ZoneInfo

import sources as src
from morning import digest
from dashboard import excerpt, DAY, clock, countdown, render

cfg = tomllib.loads(Path("journal.toml").read_text())
zone = ZoneInfo(cfg["timezone"])


def checkin(now, item):
    day = now.date()
    since = (day-DAY).isoformat()+"T00:00:00Z"
    previous = src.records(src.comments(item, since=since)).get(day)
    if previous is not None:
        src.notify(f"☕ 今天已经打过卡了，首次打卡时间 {clock(previous)}。")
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
        src.notify("❌ 打卡失败，请切换到当年仓库。")
        raise SystemExit("年份不符，请切换到当年仓库")
    if today.year < year or today > date(year+1,1,2):
        return
    fresh = mode == "record"
    try:
        item = src.issue("GET UP", create=True)
        if fresh:
            fresh = checkin(now, item)
    except Exception:
        if fresh:
            src.notify("❌ 未能确认打卡成功，请检查打卡记录后重试。")
        raise SystemExit("打卡记录初始化失败") from None
    book = src.optional("周志初始化", lambda: src.issue("周志", create=True))
    try:
        times = {d:m for d,m in src.records(src.comments(item)).items() if d.year==year}
        if fresh:
            times.setdefault(today,now.hour*60+now.minute)
    except Exception:
        if fresh:
            src.notify("✅ 打卡已保存，历史记录暂不可用，晨报未生成。")
        raise SystemExit("读取记录失败") from None
    runs = src.optional("跑步汇总",lambda:src.runs(cfg["running"]))
    if fresh and src.env("BARK_URL"):
        try:
            options = [src.env("MESSAGE","")[:300], *countdown(cfg,today),src.optional("佳明快照",lambda: private_metrics(today))]
            message = digest(today,times,runs,src.extras(today,zone),options)
        except Exception:
            message = "✅ 打卡已保存，部分数据暂不可用，晨报未生成。"
        src.notify(message)
    if runs is None:
        raise SystemExit("跑量暂不可用，保留上次报表，打卡记录不受影响")
    if book is None:
        raise SystemExit("周志暂不可用，保留上次报表")
    weeks = {}
    for row in src.comments(book):
        d = datetime.fromisoformat(row["created_at"]).astimezone(zone).date()
        if d.year == year and row["user"]["login"] == src.owner:
            weeks[d] = (row["html_url"], excerpt(row["body"]))
    render(year,today,cfg,times,runs,weeks,src.repo)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv)>1 else "preview")

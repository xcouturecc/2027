import json
import os
import re
import sqlite3
import tempfile
from datetime import date, timedelta
from urllib.request import Request, urlopen

env = os.getenv
repo = env("GITHUB_REPOSITORY", "xcouturecc/2027")
owner, year = repo.split("/")
year = int(year)


def fetch(url, data=None, headers=None, raw=False):
    payload = json.dumps(data).encode() if data is not None else None
    req = Request(url, payload, {"Content-Type": "application/json", **(headers or {})})
    with urlopen(req, timeout=8) as response:
        return response.read() if raw else json.load(response)


def api(path, data=None, target=repo):
    token = env("GITHUB_TOKEN")
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    return fetch(f"https://api.github.com/repos/{target}/{path}", data, headers)


def pages(path, target):
    for page in range(1, 101):
        batch = api(f"{path}&per_page=100&page={page}", target=target)
        yield from batch
        if len(batch) < 100:
            return
    raise RuntimeError("记录过多，已停止以免生成不完整报表")


def issue(title, target=repo, create=False):
    for item in pages("issues?state=all", target):
        if item["user"]["login"] in (owner, "github-actions[bot]") and item["title"] == title and "pull_request" not in item:
            return item
    if create:
        return api("issues", {"title": title, "body": "每条评论记录一次，按本地日期归档。"})
    return {}


def comments(item, target=repo, since=""):
    if item:
        for row in pages(f"issues/{item['number']}/comments?since={since or '2000-01-01T00:00:00Z'}", target):
            if row["user"]["login"] in (owner, "github-actions[bot]"):
                yield row


def records(rows):
    times = {}
    for row in rows:
        match = re.search(r"今天的起床时间是--(\d{4}-\d\d-\d\d) (\d\d):(\d\d)", row["body"])
        if match:
            day, hour, minute = match.groups()
            if int(hour) < 24 and int(minute) < 60:
                times.setdefault(date.fromisoformat(day), int(hour)*60 + int(minute))
    return times


def optional(label, fn):
    try:
        return fn()
    except Exception as exc:
        print(f"::warning::{label}暂不可用 ({type(exc).__name__})")
        return None


class RunLog(dict):
    tracks = ()


def runs(source):
    content = fetch(f"https://raw.githubusercontent.com/{source}/master/run_page/data.db", raw=True)
    with tempfile.NamedTemporaryFile() as tmp:
        tmp.write(content)
        tmp.flush()
        db = sqlite3.connect(f"file:{tmp.name}?mode=ro&immutable=1", uri=True)
        try:
            db.execute("PRAGMA trusted_schema=OFF")
            log = RunLog({date.fromisoformat(d): km for d, km in db.execute("""
                SELECT substr(start_date_local,1,10), sum(distance)/1000
                FROM activities WHERE type IN ('Run','VirtualRun','TrailRun')
                GROUP BY 1""")})
            if any(col[1]=="summary_polyline" for col in db.execute("pragma table_info(activities)")):
                log.tracks = [(date.fromisoformat(d),km,line) for d,km,line in db.execute("""
                    SELECT substr(start_date_local,1,10), distance/1000, summary_polyline
                    FROM activities WHERE type IN ('Run','VirtualRun','TrailRun')
                    AND length(summary_polyline)>10 ORDER BY distance DESC""")]
            return log
        finally:
            db.close()


def chinese_weather(current):
    desc = (current.get("lang_zh") or current.get("weatherDesc") or [{}])[0].get("value","")
    if re.search("[一-龥]",desc) and not re.search("[a-zA-Z]",desc):
        return desc
    for key,label in [("haze","霾"),("thunder","雷雨"),("snow","雪"),("sleet","雨夹雪"),
                      ("drizzle","毛毛雨"),("rain","有雨"),("fog","雾"),("mist","薄雾"),
                      ("overcast","阴"),("cloud","多云"),("sunny","晴"),("clear","晴")]:
        if key in desc.lower():
            return label
    return "天气暂缺"


def extras(day, zone):
    yesterday = day - timedelta(days=1)
    def weather():
        from morning import weather_text
        return weather_text(fetch("https://wttr.in/Hangzhou?format=j1&lang=zh"))

    def activity():
        events = fetch(f"https://api.github.com/users/{owner}/events/public?per_page=100")
        from datetime import datetime
        rows = [e for e in events if datetime.fromisoformat(e["created_at"]).astimezone(
            zone).date() == yesterday]
        if not rows:
            return None
        names = sorted({e["repo"]["name"] for e in rows})
        pushes = sum(e["type"]=="PushEvent" for e in rows)
        return (f"昨日 GitHub · {len(rows)} 条公开动态，{pushes} 次推送\n"
                + "、".join(names[:3]) + (f" 等 {len(names)} 个仓库" if len(names)>3 else ""))

    def history():
        target = f"{owner}/{day.year-1}"
        old = records(comments(issue("GET UP", target), target, f"{day.year-1}-{day:%m}-01T00:00:00Z"))
        for d, m in old.items():
            if d.strftime("%m%d") == day.strftime("%m%d") and d.year == day.year-1:
                return f"去年今天 · {m//60:02}:{m%60:02} 打卡"

    def fact():
        rows = fetch(f"https://api.wikimedia.org/feed/v1/wikipedia/zh/onthisday/events/{day:%m/%d}",
                     headers={"User-Agent": f"AnnualJournal/1.0 (https://github.com/{repo})"})["events"]
        return f"历史上的今天 · {rows[0]['year']} 年 {rows[0]['text']}"

    def poem():
        data = fetch("https://v2.jinrishici.com/one.json")["data"]
        author = (data.get("origin") or {}).get("author")
        return data["content"] + (f"　— {author}" if author else "")

    country = ["jpn", "ita", "fra", "nor", "can", "aus", "usa"][day.weekday()]
    place = ["日本","意大利","法国","挪威","加拿大","澳大利亚","美国"][day.weekday()]
    return [optional(name, fn) for name, fn in [
        ("天气", weather), ("动态", activity), ("回顾", history), ("历史", fact), ("诗词", poem)
    ]] + [f"今日街景 · {place} https://randomstreetview.com/#{country}"]


def send_bark(message, address):
    match = re.fullmatch(r"https://bark\.xcouture\.cc/([A-Za-z0-9_-]+)/?", address.strip())
    if not match:
        raise ValueError("BARK_URL 配置无效")
    if isinstance(message, str):
        message = {"title": "起床打卡", "body": message}
    payload = {"group": "起床打卡", "isArchive": "1", **message, "device_key": match[1]}
    if len(json.dumps(payload, ensure_ascii=False).encode()) > 3300:
        payload["body"] = payload["body"].encode()[:2600].decode(errors="ignore") + "…"
    result = fetch("https://bark.xcouture.cc/push", payload, headers={"User-Agent":"CoutureJournal/1.0"})
    if result.get("code") != 200:
        raise ValueError("Bark 未确认接收")
    return True


def notify(message):
    address = env("BARK_URL")
    if address:
        return optional("Bark", lambda: send_bark(message,address))

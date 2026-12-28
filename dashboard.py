from datetime import date, timedelta
from pathlib import Path
from statistics import mean

DAY = timedelta(days=1)


def clock(m):
    return f"{round(m)//60:02}:{round(m)%60:02}"


def streak(times):
    best = current = 0
    previous = None
    for d in sorted(times):
        current = current+1 if previous == d-DAY else 1
        best = max(best, current)
        previous = d
    return current, best


def summary(start, end, times, runs, weeks):
    selected = {d:m for d,m in times.items() if start <= d <= end}
    avg = clock(mean(selected.values())) if selected else "—"
    km = sum(v for d,v in runs.items() if start <= d <= end) if runs is not None else None
    count = len(set(d.isocalendar()[:2] for d in weeks if start <= d <= end))
    distance = f"{km:.2f} km" if km is not None else "暂无数据"
    early = sum(m < 420 for m in selected.values())
    return (f"打卡 {len(selected)} 天 · 平均 {avg} · 早起 {early} 天 · 最长连续打卡 {streak(selected)[1]} 天\n\n"
            f"跑步 {distance} · 周志 {count} 周"), {"打卡":len(selected), "公里":km, "周志":count}


def heatmap(year, times):
    start = date(year,1,1)
    anchor = start - start.weekday()*DAY
    colors = ["#ccece4","#73cbb9","#269889","#115b58","#e5a454"]
    out = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 820 200" role="img">',
           '<title>起床时间分布</title><rect width="820" height="200" rx="14" fill="#f6f8f8"/>',
           '<g font-family="sans-serif" font-size="13" fill="#354852">']
    def label(x,y,s):
        out.append(f'<text x="{x}" y="{y}">{s}</text>')
    def block(x,y,color,title):
        out.append(f'<rect x="{x}" y="{y}" width="12" height="12" rx="3" fill="{color}"><title>{title}</title></rect>')
    for i,s in enumerate("一二三四五六日"):
        label(17,46+14*i,s)
    d = start
    while d.year == year:
        x = 40 + (d-anchor).days//7*14
        if d.day == 1:
            label(x,23,f"{d.month}月")
        m = times.get(d)
        color = "#e2e8e9" if m is None else colors[sum(m>=t for t in (360,420,480,600))]
        block(x,35+d.weekday()*14,color,f"{d} {clock(m) if m is not None else '无记录'}")
        d += DAY
    for i,s in enumerate(["06:00 前","06–07","07–08","08–10","10:00 起","无记录"]):
        block(40+i*128,158,(colors+["#e2e8e9"])[i],s)
        label(58+i*128,169,s)
    return "".join(out)+"</g></svg>\n"


def countdown(cfg, today):
    return [f"{name} · 还有 {(d-today).days} 天" for name,d in
            sorted(cfg["countdown"].items(),key=lambda x:x[1]) if d >= today]


def render(year, today, cfg, times, runs, weeks, repo):
    start, end = date(year,1,1), date(year,12,31)
    stop = min(today,end)
    percent = max(0,(stop-start).days+1)/((end-start).days+1)
    _, totals = summary(start,stop,times,runs,weeks)
    def bar(p):
        n = min(20,int(p*20))
        return f"`{'█'*n}{'░'*(20-n)}` {p:.1%}"
    url = f"https://github.com/{repo}"
    previous = f"https://github.com/{repo.split('/')[0]}/{year-1}"
    days = {d:m for d,m in times.items() if start <= d <= stop}
    notes = sorted(((d,item) for d,item in weeks.items() if start<=d<=stop), reverse=True)
    has_runs = bool(totals["公里"])
    active = bool(days or notes or has_runs)
    lines = [f"# {year} · {cfg['title']}", "![晨光下的山路](dawn.svg)"]
    nav = [f"[打卡与周志]({url}/issues)", f"[回看 {year-1}]({previous})"]
    if active:
        nav.insert(0,"[统计报告](reports.md)")
    lines.append("  ·  ".join(nav))
    if not active:
        lines += ["今年，记下每天几点起床、跑过哪些路，还有每周值得回味的小事。",
                  "用 iPhone 快捷指令完成第一次打卡后，这里就会显示起床记录。"]
    else:
        lines.append(f"## 截至 {stop:%m 月 %d 日}　({percent:.1%})")
        if days:
            last = max(days)
            early = sum(m < 420 for m in days.values())
            lines += [f"最近打卡　**{last:%m 月 %d 日　}{clock(days[last])}**",
                      f"| 打卡 | 平均起床 | 早起率 | 最长连续 |\n| --- | --- | --- | --- |\n"
                      f"| {len(days)} 天 | {clock(mean(days.values()))} | {early/len(days):.1%} | {streak(days)[1]} 天 |",
                      f"有 {early} 天在 07:00 前打卡。早起率按打卡天数计算。"]
        if has_runs:
            lines.append(f"累计跑步 **{totals['公里']:.2f} km**")
    goals = []
    for name,value in cfg["goals"].items():
        done,total = (totals[name],value) if name in totals else value
        if total and done is not None:
            goals.append(f"- {name}　{done:g} / {total}　{bar(done/total)}")
    if goals:
        lines += ["## 年度目标","\n".join(goals)]
    if events := countdown(cfg,stop):
        lines += ["## 倒计时","  \n".join(events)]
    if notes:
        lines += ["## 最近的周志", "\n".join(f"- {d:%m/%d}　[{title}]({link})"
                  for d,(link,title) in notes[:3])]
    if days:
        lines += ["## 起床日历","![全年打卡分布](calendar.svg)"]
    if has_runs:
        lines.append("## 跑过的路")
        if any(start<=d<=stop for d,_,_ in getattr(runs,"tracks",())):
            lines += ["每月选取有轨迹的最长一次跑步，各图独立缩放。","![每月跑步路线](tracks.svg)"]
        source = cfg["running"]
        lines += ["<details>\n<summary>全年跑步日历</summary>",
                  f"![年度跑步日历](https://raw.githubusercontent.com/{source}/master/assets/github_{year}.svg)", "</details>"]
    if days or has_runs:
        lines += ["<details>\n<summary>月均起床时间与跑量趋势</summary>",
                  "![平均起床时间和跑量](trends.svg)", "</details>"]
    reports = [f"# {year} · 生活记录", "仅统计本年度，周报按周一至周日划分。"]
    for title,mode in [("年度","year"),("月度","month"),("每周","week")]:
        reports.append("## "+title)
        a = start
        sections = []
        previous = None
        while a <= stop:
            b = end if mode=="year" else min(end, a+(6-a.weekday())*DAY if mode=="week"
                else (a.replace(day=28)+4*DAY).replace(day=1)-DAY)
            desc,metrics = summary(a,min(b,stop),times,runs,weeks)
            if previous and b <= stop and runs is not None:
                desc += f"\n\n较上期 · 打卡 {metrics['打卡']-previous['打卡']:+} 天 · 跑量 {metrics['公里']-previous['公里']:+.2f} km"
            previous = metrics
            sections.append(f"### {a} — {min(b,stop)}"+(" · 进行中" if b>stop else "")+"\n\n"+desc)
            a = b+DAY
        reports.extend(reversed(sections))
    for name,parts in [("README.md",lines),("reports.md",reports)]:
        Path(name).write_text("\n\n".join(parts)+"\n")
    Path("tracks.svg").write_text(routes(year,stop,runs))
    Path("trends.svg").write_text(trends(year,stop,times,runs))
    Path("calendar.svg").write_text(heatmap(year,times))


def trends(year,stop,times,runs):
    months = range(1,13)
    wake,km = [],[]
    for m in months:
        def values(data):
            return [v for d,v in data.items() if d.year==year and d.month==m and d<=stop]
        sample = values(times)
        wake.append(mean(sample) if sample else None)
        km.append(sum(values(runs)) if runs is not None and date(year,m,1)<=stop else None)
    out=['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 820 345"><title>月均起床时间与月跑量</title>',
         '<rect width="820" height="345" rx="14" fill="#f6f8f8"/><g font-family="sans-serif" font-size="15" fill="#354852" text-anchor="middle">']
    def label(x,y,s):
        out.append(f'<text x="{x}" y="{y}">{s}</text>')
    vals=[v for v in wake if v is not None] or [420]
    lo,hi=min(vals)-10,max(vals)+10
    peak=max([v or 0 for v in km]+[1])
    prev=None
    for i,(t,k) in enumerate(zip(wake,km)):
        x=47+i*66
        label(x,327,f"{i+1}月")
        if t is not None:
            y=59+80*(t-lo)/(hi-lo)
            if prev:
                out.append(f'<line x1="{x-66}" x2="{x}" y1="{prev}" y2="{y}" stroke="#249384" stroke-width="3"/>')
            out.append(f'<circle cx="{x}" cy="{y}" r="5" fill="#11665b"/>')
            label(x,y-12,clock(t))
            prev=y
        else:
            label(x,100,"—")
            prev=None
        if k is not None:
            h=k/peak*95
            out.append(f'<rect x="{x-19}" y="{300-h}" width="38" height="{h}" rx="4" fill="#267e77"/>')
            label(x,291-h,f"{k:.1f}")
        else:
            label(x,291,"—")
    out.append('<g text-anchor="start" font-weight="bold">')
    label(22,25,"月均起床时间")
    label(22,178,"月跑量  /  km")
    return ''.join(out)+'</g></g></svg>\n'


def excerpt(body):
    import re
    from html import escape
    for line in body.splitlines():
        text = line.strip().lstrip('#*- >')
        if not text or re.fullmatch(r'[0-9年 第零一二三四五六七八九十]+周[志记]?',text):
            continue
        text = re.sub(r'https?://\S+|[\[\]*_`<>@]','',text).strip()
        if text:
            return escape(text[:28]+('…' if len(text)>28 else ''))
    return "查看周志"


def route_points(encoded):
    import math
    coords = iter(encoded)
    def delta():
        n = 0
        for shift in range(0,35,5):
            b = ord(next(coords))-63
            n |= (b&31)<<shift
            if b<32:
                return ~(n>>1) if n&1 else n>>1
        raise ValueError()
    lat = lon = 0
    points=[]
    try:
        while True:
            lat += delta()
            lon += delta()
            points.append((lon,-lat))
    except StopIteration:
        pass
    if len(points)<2:
        return ""
    xs,ys=zip(*points)
    cx,cy=(max(xs)+min(xs))/2,(max(ys)+min(ys))/2
    ratio=math.cos(math.radians(cy/100000))
    scale=92/max((max(xs)-min(xs))*ratio,max(ys)-min(ys),1)
    return " ".join(f"{(x-cx)*ratio*scale:.1f},{(y-cy)*scale:.1f}" for x,y in points[::max(1,len(points)//500)])


def routes(year,stop,runs):
    out=['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 820 312"><title>每月最长有轨迹跑步</title>',
         '<rect width="820" height="312" rx="14" fill="#f6f8f8"/>']
    for i in range(12):
        x,y=70+i%6*136,65+i//6*152
        title=f"{i+1}月 · —"
        for d,km,encoded in getattr(runs,"tracks",()):
            if d.year==year and d.month==i+1 and d<=stop:
                try:
                    pts=route_points(encoded)
                except ValueError:
                    continue
                if pts:
                    title=f"{i+1}月 · {km:.1f} km"
                    out.append(f'<polyline transform="translate({x} {y})" points="{pts}" fill="none" stroke="#10786b" stroke-width="2.3" stroke-linejoin="round"/>')
                    break
        out.append(f'<text x="{x}" y="{y+70}" text-anchor="middle" font-family="sans-serif" font-size="15" fill="#354852">{title}</text>')
    return ''.join(out)+'</svg>\n'

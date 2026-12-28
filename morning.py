from datetime import date
from statistics import mean

from dashboard import clock, DAY, streak


def stamp(day):
    return f"{day:%Y年%m月%d日} 星期{'一二三四五六日'[day.weekday()]}"


def weather_text(data):
    from sources import chinese_weather
    from datetime import datetime
    current, forecast = data["current_condition"][0], data["weather"][0]
    lines = ["🌤️ 今日杭州",f"{chinese_weather(current)} · {forecast['mintempC']}～{forecast['maxtempC']}°C"]
    fields = [f"{label} {current[key]}{unit}" for key,label,unit in
              [("temp_C","当前","°C"),("FeelsLikeC","体感","°C"),("humidity","湿度","%")]
              if current.get(key) is not None]
    if fields:
        lines.append(" · ".join(fields))
    sun = (forecast.get("astronomy") or [{}])[0]
    try:
        rise, setting = [datetime.strptime(sun[k].strip(),"%I:%M %p") for k in ("sunrise","sunset")]
        lines.append(f"日出 {rise:%H:%M} · 日落 {setting:%H:%M}")
    except (KeyError,ValueError,AttributeError):
        pass
    return "\n".join(lines)


def digest(day,times,runs,extras,repo,options=()):
    start, end = date(day.year,1,1), date(day.year+1,1,1)
    pct = ((day-start).days+1)/(end-start).days
    n = round(10*pct)
    title = (f"🌅 早安，Couture\n{stamp(day)}\n距离新年还有 {(end-day).days} 天\n"
             f"{'▰'*n}{'▱'*(10-n)} {pct:.1%}")
    weather, activity, history, fact, poem, street = extras
    times = {d:m for d,m in times.items() if start<=d<=day}
    avg = round(mean(times.values()))
    diff = times[day]-avg
    comparison = f"比平均{'晚' if diff>0 else '早'} {abs(diff)} 分钟" if diff else "与平均时间相同"
    early = sum(t<420 for t in times.values())
    current, best = streak(times)
    wake = (f"⏰ 我的早起\n今日 {clock(times[day])} · 平均 {clock(avg)}\n{comparison}\n"
            f"打卡 {len(times)} 天 · 早起 {early} 天（{early/len(times):.1%}）\n"
            f"连续打卡 {current} 天 · 最长 {best} 天")
    sport = "✅ 打卡已保存，跑量暂不可用。"
    if runs is not None:
        def km(since):
            return sum(v for d,v in runs.items() if since<=d<=day)
        sport = (f"🏃 我的跑步\n昨日 {runs.get(day-DAY,0):.2f} km · 本周 {km(day-day.weekday()*DAY):.2f} km\n"
                 f"本月 {km(day.replace(day=1)):.2f} km · 年度 {km(start):.2f} km")
    parts = [title,weather,wake,sport,*options]
    for icon,detail in zip(("💻","📅","📖","🍃 每日诗词\n","🌏"),(activity,history,fact,poem,street)):
        if detail:
            parts.append(f"{icon} {detail[:480]}".replace("\n ","\n"))
    parts.append(f"📊 年度生活记录\nhttps://github.com/{repo}")
    return "\n────────────\n".join(filter(None,parts))

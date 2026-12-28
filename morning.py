from datetime import date
from statistics import mean

from dashboard import clock, DAY, streak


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
    weather, activity, history, fact, poem, street = extras
    times = {d:m for d,m in times.items() if start<=d<=day}
    avg = round(mean(times.values()))
    diff = times[day]-avg
    comparison = f"今天{'晚' if diff>0 else '早'} {abs(diff)} 分钟" if diff else "与平均时间相同"
    early = sum(t<420 for t in times.values())
    current, best = streak(times)
    weekday = "一二三四五六日"[day.weekday()]
    subtitle = f"{day.year} 年 {day.month} 月 {day.day} 日　星期{weekday}"
    parts = [f"⏰ 起床记录\n平均 {clock(avg)} 起床 · {comparison}\n"
             f"连续打卡 {current} 天 · 最长 {best} 天\n"
             f"累计 {len(times)} 天 · 早起 {early} 天（{early/len(times):.1%}）"]
    if weather:
        _, condition, *details = weather.splitlines()
        parts.append("\n".join([f"🌤 杭州天气　{condition}", *details]))
    if runs is not None:
        def km(since):
            return sum(v for d,v in runs.items() if since<=d<=day)
        parts.append(f"🏃 跑步记录\n昨日 {runs.get(day-DAY,0):.2f} km · 本周 {km(day-day.weekday()*DAY):.2f} km\n"
                     f"本月 {km(day.replace(day=1)):.2f} km · 年度 {km(start):.2f} km")
    else:
        parts.append("🏃 跑步记录\n打卡已保存，跑量暂不可用")
    progress = round(pct*10)
    parts.append(f"📅 年度进度　{pct:.1%}\n{'▰'*progress}{'▱'*(10-progress)}\n"
                 f"今年第 {(day-start).days+1} 天，距新年还有 {(end-day).days} 天")
    for detail in options:
        if detail:
            parts.append("📌 "+detail[:300])
    for icon,detail in [("💻",activity),("🗓",history),("📖",fact)]:
        if detail:
            parts.append(icon+" "+detail[:260].replace(" · ","\n",1))
    if poem:
        parts.append("🍃 每日诗词\n"+poem[:180])
    if street:
        parts.append("🌏 "+street.replace(" https://","\nhttps://",1))
    parts.append("📊 年度生活记录")
    return {"title":f"早安，Couture  ·  {clock(times[day])} 起床",
            "subtitle":subtitle, "body":"\n\n".join(parts),
            "url":f"https://github.com/{repo}"}

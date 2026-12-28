# 使用与迁移

本地执行 `python3 get_up.py preview` 在 preview/ 生成空白年度页，不调用外部服务。Python 3.12 以上，无第三方运行依赖。测试用 `python3 -m unittest`。使用 uv 时可执行 `uv run --frozen python -m unittest`。

## 启用

1. 将本目录内容放在年度仓库根目录，保留 .github 目录。仓库名为四位年份。需要开启 Issues 和 Actions，允许工作流写入 Issues 与默认分支。默认分支如有保护，需另行适配。
2. 将原有快捷指令的目标改到新仓库的默认分支，沿用 get_up.yml 和 message 输入。mode 省略时打卡，refresh 仅刷新。附言只进入通知，工作流输入本身不保密。时间取工作流开始执行时的北京时间。首次运行在读取跑量前自动创建 GET UP 和周志，打卡精确时间公开可见。不要在这两个 Issue 填写健康隐私。周志按仓库所有者发评论的日期分周，同周多条只计一周。
3. 仅用自建 Bark 推送。将完整的 https://bark.xcouture.cc/设备密钥/ 存入 Actions Secret `BARK_URL`。只在 JSON 请求体传递设备密钥。通知按起床打卡分组，不设置点击跳转，正文不附仓库或街景链接。不要将设备密钥写进快捷指令、仓库或附言。
4. 仅通过苹果快捷指令或 GitHub 手动触发，不自动运行。报告按自然年截断，首尾周可能不足七天。平均时间按本地午夜起的分钟数计算。跑量来自 running 仓库已同步的 Run、VirtualRun、TrailRun，数据可能滞后。跑步日历由 running 项目维护，路线图从公开轨迹提取，每月一条。手动修改 journal.toml 可设置目标、倒计时与跑步数据源。07:00 前打卡计入早起。月度折线只统计有打卡的日期。周志摘取首行有效正文。README、calendar.svg、tracks.svg、trends.svg 和 reports.md 由程序覆盖。
5. 佳明可选。在已有同步服务完成后，可由受信任的外部服务更新 GARMIN_SNAPSHOT 密钥，格式为 `{"date":"YYYY-MM-DD","hrv":50,"bodyBattery":80,"restingHeartRate":56}`。只读取当天数值，字段可以省略。没有配置自动写入端时直接跳过。不会连接手表、读取睡眠或等待同步。开启前确认Bark 接收设备和锁屏预览设置。
6. 下一年复用时调整 journal.toml 标题、目标和日程，按新仓库名设置 GITHUB_REPOSITORY 后生成预览，使用空白预览替换年度输出。去年今天从同一所有者的上年 GET UP 读取。

## 手机反馈

请求未到达 GitHub 时，工作流无法推送错误。

当天首次写入后只发晨报，附言随晨报发送。重复触发只提示首次时间。refresh 不发通知。07:00 前算早起。均值包含当天，按分钟取整。周跑量从周一算起，跨年时包含上年同周的跑步。推送依赖已配置的 Bark，未配置时只保留仓库记录。

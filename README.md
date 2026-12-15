# Sports2Calendar 赛事转播自动监控与日历同步

每天上午 10:00 自动检索以下重点赛事的**现场直播（Live）**计划，并同步至 Google Calendar（**Sports_Live** 日历）与本地 iCalendar 文件：
1. **NBA** (Amazon Prime Video、CCTV-5)
2. **德国国家男子足球队** (ARD / Das Erste、ZDF、CCTV-5)
3. **UEFA Champions League 欧洲冠军联赛** (Amazon Prime Video 独家周二、ZDF 现场直播)
4. **欧洲五大联赛（英超、西甲、德甲、意甲、法甲）CCTV-5 / 央视体育现场直播**

> ⚠️ **核心过滤规则（Live Only）**：
> 严格仅录入**现场直播（Live）**赛事。严禁加入任何“实况录像”、“录像”、“重播”、“回放”、“集锦”、“精选”（Re-Live、Wiederholung、Highlights、Zusammenfassung）。

## 监控平台

- **Amazon Prime Video** (德区独家欧冠周二现场直播、NBA Cup 现场直播)
- **德国公共电视台免费频道** (ARD / Das Erste、ZDF 德国男足及德国杯/欧冠现场直播)
- **CCTV-5 / CCTV-5+ / 央视体育** (NBA、欧洲五大联赛**全场现场直播**，过滤一切白天/深夜录像)

## 核心配置与文件

- **目标日历**：Google Calendar `Sports_Live`
  - Calendar ID: `368d686b0d872d1813a5e5ed87a809ad0e4791fa32b54859f620deab5a31747d@group.calendar.google.com`
- `sports_sync.py`: 赛事同步工具，内置自动剔除录像/重播机制，生成本地 `.ics` 并通过 `gcalendar` 推送至 `Sports_Live`。
- `sports_schedule.ics`: 本地 iCalendar 格式文件（含开赛前 30 分钟提醒）。
- `events_data.json`: 本地去重数据库（仅保留 Live 直播）。

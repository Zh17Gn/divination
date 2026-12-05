#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""农历 / 干支 / 月相 / 节气 计算（纯标准库，离线可用）。

覆盖范围：农历 1900-2100 年；月相与节气可用于任意现代日期。
所有数据在本地计算，不依赖网络或第三方库，便于一并打包进 exe。
"""

import math
from datetime import date, datetime, timedelta, timezone

# ---------------------------------------------------------------- 农历数据表
# 每年一个 16 位整数：低 4 位为闰月月份（0 表示无闰月）；
# 位 16 表示闰月天数（1=30 天，0=29 天）；
# 位 15..4 依次表示正月..十二月的大小月（1=30 天，0=29 天）。
LUNAR_INFO = [
    0x04bd8, 0x04ae0, 0x0a570, 0x054d5, 0x0d260, 0x0d950, 0x16554, 0x056a0, 0x09ad0, 0x055d2,  # 1900-1909
    0x04ae0, 0x0a5b6, 0x0a4d0, 0x0d250, 0x1d255, 0x0b540, 0x0d6a0, 0x0ada2, 0x095b0, 0x14977,  # 1910-1919
    0x04970, 0x0a4b0, 0x0b4b5, 0x06a50, 0x06d40, 0x1ab54, 0x02b60, 0x09570, 0x052f2, 0x04970,  # 1920-1929
    0x06566, 0x0d4a0, 0x0ea50, 0x06e95, 0x05ad0, 0x02b60, 0x186e3, 0x092e0, 0x1c8d7, 0x0c950,  # 1930-1939
    0x0d4a0, 0x1d8a6, 0x0b550, 0x056a0, 0x1a5b4, 0x025d0, 0x092d0, 0x0d2b2, 0x0a950, 0x0b557,  # 1940-1949
    0x06ca0, 0x0b550, 0x15355, 0x04da0, 0x0a5d0, 0x14573, 0x052d0, 0x0a9a8, 0x0e950, 0x06aa0,  # 1950-1959
    0x0aea6, 0x0ab50, 0x04b60, 0x0aae4, 0x0a570, 0x05260, 0x0f263, 0x0d950, 0x05b57, 0x056a0,  # 1960-1969
    0x096d0, 0x04dd5, 0x04ad0, 0x0a4d0, 0x0d4d4, 0x0d250, 0x0d558, 0x0b540, 0x0b5a0, 0x195a6,  # 1970-1979
    0x095b0, 0x049b0, 0x0a974, 0x0a4b0, 0x0b27a, 0x06a50, 0x06d40, 0x0af46, 0x0ab60, 0x09570,  # 1980-1989
    0x04af5, 0x04970, 0x064b0, 0x074a3, 0x0ea50, 0x06b58, 0x05ac0, 0x0ab60, 0x096d5, 0x092e0,  # 1990-1999
    0x0c960, 0x0d954, 0x0d4a0, 0x0da50, 0x07552, 0x056a0, 0x0abb7, 0x025d0, 0x092d0, 0x0cab5,  # 2000-2009
    0x0a950, 0x0b4a0, 0x0baa4, 0x0ad50, 0x055d9, 0x04ba0, 0x0a5b0, 0x15176, 0x052b0, 0x0a930,  # 2010-2019
    0x07954, 0x06aa0, 0x0ad50, 0x05b52, 0x04b60, 0x0a6e6, 0x0a4e0, 0x0d260, 0x0ea65, 0x0d530,  # 2020-2029
    0x05aa0, 0x076a3, 0x096d0, 0x04bd7, 0x04ad0, 0x0a4d0, 0x1d0b6, 0x0d250, 0x0d520, 0x0dd45,  # 2030-2039
    0x0b5a0, 0x056d0, 0x055b2, 0x049b0, 0x0a577, 0x0a4b0, 0x0aa50, 0x1b255, 0x06d20, 0x0ada0,  # 2040-2049
    0x14b63, 0x09370, 0x049f8, 0x04970, 0x064b0, 0x168a6, 0x0ea50, 0x06b20, 0x1a6c4, 0x0aae0,  # 2050-2059
    0x0a2e0, 0x0d2e3, 0x0c960, 0x0d557, 0x0d4a0, 0x0da50, 0x05d55, 0x056a0, 0x0a6d0, 0x055d4,  # 2060-2069
    0x052d0, 0x0a9b8, 0x0a950, 0x0b4a0, 0x0b6a6, 0x0ad50, 0x055a0, 0x0aba4, 0x0a5b0, 0x052b0,  # 2070-2079
    0x0b273, 0x06930, 0x07337, 0x06aa0, 0x0ad50, 0x14b55, 0x04b60, 0x0a570, 0x054e4, 0x0d160,  # 2080-2089
    0x0e968, 0x0d520, 0x0daa0, 0x16aa6, 0x056d0, 0x04ae0, 0x0a9d4, 0x0a2d0, 0x0d150, 0x0f252,  # 2090-2099
    0x0d520,  # 2100
]

GAN = "甲乙丙丁戊己庚辛壬癸"
ZHI = "子丑寅卯辰巳午未申酉戌亥"
ZODIAC = "鼠牛虎兔龙蛇马羊猴鸡狗猪"
CN_NUM = "零一二三四五六七八九"
LUNAR_MONTHS = ("正", "二", "三", "四", "五", "六", "七", "八", "九", "十", "十一", "腊")
WEEKDAYS = ("星期一", "星期二", "星期三", "星期四", "星期五", "星期六", "星期日")

# 24 节气名称，索引 0 = 小寒，按黄经每 15° 一个
SOLAR_TERMS = (
    "小寒", "大寒", "立春", "雨水", "惊蛰", "春分", "清明", "谷雨",
    "立夏", "小满", "芒种", "夏至", "小暑", "大暑", "立秋", "处暑",
    "白露", "秋分", "寒露", "霜降", "立冬", "小雪", "大雪", "冬至",
)

BASE_LUNAR_DATE = date(1900, 1, 31)  # 农历 1900 年正月初一


def _leap_month(year):
    return LUNAR_INFO[year - 1900] & 0xF


def _leap_days(year):
    if _leap_month(year):
        return 30 if (LUNAR_INFO[year - 1900] & 0x10000) else 29
    return 0


def _month_days(year, month):
    return 30 if (LUNAR_INFO[year - 1900] & (0x10000 >> month)) else 29


def _year_days(year):
    total = 348  # 12 * 29
    info = LUNAR_INFO[year - 1900]
    for m in range(1, 13):
        if info & (0x10000 >> m):
            total += 1
    return total + _leap_days(year)


def solar_to_lunar(day):
    """公历 date -> (农历年, 月, 日, 是否闰月)。支持 1900-2100 年。"""
    day = day.date() if isinstance(day, datetime) else day
    if not 1900 <= day.year <= 2100:
        return None
    offset = (day - BASE_LUNAR_DATE).days
    year = 1900
    while year < 2101 and offset >= _year_days(year):
        offset -= _year_days(year)
        year += 1
    if year > 2100:
        return None
    leap = _leap_month(year)
    for month in range(1, 13):
        mdays = _month_days(year, month)
        if offset < mdays:
            return year, month, offset + 1, False
        offset -= mdays
        if month == leap:
            ldays = _leap_days(year)
            if offset < ldays:
                return year, month, offset + 1, True
            offset -= ldays
    return None


def lunar_day_text(day):
    """农历日的中文写法，如 初一 / 十五 / 廿三 / 三十。"""
    if day == 10:
        return "初十"
    if day == 20:
        return "二十"
    if day == 30:
        return "三十"
    prefix, rest = divmod(day, 10)
    prefixes = ("初", "十", "廿", "卅")
    return prefixes[prefix] + (CN_NUM[rest] if rest else "十")


def lunar_text(day):
    """完整农历文本，如「丙午年 十月廿三」。"""
    result = solar_to_lunar(day)
    if not result:
        return "农历日期超出范围"
    year, month, mday, is_leap = result
    return f"{ganzhi_year(day)}年 {('闰' if is_leap else '')}{LUNAR_MONTHS[month - 1]}月{lunar_day_text(mday)}"


def ganzhi_year(day):
    """干支年（以农历年为准，即正月初一分界）。"""
    result = solar_to_lunar(day)
    year = result[0] if result else day.year
    idx = (year - 4) % 60
    return GAN[idx % 10] + ZHI[idx % 12]


def zodiac(day):
    """生肖。"""
    result = solar_to_lunar(day)
    year = result[0] if result else day.year
    return ZODIAC[(year - 4) % 12]


def shichen(day):
    """时辰（23:00-01:00 为子时）。"""
    hour = day.hour if isinstance(day, datetime) else 0
    return ZHI[((hour + 1) // 2) % 12] + "时"


# ---------------------------------------------------------------- 月相
KNOWN_NEW_MOON = datetime(2000, 1, 6, 18, 14, tzinfo=timezone.utc)
SYNODIC_MONTH = 29.530588853
MOON_PHASES = (
    (1.8457, "新月", "●"),
    (7.3826, "娥眉月", "☾"),
    (9.2283, "上弦月", "◐"),
    (14.7653, "盈凸月", "◕"),
    (16.6110, "满月", "○"),
    (22.1480, "亏凸月", "◕"),
    (23.9937, "下弦月", "◑"),
    (29.5306, "残月", "☽"),
)


def moon_info(moment=None):
    """返回 (月相名称, 符号, 月龄天数, 亮度百分比)。"""
    moment = moment or datetime.now()
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    else:
        moment = moment.astimezone(timezone.utc)
    days = (moment - KNOWN_NEW_MOON).total_seconds() / 86400.0
    age = days % SYNODIC_MONTH
    name, symbol = MOON_PHASES[-1][1], MOON_PHASES[-1][2]
    for limit, phase_name, phase_symbol in MOON_PHASES:
        if age < limit:
            name, symbol = phase_name, phase_symbol
            break
    illum = (1 - math.cos(2 * math.pi * age / SYNODIC_MONTH)) / 2
    return name, symbol, age, round(illum * 100)


# ---------------------------------------------------------------- 节气
def _julian_day(moment):
    """UTC datetime -> 儒略日。"""
    return moment.timestamp() / 86400.0 + 2440587.5


def _sun_longitude(moment):
    """太阳视黄经（度），精度约 0.01°，足够节气日期计算。"""
    t = (_julian_day(moment) - 2451545.0) / 36525.0
    mean_lon = 280.46646 + 36000.76983 * t + 0.0003032 * t * t
    mean_anom = 357.52911 + 35999.05029 * t - 0.0001537 * t * t
    rad = math.radians
    center = (
        (1.914602 - 0.004817 * t - 0.000014 * t * t) * math.sin(rad(mean_anom))
        + (0.019993 - 0.000101 * t) * math.sin(rad(2 * mean_anom))
        + 0.000289 * math.sin(rad(3 * mean_anom))
    )
    omega = 125.04 - 1934.136 * t
    return (mean_lon + center - 0.00569 - 0.00478 * math.sin(rad(omega))) % 360


def _term_moment(year, index):
    """计算某年某节气的 UTC 时刻（index 0=小寒）。"""
    target = (285 + index * 15) % 360
    start = datetime(year, 1, 1, tzinfo=timezone.utc)
    end = datetime(year + 1, 1, 1, tzinfo=timezone.utc)
    step = timedelta(hours=6)
    prev = start
    prev_lon = _sun_longitude(prev)
    cur = prev + step
    while cur <= end:
        cur_lon = _sun_longitude(cur)
        # 判断 target 是否落在 (prev_lon, cur_lon] 的正向弧段内
        span = (cur_lon - prev_lon) % 360
        if span > 0 and 0 < (target - prev_lon) % 360 <= span:
            ratio = ((target - prev_lon) % 360) / span
            return prev + (cur - prev) * ratio
        prev, prev_lon = cur, cur_lon
        cur += step
    return None


_TERM_CACHE = {}


def solar_term(day):
    """返回 (当前所处节气, 距下一个节气天数)。"""
    day = day.date() if isinstance(day, datetime) else day
    year = day.year
    if year not in _TERM_CACHE:
        _TERM_CACHE[year] = [_term_moment(year, i) for i in range(24)]
    moments = _TERM_CACHE[year]
    local = datetime(day.year, day.month, day.day, tzinfo=timezone.utc)

    # 年初若还没到小寒，当前节气仍是上一年的冬至
    if moments[0] and local < moments[0]:
        if year - 1 not in _TERM_CACHE:
            _TERM_CACHE[year - 1] = [_term_moment(year - 1, i) for i in range(24)]
        prev_winter = _TERM_CACHE[year - 1][23]
        days_to_next = (moments[0] - local).days if moments[0] else None
        return "冬至", days_to_next

    current_idx = 0
    for i, moment in enumerate(moments):
        if moment and moment <= local:
            current_idx = i
    next_idx = (current_idx + 1) % 24
    next_moment = moments[next_idx]
    if next_idx == 0:
        if year + 1 not in _TERM_CACHE:
            _TERM_CACHE[year + 1] = [_term_moment(year + 1, i) for i in range(24)]
        next_moment = _TERM_CACHE[year + 1][0]
    days_to_next = (next_moment - local).days if next_moment else None
    return SOLAR_TERMS[current_idx], days_to_next


# ---------------------------------------------------------------- 黄历宜忌（建除十二神）
# 依据：《协纪辨方书》建除家以「月建」与「日支」推定十二值日，
# 建、除、满、平、定、执、破、危、成、收、开、闭周而复始。
# 月建以「节」为界（立春建寅、惊蛰建卯……小寒建丑），非农历初一。
JIANCHU_NAMES = ("建", "除", "满", "平", "定", "执", "破", "危", "成", "收", "开", "闭")

# 每一神取两项宜、两项忌；用程序员 / CTF 的语汇转译传统建除取向，小注只是玩笑，不作保证。
JIANCHU_RULES = {
    "建": {"yi": [("立新项目", "骨架一次搭对"), ("提 PR", "一次过 CI")],
           "ji": [("强推 hotfix", "半夜回滚"), ("临时改需求", "边写边返工")]},
    "除": {"yi": [("清技术债", "老坑全填平"), ("删废分支", "仓库清爽")],
           "ji": [("上线前重构", "越改越炸"), ("接新需求", "除旧反增新")]},
    "满": {"yi": [("重构代码", "代码明显提高"), ("合榜", "一血到手")],
           "ji": [("骗分", "一分不得"), ("盲目发版", "半夜回滚")]},
    "平": {"yi": [("补单测", "覆盖率稳步升"), ("值班", "全天无告警")],
           "ji": [("乱改配置", "环境全崩"), ("赌运气", "概率性 bug")]},
    "定": {"yi": [("锁版本", "依赖不再飘"), ("定方案", "一次拍板")],
           "ji": [("临时改题", "思路全乱"), ("开会扯皮", "毫无结论")]},
    "执": {"yi": [("抓 bug", "一击必中"), ("写 exp", "一把打通")],
           "ji": [("乱动生产库", "删库跑路"), ("死磕 hint", "越看越懵")]},
    "破": {"yi": [("破防测试", "找到真漏洞"), ("删祖传代码", "轻装上阵")],
           "ji": [("强上 0day", "当场翻车"), ("重构核心", "全线飘红")]},
    "危": {"yi": [("备份数据", "睡个安稳觉"), ("灰度发布", "风险可控")],
           "ji": [("直连生产", "手抖就完"), ("凌晨上线", "心跳过速")]},
    "成": {"yi": [("AK 全场", "榜单冲顶"), ("合代码", "功能全跑通")],
           "ji": [("只看 wp", "复盘变围观"), ("临时加需求", "前功尽弃")]},
    "收": {"yi": [("收 flag", "分稳稳到账"), ("归档日志", "证据齐全")],
           "ji": [("弃疗", "到嘴的分飞了"), ("关掉终端", "进程全丢")]},
    "开": {"yi": [("开新坑", "灵感爆棚"), ("开源", "star 稳步涨")],
           "ji": [("虚拟机不快照", "一夜回到解放前"), ("开坑不填", "仓库坟场")]},
    "闭": {"yi": [("断网摸鱼", "世界清净"), ("关群消息", "专注写代码")],
           "ji": [("闭眼合并", "冲突满屏"), ("闭门造车", "白干三天")]},
}

# 彭祖百忌：日干、日支各自所忌之事
PENGZU_GAN = ("开仓", "栽植", "修灶", "剃头", "受田",
              "破券", "经络", "合酱", "汲水", "词讼")
PENGZU_ZHI = ("问卜", "冠带", "祭祀", "穿井", "哭泣", "远行",
              "苫盖", "服药", "安床", "会客", "吃犬", "嫁娶")


def _julian_day_number(day):
    """公历 date -> 当日正午儒略日数（JDN，整数）。"""
    y, m, d = day.year, day.month, day.day
    a = (14 - m) // 12
    y2 = y + 4800 - a
    m2 = m + 12 * a - 3
    return d + (153 * m2 + 2) // 5 + 365 * y2 + y2 // 4 - y2 // 100 + y2 // 400 - 32045


def ganzhi_day(day):
    """日干支（以公历日界为准）：序号 = (JDN + 49) mod 60，0 为甲子。"""
    day = day.date() if isinstance(day, datetime) else day
    idx = (_julian_day_number(day) + 49) % 60
    return GAN[idx % 10] + ZHI[idx % 12]


def month_branch(day):
    """月建地支：以十二「节」为界（立春后建寅，小寒后建丑）。"""
    day = day.date() if isinstance(day, datetime) else day
    term, _days = solar_term(day)
    if term not in SOLAR_TERMS:
        return ""
    # 节气序号每两位同属一个节气月：小寒/大寒→丑，立春/雨水→寅……
    return ZHI[((SOLAR_TERMS.index(term) // 2) + 1) % 12]


def jianchu_day(day):
    """建除十二值日名，如「满日」；建日 = 日支与月建同支。"""
    day = day.date() if isinstance(day, datetime) else day
    gz = ganzhi_day(day)
    day_branch = ZHI.index(gz[1])
    mb = month_branch(day)
    if mb not in ZHI:
        return ""
    return JIANCHU_NAMES[(day_branch - ZHI.index(mb)) % 12] + "日"


def almanac(day=None):
    """当日黄历宜忌：依建除十二神推演，附彭祖百忌，纯本地计算。"""
    day = day.date() if isinstance(day, datetime) else day
    day = day or date.today()
    gz = ganzhi_day(day)
    jc = jianchu_day(day)
    rules = JIANCHU_RULES.get(jc[:-1], JIANCHU_RULES["建"])
    gan_idx = GAN.index(gz[0])
    zhi_idx = ZHI.index(gz[1])
    return {
        "ganzhi_day": gz,
        "month_branch": month_branch(day),
        "jianchu": jc,
        "yi": list(rules["yi"]),
        "ji": list(rules["ji"]),
        "pengzu": f"{gz[0]}不{PENGZU_GAN[gan_idx]} · {gz[1]}不{PENGZU_ZHI[zhi_idx]}",
    }


def daily_info(moment=None):
    """汇总一条信息所需数据，便于界面一次读取。"""
    moment = moment or datetime.now()
    day = moment.date()
    lunar = lunar_text(day)
    gz = ganzhi_year(day)
    animal = zodiac(day)
    phase, phase_symbol, age, illum = moon_info(moment)
    term, days_to_next = solar_term(day)
    return {
        "date": f"{day.year}年{day.month}月{day.day}日",
        "weekday": WEEKDAYS[day.weekday()],
        "time": moment.strftime("%H:%M:%S"),
        "lunar": lunar,
        "ganzhi": gz + "年",
        "zodiac": animal,
        "shichen": shichen(moment),
        "moon": f"{phase_symbol} {phase}（月龄{age:.1f}天 · 亮度{illum}%）",
        "term": term,
        "days_to_next_term": days_to_next,
    }

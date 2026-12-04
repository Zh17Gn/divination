#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
易理象数体例 —— 六爻铜钱起卦的断卦规则

所依据的典籍体例：
    《周易》经传本文（卦辞、爻辞）
    王弼《周易略例·辩位》—— 爻位职名、初上无位
    《说卦传》—— 八卦卦德与取象
    朱熹《易学启蒙·考变占》—— 六种动爻数的取用之法
    《周易本义》—— 占辞的吉凶梯度

本模块只做纯规则运算（输入八卦数值与六爻阴阳），不依赖卦名数据，
便于单独校验、也便于被其他模块复用。

六爻位序约定：索引 0..5 对应 初、二、三、四、五、上，自下而上。
八卦数值约定：下爻 = 1、中爻 = 2、上爻 = 4，与 daily_divination.TRIGRAMS 一致。
"""

# ---------------------------------------------------------------------------
# 一、八卦：卦德、取象、家人（《说卦传》）
# ---------------------------------------------------------------------------
# 卦德：乾健、坤顺、震动、巽入、坎陷、离丽、艮止、兑说
TRIGRAM_VIRTUE = {
    0: "顺", 1: "动", 2: "陷", 3: "说",
    4: "止", 5: "丽", 6: "入", 7: "健",
}

# (卦名, 取象, 家人, 卦性)
TRIGRAM_XIANG = {
    0: ("坤", "地", "母", "柔顺承载"),
    1: ("震", "雷", "长男", "奋动震惊"),
    2: ("坎", "水", "中男", "险陷智谋"),
    3: ("兑", "泽", "少女", "喜悦口舌"),
    4: ("艮", "山", "少男", "静止笃实"),
    5: ("离", "火", "中女", "附丽光明"),
    6: ("巽", "风", "长女", "顺入进退"),
    7: ("乾", "天", "父", "刚健创始"),
}

# ---------------------------------------------------------------------------
# 二、爻位（王弼《周易略例·辩位》）
#     初为元士、二为大夫、三为三公、四为诸侯、五为天子、上为宗庙；
#     初、上无位（不论当位与否），二、五得中。
# ---------------------------------------------------------------------------
LINE_POSITION = (
    ("初", "元士", "始"),
    ("二", "大夫", "中"),
    ("三", "三公", ""),
    ("四", "诸侯", ""),
    ("五", "天子", "中"),
    ("上", "宗庙", "终"),
)

# 相应之配：初四、二五、三上
CORRESPONDENCE = {0: 3, 3: 0, 1: 4, 4: 1, 2: 5, 5: 2}

# 爻题：阳爻称九、阴爻称六；初、上居两端，爻题在前在后有别
YAO_NAMES_YANG = ("初九", "九二", "九三", "九四", "九五", "上九")
YAO_NAMES_YIN = ("初六", "六二", "六三", "六四", "六五", "上六")


def yao_name(idx, yang):
    """爻题，如「九四」「六二」。"""
    return (YAO_NAMES_YANG if yang else YAO_NAMES_YIN)[idx]

# ---------------------------------------------------------------------------
# 三、十二消息卦（十二辟卦）—— 以阴阳消长配十二月
#     复一阳生子、临二阳生丑……乾纯阳巳、姤一阴生午……坤纯阴亥
# ---------------------------------------------------------------------------
XIAOXI = {
    24: ("复", "子月（十一月）", "一阳来复", "阳气始生，宜静养待动"),
    19: ("临", "丑月（十二月）", "二阳浸长", "阳气渐长，宜进取而防盛"),
    11: ("泰", "寅月（正月）", "三阳开泰", "天地交泰，上下相通"),
    34: ("大壮", "卯月（二月）", "四阳壮盛", "阳刚壮盛，宜守正勿恃力"),
    43: ("夬", "辰月（三月）", "五阳决阴", "阳盛决阴，宜果断而戒躁"),
    1: ("乾", "巳月（四月）", "六阳纯阳", "纯阳至极，宜知亢龙之戒"),
    44: ("姤", "午月（五月）", "一阴始生", "阴气初萌，宜防微杜渐"),
    33: ("遁", "未月（六月）", "二阴浸长", "阴长阳退，宜退避守身"),
    12: ("否", "申月（七月）", "三阴否塞", "天地不交，宜收敛自守"),
    20: ("观", "酉月（八月）", "四阴观示", "阴盛阳微，宜静观自省"),
    23: ("剥", "戌月（九月）", "五阴剥阳", "阴盛剥阳，宜固本防倾"),
    2: ("坤", "亥月（十月）", "六阴纯阴", "纯阴至顺，宜含藏守静"),
}

# ---------------------------------------------------------------------------
# 四、变占法（朱熹《易学启蒙·考变占》）
#     动爻数不同，取用之法亦不同，此为断卦正宗，不可一律看动爻爻辞。
# ---------------------------------------------------------------------------
DUAN_RULES = {
    0: ("以本卦卦辞断", "六爻皆静，卦体未动，专看本卦卦辞。"),
    1: ("以本卦动爻爻辞断", "一爻独发，此爻即事之枢机。"),
    2: ("以本卦两动爻爻辞断，以上爻为主", "二爻俱动，两说并参，位高者主之。"),
    3: ("以本卦卦辞为主（贞）、变卦卦辞为辅（悔）",
        "三爻俱动，贞悔相参：本卦为现在，变卦为将来。"),
    4: ("以变卦两不变爻爻辞断，以下爻为主", "四爻俱动，动多静少，反取变卦之静爻为断。"),
    5: ("以变卦唯一不变爻爻辞断", "五爻俱动，一动不如一静，专看变卦中仅存之静爻。"),
    6: ("乾用九、坤用六；余卦以变卦卦辞断", "六爻皆动，全体皆变，故以变卦为归。"),
}

# ---------------------------------------------------------------------------
# 五、占辞（吉凶之辞）的梯度
#     《周易》断吉凶，本于卦爻辞中的「元吉、吉、无咎、悔亡、悔、吝、厉、凶」等字，
#     不是凭印象分级。此处给出各占辞的吉凶权重，用于推导吉凶依据。
# ---------------------------------------------------------------------------
PORTENTS = [
    # 否定式与无咎之辞（须先于肯定式匹配，否则「不利涉大川」会被读成「利涉大川」）
    ("无不利", "吉", 3),
    ("无咎", "平", 2),
    ("无悔", "平", 1),
    ("悔亡", "平", 1),
    ("无攸利", "小凶", -1),
    ("不利涉大川", "小凶", -1),
    ("不利有攸往", "小凶", -1),
    ("不利为寇", "小凶", -1),
    ("不利", "小凶", -1),
    # 四德与吉辞
    ("元亨利贞", "大吉", 4),
    ("元亨", "吉", 3),
    ("元吉", "大吉", 4),
    ("大吉", "大吉", 4),
    ("终吉", "吉", 2),
    ("初吉", "吉", 1),
    ("终凶", "凶", -3),
    ("终乱", "凶", -2),
    ("利见大人", "吉", 2),
    ("利涉大川", "吉", 2),
    ("利有攸往", "吉", 2),
    ("利建侯", "吉", 1),
    ("利贞", "吉", 1),
    ("利用", "小吉", 1),
    ("吉", "吉", 3),
    ("亨", "吉", 2),
    ("利", "小吉", 1),
    # 凶吝之辞
    ("悔", "小凶", -1),
    ("吝", "小凶", -1),
    ("厉", "小凶", -2),
    ("凶", "凶", -3),
    ("灾", "凶", -3),
    ("眚", "凶", -2),
]

# 吉凶七级由低到高的排序，供合并判断
LEVEL_ORDER = ["大凶", "凶", "小凶", "平", "小吉", "吉", "大吉"]


def trigram_of(bits):
    """三爻（自下而上，1=阳）转为八卦数值。"""
    return bits[0] + 2 * bits[1] + 4 * bits[2]


def trigram_text(value, inner=False):
    """八卦的体例描述：如「兑☱（泽·说）」。"""
    name, xiang, _fam, nature = TRIGRAM_XIANG[value]
    virtue = TRIGRAM_VIRTUE[value]
    return f"{name}（{xiang}·{virtue}）"


def hexagram_trigrams(lines):
    """返回 (上卦数值, 下卦数值)。"""
    return trigram_of(lines[3:6]), trigram_of(lines[0:3])


def body_reading(lines):
    """卦体：上下卦卦德连读 + 阴阳爻数 + 当位爻数。"""
    upper, lower = hexagram_trigrams(lines)
    u_name = TRIGRAM_XIANG[upper][0]
    l_name = TRIGRAM_XIANG[lower][0]
    u_virtue = TRIGRAM_VIRTUE[upper]
    l_virtue = TRIGRAM_VIRTUE[lower]

    yang = sum(lines)
    yin = 6 - yang
    if yang == 6:
        tone = "六阳纯乾，刚健之至"
    elif yang == 0:
        tone = "六阴纯坤，柔顺之至"
    elif yang > yin:
        tone = f"阳刚偏盛（阳{yang}阴{yin}）"
    elif yang < yin:
        tone = f"阴柔偏盛（阳{yang}阴{yin}）"
    else:
        tone = "阴阳各三，刚柔相济"

    return {
        "upper": upper,
        "lower": lower,
        "inner_outer": f"内{l_virtue}外{u_virtue}",
        "pair": f"上{u_name}下{l_name}",
        "virtue_text": f"内卦{l_name}（{l_virtue}），外卦{u_name}（{u_virtue}）—— {l_virtue}以{u_virtue}",
        "tone": tone,
        "dangwei": dangwei_count(lines),
    }


def is_dangwei(idx, yang):
    """是否当位。王弼：初、上无位，不论当位。"""
    if idx in (0, 5):
        return None
    # 二、四为阴位，三、五为阳位
    want_yang = 1 if idx in (2, 4) else 0
    return yang == want_yang


def dangwei_count(lines):
    """当位爻数（只计二三四五共四爻）。"""
    return sum(1 for idx in (1, 2, 3, 4) if is_dangwei(idx, lines[idx]))


def line_analysis(idx, yang, lines):
    """一爻的象数分析：位、中、应、比。

    返回 dict：
        pos       位名（初/二/…/上）
        role      爻位职名（元士/大夫/…/宗庙）
        yin_yang  「阳爻」/「阴爻」
        wei       「阳位」/「阴位」/「无位」
        dangwei   True/False/None
        zhong     是否得中（二、五）
        ying      与对爻的相应情况
        bi        与相邻爻的比
    """
    pos, role, extra = LINE_POSITION[idx]
    wei = "阳位" if idx in (2, 4) else ("阴位" if idx in (1, 3) else "无位")
    dang = is_dangwei(idx, yang)

    # 相应：初四、二五、三上，一阴一阳为相应，同阴同阳为「敌应」
    other = CORRESPONDENCE[idx]
    other_name = yao_name(other, lines[other])
    if lines[other] != yang:
        ying = f"与{other_name}相应"
    else:
        ying = f"与{other_name}敌应（俱为{'阳' if yang else '阴'}）"

    # 比：相邻之爻，同阴阳为「比」，异为「不比」
    bi_parts = []
    for nb in (idx - 1, idx + 1):
        if 0 <= nb <= 5:
            same = lines[nb] == yang
            bi_parts.append(f"{yao_name(nb, lines[nb])}{'同' if same else '异'}")

    if dang is True:
        dang_text = "当位"
    elif dang is False:
        dang_text = "失位"
    else:
        dang_text = "无位（初上不论）"

    zhong = idx in (1, 4)

    return {
        "pos": pos,
        "role": role,
        "yin_yang": "阳爻" if yang else "阴爻",
        "wei": wei,
        "dangwei": dang,
        "dangwei_text": dang_text,
        "zhong": zhong,
        "zhong_text": "得中" if zhong else "不中",
        "ying": ying,
        "bi": "、".join(bi_parts) if bi_parts else "—",
        "tag": extra,
    }


def line_summary(idx, yang, lines):
    """一行式爻象评语，如「九四：阳爻居阴位，失位；不中；与初六相应」。"""
    a = line_analysis(idx, yang, lines)
    parts = [f"{a['yin_yang']}居{a['wei']}，{a['dangwei_text']}"]
    if a["zhong"]:
        parts.append("得中")
    parts.append(a["ying"])
    return "；".join(parts)


# ---------------------------------------------------------------------------
# 六、变占法取用
# ---------------------------------------------------------------------------
def duan_decision(moving_idx):
    """依变占法决定以何爻（或何卦辞）为断。

    返回 dict：
        count      动爻数
        method     取用之法
        note       说明
        primary    主断之爻索引（None 表示以卦辞断）
        secondary  兼参之爻索引列表
        use_changed_yao  是否取变卦之爻（4、5 动时为 True）
    """
    moving_idx = sorted(moving_idx)
    n = len(moving_idx)
    method, note = DUAN_RULES[n]
    primary, secondary, use_changed = None, [], False

    if n == 1:
        primary = moving_idx[0]
    elif n == 2:
        primary = moving_idx[1]        # 以上爻为主
        secondary = [moving_idx[0]]
    elif n == 3:
        primary = None                 # 以两卦卦辞断
        secondary = list(moving_idx)
    elif n == 4:
        static = [i for i in range(6) if i not in moving_idx]
        primary = min(static)          # 以下爻为主
        secondary = [max(static)]
        use_changed = True
    elif n == 5:
        static = [i for i in range(6) if i not in moving_idx]
        primary = static[0]
        use_changed = True

    return {
        "count": n,
        "method": method,
        "note": note,
        "primary": primary,
        "secondary": secondary,
        "use_changed_yao": use_changed,
    }


# ---------------------------------------------------------------------------
# 七、占辞抽取与吉凶推导
# ---------------------------------------------------------------------------
def portents(text):
    """抽取卦爻辞中的占辞，按出现顺序、长词优先、不重叠。"""
    if not text:
        return []
    used = [False] * len(text)
    hits = []
    for token, _level, _weight in PORTENTS:
        start = 0
        while True:
            i = text.find(token, start)
            if i < 0:
                break
            if not any(used[i:i + len(token)]):
                for k in range(i, i + len(token)):
                    used[k] = True
                hits.append((i, token))
            start = i + len(token)
    hits.sort()
    return [t for _i, t in hits]


def portent_level(token):
    """单个占辞对应的吉凶倾向。"""
    for t, level, _w in PORTENTS:
        if t == token:
            return level
    return "平"


def level_shift(base, delta):
    """在七级吉凶上按 delta 档位平移，越界则夹住。"""
    if base not in LEVEL_ORDER:
        return base
    i = LEVEL_ORDER.index(base) + delta
    i = max(0, min(len(LEVEL_ORDER) - 1, i))
    return LEVEL_ORDER[i]


def fortune_from_text(judgment, yao_texts=()):
    """由卦辞（与动爻爻辞）的占辞推导吉凶倾向，作为断卦依据。

    取卦辞占辞的平均权重为基准：>=2.0 吉、>=1.0 小吉、
    >=0 平、>=-1.5 小凶、否则凶。
    """
    words = portents(judgment)
    score = 0.0
    n = 0
    for w in words:
        for t, _lvl, wgt in PORTENTS:
            if t == w:
                score += wgt
                n += 1
                break
    for text in yao_texts:
        for w in portents(text):
            for t, _lvl, wgt in PORTENTS:
                if t == w:
                    score += wgt * 0.5   # 爻辞权减半
                    n += 0.5
                    break
    if n == 0:
        return "平", words
    avg = score / n
    if avg >= 2.4:
        level = "大吉"
    elif avg >= 1.6:
        level = "吉"
    elif avg >= 0.8:
        level = "小吉"
    elif avg >= -0.2:
        level = "平"
    elif avg >= -1.0:
        level = "小凶"
    elif avg >= -2.0:
        level = "凶"
    else:
        level = "大凶"
    return level, words

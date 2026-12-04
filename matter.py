#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""因事断卦：把卦象诸要素译成所问之事的语汇。

《周易》本为卜筮之书，占必有问。同一卦象，问功名与问疾病，所断迥异——
所谓「同卦异断」。本模块依《说卦传》八卦取象，按所问事类给出对应之象，
再以爻位阶段、当位得中、变卦互卦合参，使所断贴题而不泛泛。

用法：
    matter_reading(data)        因事而断的完整文本（所问之事用）
    matter_advice(data)         供「每日建议」页使用的因事建议
    classify(question)          识别事类
无所问之事时（每日一卦）不调用本模块，仍走通用卦义。
"""

import yijing as yj

# 八卦编号（与 daily_divination / yijing 一致）
KUN, ZHEN, KAN, DUI, GEN, LI, XUN, QIAN = 0, 1, 2, 3, 4, 5, 6, 7
TRIGRAM_NAMES = {KUN: "坤", ZHEN: "震", KAN: "坎", DUI: "兑",
                 GEN: "艮", LI: "离", XUN: "巽", QIAN: "乾"}
# 阳卦：乾震坎艮；阴卦：坤巽离兑
YANG_TRIGRAMS = {QIAN, ZHEN, KAN, GEN}


# ---------------------------------------------------------------------------
# 一、事类：八卦取象 + 爻位阶段 + 吉凶断语
# ---------------------------------------------------------------------------
TOPICS = [
    {
        "key": "career",
        "name": "事业功名",
        "focus": "问事业功名，以本卦看己身才具与所处之位，以动爻看事在哪个阶段，以变卦看去处，以互卦看中间人情。",
        "keys": ("工作", "事业", "求职", "面试", "跳槽", "升职", "升迁", "转正", "岗位",
                 "职位", "创业", "公司", "单位", "项目", "合作", "上司", "领导", "老板",
                 "同事", "录用", "入职", "离职", "辞职", "考核", "晋升", "加薪", "调岗",
                 "团队", "下属", "客户", "投标", "业务", "事业运"),
        "trigram": {
            QIAN: "刚健自强，主事在己，宜担当进取",
            KUN: "柔顺承载，得众之力，宜辅佐守成",
            ZHEN: "动而奋起，主变主动，宜开拓新局",
            XUN: "渐进渗透，循次而入，宜由小及大",
            KAN: "险中求进，多有阻滞，宜谨守勿躁",
            LI: "文明显达，以才见用，宜凭本事取",
            GEN: "止而不前，有所阻隔，宜暂守待时",
            DUI: "以言相接，谈说为用，宜交涉而非力取",
        },
        "stage": (
            "初：初入其事，位卑力微，宜藏器待时",
            "二：居内得中，踏实任事，上有所倚",
            "三：进退之际，最易躁进招咎，宜慎",
            "四：近于主位，事权在手，宜守分不越",
            "五：主位当权，事可成，宜正大行之",
            "上：事已至极，宜退不宜进",
        ),
        "verdict": {
            "大吉": "事可大谐，位可得，宜乘势而进",
            "吉": "事可成，宜依法循序，勿求速效",
            "小吉": "小有所得，宜守成勿贪大",
            "平": "成否参半，在己之守与不守",
            "小凶": "多有阻滞，宜退守待时",
            "凶": "事难成，强求反损，宜止",
            "大凶": "势已去，宜及早抽身",
        },
    },
    {
        "key": "wealth",
        "name": "财利求财",
        "focus": "问财利，以本卦看财之源与取之之道，以动爻看得失之时，以变卦看后手。财有正取、有苟得，象各有别。",
        "keys": ("财运", "钱", "投资", "理财", "股票", "基金", "买卖", "生意", "赚", "亏",
                 "收益", "回报", "欠款", "还债", "借款", "贷款", "破财", "回本", "盈利",
                 "分红", "中奖", "开张", "进货", "报价", "成本", "利润", "财"),
        "trigram": {
            QIAN: "大本大利，宜决断，然刚过易折",
            KUN: "田土之利，积少成多，宜稳守长线",
            ZHEN: "动中生财，变动为机，宜快不宜迟",
            XUN: "利市三倍，经营周转，宜以商取利",
            KAN: "财在险中，求之不易，防耗防骗",
            LI: "文书之利，明处得财，宜取之有道",
            GEN: "财为止象，投则被套，宜守勿进",
            DUI: "以言取利，然口舌易破财，宜谨言",
        },
        "stage": (
            "初：财在微末，宜积累不宜贪",
            "二：稳中有得，守成可保",
            "三：躁进则折，最忌加码",
            "四：可进财，然须防人分利",
            "五：财得其正，所获可观",
            "上：财过其分，宜散不宜聚",
        ),
        "verdict": {
            "大吉": "财可得且得之正，宜收不宜再图",
            "吉": "有所获，宜守成勿贪",
            "小吉": "小利可图，勿以大利自期",
            "平": "得失相抵，守则无咎",
            "小凶": "破耗之象，宜节用勿投",
            "凶": "求财反损，宜止",
            "大凶": "财势已去，宜断损止损",
        },
    },
    {
        "key": "love",
        "name": "感情婚恋",
        "focus": "问感情，以本卦看两心之向背，以动爻看情在何阶段，以变卦看缘分去处，以互卦看彼此隐情。",
        "keys": ("感情", "恋爱", "爱情", "婚姻", "结婚", "对象", "男友", "女友", "男朋友",
                 "女朋友", "伴侣", "复合", "表白", "分手", "离婚", "相亲", "喜欢", "追求",
                 "暗恋", "妻子", "丈夫", "缘分", "桃花", "异地恋", "婚", "恋人", "前任"),
        "trigram": {
            QIAN: "刚健主动，一方过强，宜柔以济刚",
            KUN: "柔顺包容，宜静待，不宜急求",
            ZHEN: "情动于衷，起于一时，防躁进",
            XUN: "渐入渐深，然进退不果，宜明言",
            KAN: "情多险阻，心意难通，防猜疑",
            LI: "明丽相附，宜明处相交，忌暧昧",
            GEN: "止而不通，彼此有隔，宜各自安顿",
            DUI: "悦而善言，言语相亲，然易生口舌",
        },
        "stage": (
            "初：情在初萌，宜缓不宜急",
            "二：得中得位，情可渐成",
            "三：进退两难，最忌反复摇摆",
            "四：情动于外，须防旁生枝节",
            "五：正位相当，婚可议",
            "上：情已过盛，宜收不宜纵",
        ),
        "verdict": {
            "大吉": "情投意合，可成可久",
            "吉": "可成，宜以诚相待",
            "小吉": "有情而未尽合，宜缓图",
            "平": "成否在彼此一念，宜明言",
            "小凶": "多有隔阂，强求无益",
            "凶": "难谐，勉强则两伤",
            "大凶": "情势已绝，宜放手",
        },
    },
    {
        "key": "study",
        "name": "学业考试",
        "focus": "问学业，以本卦看根基与才性，以动爻看备考之境，以变卦看临场结果。文明之象最利文试。",
        "keys": ("考试", "考研", "高考", "中考", "考公", "考编", "升学", "证书", "资格证",
                 "论文", "答辩", "学习", "成绩", "录取", "笔试", "复试", "留学", "进修",
                 "毕业", "学位", "备考", "刷题", "报考", "分数线"),
        "trigram": {
            QIAN: "志气刚健，功名在己，宜自强",
            KUN: "厚积而发，宜稳扎根基",
            ZHEN: "奋起直追，宜速攻短板",
            XUN: "循序而入，宜细读渐进",
            KAN: "学有险难，须攻坚勿畏",
            LI: "文明之象，最利文试，以明辨取胜",
            GEN: "止于所知，宜补不足防停步",
            DUI: "口说之才，利口试面试，防浮泛",
        },
        "stage": (
            "初：学在发端，宜立定志向",
            "二：根基得中，宜精进不已",
            "三：学业有阻，忌躁进求速",
            "四：考运在外，宜稳守常课",
            "五：功名可期，宜正途取之",
            "上：所学已成，宜谦以持之",
        ),
        "verdict": {
            "大吉": "名可立，考可中，宜乘势",
            "吉": "可成，宜按程用功",
            "小吉": "有小获，须补不足",
            "平": "中否在临场，宜稳",
            "小凶": "有阻，宜补根基勿躁",
            "凶": "难达，宜改图或再候",
            "大凶": "此路不通，宜另择",
        },
    },
    {
        "key": "health",
        "name": "疾病健康",
        "focus": "问疾病，以本卦看症之所系，以动爻看病势深浅，以变卦看转归。卦不代医，仍须就诊。",
        "keys": ("病", "健康", "身体", "康复", "医院", "医生", "手术", "治疗", "吃药",
                 "不舒服", "发烧", "体检", "症状", "痊愈", "养生", "失眠", "抑郁", "焦虑",
                 "疼", "痛", "医药", "确诊", "复查", "体质"),
        "trigram": {
            QIAN: "阳刚之体，病多在头面与气",
            KUN: "脾胃之属，宜调饮食、忌劳倦",
            ZHEN: "肝木之动，病在惊、在足",
            XUN: "风气之疾，病在股、在气机",
            KAN: "肾水之属，病在耳、在血、畏寒",
            LI: "心火之属，病在目、在热",
            GEN: "止而不通，病在积滞、关节",
            DUI: "肺金之属，病在口、在咳",
        },
        "stage": (
            "初：病在表，宜早治易愈",
            "二：病入于内，宜调养",
            "三：病势反复，最忌拖延",
            "四：症候已显，宜就医勿讳",
            "五：得正治，可愈",
            "上：病至极，宜静养勿劳",
        ),
        "verdict": {
            "大吉": "可愈且速，宜顺治",
            "吉": "可愈，宜从医嘱",
            "小吉": "渐愈，须调养",
            "平": "反复之间，在养与不养",
            "小凶": "缠绵，宜早治勿拖",
            "凶": "病势不轻，宜专治",
            "大凶": "宜急就医，勿再延误",
        },
    },
    {
        "key": "travel",
        "name": "出行迁移",
        "focus": "问出行，以本卦看途之通塞，以动爻看行止之时，以变卦看抵后之境。",
        "keys": ("出行", "出差", "旅游", "旅行", "搬家", "迁居", "移居", "出国", "回国",
                 "签证", "机票", "行程", "远行", "动身", "启程", "搬迁", "飞去", "车票",
                 "高铁", "航班", "路上", "旅途", "移民", "搬到"),
        "trigram": {
            QIAN: "行而健，利远行，宜决行",
            KUN: "行宜缓，宜结伴同行",
            ZHEN: "动而速，宜早行，防惊扰",
            XUN: "风行无阻，利顺途而行",
            KAN: "行有水险，宜慎途防陷",
            LI: "明处可行，宜昼行忌夜",
            GEN: "阻于途，宜止不宜行",
            DUI: "行而有言，途中多口舌，宜和气",
        },
        "stage": (
            "初：行尚未发，宜先备",
            "二：行得其宜，可动",
            "三：途中多阻，防意外",
            "四：已在他乡，宜安定",
            "五：行有大成，利远",
            "上：行过其分，宜返",
        ),
        "verdict": {
            "大吉": "行必利，可决意启程",
            "吉": "可行，宜择时而动",
            "小吉": "可行，途中稍滞无碍",
            "平": "行止皆可，看所向",
            "小凶": "途中有阻，宜缓行",
            "凶": "不宜行，强行多滞",
            "大凶": "勿行，宜改期",
        },
    },
    {
        "key": "dispute",
        "name": "官讼是非",
        "focus": "问官讼是非，以本卦看理之直曲与势之强弱，以动爻看争在何阶，以变卦看终局。讼卦以「止」为上。",
        "keys": ("官司", "诉讼", "起诉", "仲裁", "纠纷", "投诉", "举报", "报警", "律师",
                 "法院", "判决", "争议", "是非", "小人", "陷害", "争执", "矛盾", "冲突",
                 "被起诉", "开庭", "赔偿", "维权", "辩论"),
        "trigram": {
            QIAN: "理直气壮，然刚易招怨",
            KUN: "宜退让，宜和解",
            ZHEN: "争端骤起，宜速决不宜拖",
            XUN: "宜循理渐进，以文书为凭",
            KAN: "险陷之地，讼则多陷，宜避",
            LI: "明辨是非，利见官、利说理",
            GEN: "止讼之象，宜罢争",
            DUI: "口舌之争，多因言起，宜少言",
        },
        "stage": (
            "初：争端初起，宜早解",
            "二：理在己，可守",
            "三：争则受损，宜退",
            "四：已入公门，宜谨言",
            "五：理直得伸，可胜",
            "上：讼极则凶，宜罢",
        ),
        "verdict": {
            "大吉": "可胜且可和，宜以和为贵",
            "吉": "可胜，宜依理而行",
            "小吉": "稍占上风，宜适可而止",
            "平": "胜负未分，宜和",
            "小凶": "纠缠耗损，宜退",
            "凶": "难胜，强争更损",
            "大凶": "宜速和解，勿再缠讼",
        },
    },
    {
        "key": "lost",
        "name": "寻人寻物",
        "focus": "问失物寻人，以本卦上下卦定方位与处所，以动爻看远近，以变卦看能否复得。",
        "keys": ("丢", "找", "寻", "失踪", "失物", "不见了", "找不到", "遗失", "走失",
                 "走丢", "落哪", "忘在", "寻人", "找人", "丢了", "丢失"),
        "trigram": {
            QIAN: "物在高处、尊处，或为长者所持",
            KUN: "物在低处、土中、众杂物之间",
            ZHEN: "在动处、东方，因移动而失",
            XUN: "在木处、高处，或在风动之所",
            KAN: "在暗处、水边，被隐被掩",
            LI: "在明处、火处，或在文书之间",
            GEN: "物止不动，多在原处或门阙",
            DUI: "在口舌之所，或在破损处",
        },
        "stage": (
            "初：失物尚近，可就近寻",
            "二：失在内处，可回得",
            "三：寻而难得，宜换个方向",
            "四：失已移远，难寻",
            "五：可寻得，多在尊长处",
            "上：失已定，不必强求",
        ),
        "verdict": {
            "大吉": "必可得，且无损",
            "吉": "可寻得，宜细心",
            "小吉": "有迹可循，须费力",
            "平": "得否两可，随缘",
            "小凶": "难寻，宜另置",
            "凶": "多已散失，难回",
            "大凶": "无可寻，宜舍",
        },
    },
    {
        "key": "home",
        "name": "家宅安居",
        "focus": "问家宅，以本卦上下卦看宅之形势与所宜方位，以动爻看宜修宜迁，以变卦看久居之吉凶。",
        "keys": ("房子", "买房", "租房", "装修", "家宅", "家人", "父母", "子女", "家里",
                 "居住", "住所", "邻居", "宅", "房产", "户型", "布置", "fengshui", "风水"),
        "trigram": {
            QIAN: "宅基高亢，宜尊长居之",
            KUN: "宅宜平稳厚重，利安土",
            ZHEN: "宅有动象，防震动、忌东方",
            XUN: "通风之宅，利东南",
            KAN: "近水多湿，防漏防陷",
            LI: "明亮之宅，利南向",
            GEN: "近山有阻，宜安门阙",
            DUI: "近泽有缺，防西侧破损",
        },
        "stage": (
            "初：宅之初基，宜固本",
            "二：宅得其安，可居",
            "三：宅有隐患，宜早修补",
            "四：宅在外，宜择地",
            "五：宅得其正，宜居且吉",
            "上：宅极则变，宜迁",
        ),
        "verdict": {
            "大吉": "宅安人和，可长久",
            "吉": "可安，宜早定",
            "小吉": "尚可居，有小瑕",
            "平": "安否在修与不修",
            "小凶": "有隐患，宜修缮",
            "凶": "居之不安，宜改图",
            "大凶": "不宜居，宜迁",
        },
    },
    {
        "key": "general",
        "name": "谋事成败",
        "focus": "泛问某事成否，以本卦看事之势，以动爻看行之机，以变卦看终局。",
        "keys": (),
        "trigram": {
            QIAN: "事在强断，宜主动决之",
            KUN: "事在顺承，宜从众缓图",
            ZHEN: "事有骤动，宜速应",
            XUN: "事在渐入，宜循次而进",
            KAN: "事有险阻，宜审慎勿躁",
            LI: "事在明处，宜公开行之",
            GEN: "事有阻隔，宜暂止",
            DUI: "事在口舌，宜以言相商",
        },
        "stage": (
            "初：事在萌芽，宜潜蓄",
            "二：事得其内，渐可成",
            "三：事在险际，宜慎勿躁",
            "四：事已过半，宜谨守",
            "五：事得其主，可成",
            "上：事已至极，宜收不宜进",
        ),
        "verdict": {
            "大吉": "事必谐，可决行",
            "吉": "可成，宜循理而行",
            "小吉": "小成，勿期于大",
            "平": "成否参半，在守与不守",
            "小凶": "多阻，宜缓图",
            "凶": "难成，宜止",
            "大凶": "势不可为，宜舍",
        },
    },
]

GENERAL = TOPICS[-1]

# 内外之势：内卦为己、为根本，外卦为势、为环境。
# 四序为 (内刚外刚, 内刚外柔, 内柔外刚, 内柔外柔)，语汇按事类定制，避免「事可为」套到问病上。
STANCE = {
    "career": (
        "才具足而时势亦强，进则有力，然刚极易折",
        "才具在己而时势顺承，可主其事",
        "才具未足而时势逼人，宜随不宜主，须借力",
        "才具与时势俱缓，宜渐进蓄力，忌躁动",
    ),
    "wealth": (
        "本钱足而财势亦动，可取，然刚过易折",
        "本钱在己而财势平顺，可稳取",
        "本钱薄而财势急，宜守不宜追",
        "本钱与财势俱缓，宜积不宜投",
    ),
    "love": (
        "两心俱热而各不相下，宜柔以济刚",
        "己意决而对方柔顺，可主之，然勿过强",
        "己意犹豫而对方强势，宜明言，勿一味迁就",
        "两心俱缓，宜静待，强求无益",
    ),
    "study": (
        "根基厚而考运亦至，可期，然骄则易失",
        "根基在己而考运平顺，按程用功可也",
        "根基未固而考题偏难，宜补短，勿畏",
        "根基与考运俱缓，宜稳扎，忌求速成",
    ),
    "health": (
        "体气尚强而病势亦盛，相持之局，宜专治勿轻",
        "体气能任而病势已缓，可调养而愈",
        "体气已弱而病势偏盛，宜静养慎治",
        "体气与病势俱缓，缠绵之候，宜久养勿躁",
    ),
    "travel": (
        "行志坚而路途亦险，可行而须慎",
        "行志在己而路途顺遂，可行",
        "行志未决而路途多阻，宜缓行",
        "行志与路途俱缓，宜待时而动",
    ),
    "dispute": (
        "己理直而对方亦强，硬争两伤，宜和",
        "己理直而对方已屈，可守可和",
        "己理未足而对方势盛，宜退让求和",
        "两造俱缓，宜早和解",
    ),
    "lost": (
        "线索有力而物已移远，可循迹而追",
        "线索在近而物未远去，可寻得",
        "线索渺茫而物已远去，难寻",
        "线索与物俱渺，宜舍",
    ),
    "home": (
        "宅基高而周遭形势亦强，宜居而须防亢",
        "宅基本固而周遭平顺，可安居",
        "宅基未固而周遭逼仄，宜择地",
        "宅基与形势俱缓，宜安土久居",
    ),
    "general": (
        "己力足而外势亦强，进则有力，然刚极易折",
        "己力在握而外势顺承，可主其事",
        "己力不足而外势逼人，宜随不宜主",
        "己力与外势俱缓，宜渐进待时",
    ),
}

# 问时机：需在断语后补「应期」提示
TIMING_WORDS = ("何时", "什么时候", "多久", "几时", "什么时候", "什么时候能",
                "还要等", "多长时间", "哪天", "何日", "什么时候会")

# 应期：以动爻所居之位定远近迟速（初近上远），不臆造具体日期
PACE = (
    "动爻在初，其应最近，旬日之间可见端倪",
    "动爻在二，居内得中，月内可望",
    "动爻在三，已过下卦，其应在一两月之间",
    "动爻在四，出内入外，宜以季候之",
    "动爻在五，居尊待位定，非急可成",
    "动爻在上，为终位，其应最迟，须待事毕",
)


def classify(question):
    """按关键词判定所问事类；无所问返回 None，无法归类返回「谋事成败」。"""
    q = (question or "").strip()
    if not q:
        return None
    best, best_score = None, 0
    for topic in TOPICS:
        score = sum(len(k) for k in topic["keys"] if k in q)
        if score > best_score:
            best, best_score = topic, score
    return best or GENERAL


def is_timing(question):
    q = question or ""
    return any(w in q for w in TIMING_WORDS)


def _short_title(title):
    """缩短断法标题，避免窄框折行：本卦「X」卦辞 → 卦辞。"""
    if "变卦" in title and "卦辞" in title:
        return "卦辞（悔）" if "悔）" in title else "变卦卦辞"
    if "卦辞" in title:
        return "卦辞"
    return title


# ---------------------------------------------------------------------------
# 二、内外合参：以阴阳刚柔判「己之力」与「外之势」
# ---------------------------------------------------------------------------
def outer_inner_judge(lower, upper, topic=None):
    """内卦为己、为根本；外卦为势、为环境。有 topic 时按其语汇说，否则用通语。"""
    inner_yang = lower in YANG_TRIGRAMS
    outer_yang = upper in YANG_TRIGRAMS
    if topic is not None:
        idx = (0 if inner_yang and outer_yang else
               1 if inner_yang else
               2 if outer_yang else 3)
        return STANCE[topic["key"]][idx]
    if inner_yang and outer_yang:
        return "内外俱刚，力足势强，其进有力，然刚极易折"
    if inner_yang and not outer_yang:
        return "己刚外柔，力在己手，外势顺承，事可为"
    if not inner_yang and outer_yang:
        return "己柔外刚，势不在己，宜随不宜主，须借力而行"
    return "内外俱柔，力弱势缓，宜渐进待时，不宜躁动"


def situate_analysis(an):
    """把当位/得中/相应译成事理上的得失。"""
    parts = []
    if an["dangwei"] is True:
        parts.append("名分相合，行其事则顺")
    elif an["dangwei"] is False:
        parts.append("名分未合，行其事须借力")
    else:
        parts.append("居初上无位之地，事在两端")
    parts.append("守中不过，分寸得宜" if an["zhong"] else "未得中道，易过或不及")
    if "敌应" in an["ying"]:
        parts.append("外无应援，须自持")
    else:
        parts.append("外有应援，事可相济")
    return "；".join(parts)


# ---------------------------------------------------------------------------
# 三、断卦正文
# ---------------------------------------------------------------------------
def matter_reading(data, question=None):
    """因事而断：把卦象译成所问之事。无所问之事时返回空串。"""
    import daily_divination as dd

    q = (question if question is not None else data.get("question") or "").strip()
    topic = classify(q)
    if not q or topic is None:
        return ""

    main_no = data["main_no"]
    lines, moving = data["lines"], data["moving"]
    body = yj.body_reading(lines)
    lower, upper = body["lower"], body["upper"]
    duan = dd.duan_info(data)
    level = dd.fortune_of(main_no)
    tri = topic["trigram"]

    out = [f"【所问】{q}", f"【事类】{topic['name']}"]
    out.append(f"　{topic['focus']}")

    # 一、卦象直应
    l_name, u_name = TRIGRAM_NAMES[lower], TRIGRAM_NAMES[upper]
    if lower == upper:
        out.append(
            f"【卦象直应】内外皆{l_name}（{yj.TRIGRAM_VIRTUE[lower]}）——{tri[lower]}。"
        )
    else:
        out.append(
            f"【卦象直应】内卦{l_name}（{yj.TRIGRAM_VIRTUE[lower]}）——{tri[lower]}；"
            f"外卦{u_name}（{yj.TRIGRAM_VIRTUE[upper]}）——{tri[upper]}。"
        )
    out.append(f"　{outer_inner_judge(lower, upper, topic)}。")

    # 二、动爻所指（所落阶段 + 爻象得失），依变占法七种取用分别说明
    pi = duan["decision"]["primary"]
    dec = duan["decision"]
    n_move = dec["count"]
    if pi is not None and not dec["use_changed_yao"]:
        an = yj.line_analysis(pi, lines[pi] == 1, lines)
        out.append(f"【所处阶段】{topic['stage'][pi]}")
        out.append(f"【动爻所指】{_short_title(duan['primary_title'])} —— {duan['primary_text']}")
        out.append(f"　爻象：{situate_analysis(an)}")
    elif pi is not None and dec["use_changed_yao"] and data.get("changed_no"):
        c_lines = data["changed_lines"]
        an = yj.line_analysis(pi, c_lines[pi] == 1, c_lines)
        out.append(f"【所处阶段】{topic['stage'][pi]}（动多静少，取变卦之静爻）")
        out.append(f"【动爻所指】{_short_title(duan['primary_title'])} —— {duan['primary_text']}")
        out.append(f"　爻象：{situate_analysis(an)}")
    elif n_move == 0:
        out.append("【动爻所指】六爻皆静，事体未动，专以本卦卦体与卦辞为断")
    elif n_move == 3:
        out.append("【动爻所指】三爻俱动，纷而不专，不取爻辞；本卦为贞（己之守），"
                   "变卦为悔（事之趋），贞悔相参")
    elif n_move == 6:
        if duan["primary_title"]:
            out.append(f"【动爻所指】{_short_title(duan['primary_title'])} —— {duan['primary_text']}")
        out.append("　六爻尽变，全体更张，旧局已终，当以变卦为归")
    else:
        out.append(f"【动爻所指】{duan['primary_title'] or '本卦卦辞'} —— {duan['primary_text']}")

    for title, text in duan["extra"]:
        out.append(f"【兼参】{title} —— {text}")

    # 三、后势：变卦
    changed_no = data.get("changed_no")
    shift = ""
    later_level = ""
    if changed_no:
        cb = yj.body_reading(data["changed_lines"])
        cname = dd.HEXAGRAMS[changed_no - 1][2]
        later_level = _fortune_of_no(dd, changed_no)
        shift = _fortune_shift(level, later_level)
        out.append(
            f"【后势 · {cname}】外卦{TRIGRAM_NAMES[cb['upper']]}——{tri[cb['upper']]}；"
            f"内卦{TRIGRAM_NAMES[cb['lower']]}——{tri[cb['lower']]}。"
        )
        out.append(f"　较之本卦，后势{shift}。")
    else:
        out.append("【后势】六爻不动，事无转折，先势如何，后势亦然。")

    # 四、内情：互卦
    m_no = data["mutual_no"]
    mb = yj.body_reading(data["mutual_lines"])
    m_name = dd.HEXAGRAMS[m_no - 1][2]
    out.append(
        f"【内情 · {m_name}】外卦{TRIGRAM_NAMES[mb['upper']]}——{tri[mb['upper']]}；"
        f"内卦{TRIGRAM_NAMES[mb['lower']]}——{tri[mb['lower']]}。"
    )

    # 五、断语
    verdict = f"【断语】{level} —— {topic['verdict'][level]}"
    if later_level and later_level != level:
        verdict += f"（终局看变卦为「{later_level}」，较本卦{shift}）"
    out.append(verdict)
    if is_timing(q):
        if pi is not None:
            hint = PACE[pi]
        elif n_move == 0:
            hint = "卦静无动，其应不促，成在守常"
        else:
            hint = "群爻纷动，其候在变卦，宜待其定"
        out.append(f"　应期：{hint}。")
    out.append("　卦为象，事在人为；此断只就卦象言，仍须以实情参之。")
    return "\n".join(out)


def _fortune_of_no(dd, no):
    try:
        return dd.fortune_of(no)
    except Exception:  # noqa: BLE001 - 后势比较失败不影响主体
        return "平"


def _fortune_shift(base, later):
    """比较本卦与变卦的吉凶等级，描述趋势落点（不只看差值，还看落在哪一档）。"""
    order = yj.LEVEL_ORDER
    if base not in order or later not in order:
        return "另有转折"
    d = order.index(later) - order.index(base)
    if later in ("大吉", "吉"):
        return "事有起色，宜乘机" if d > 0 else "仍在吉中，守之可也"
    if later == "小吉":
        return "渐入佳境" if d >= 0 else "由吉转缓，不宜再进"
    if later == "平":
        return "渐趋平顺" if d > 0 else "归于平，成败参半"
    if later in ("小凶", "凶"):
        return "转凶，宜及早收手" if d < 0 else "略有阻滞，宜慎"
    return "转大凶，宜止"


def matter_advice(data, question=None, tail=True):
    """供「每日建议」页使用的因事建议（分段短句）。tail=False 时省略结尾提醒。"""
    import daily_divination as dd

    q = (question if question is not None else data.get("question") or "").strip()
    topic = classify(q)
    if not q or topic is None:
        return ""

    body = yj.body_reading(data["lines"])
    duan = dd.duan_info(data)
    level = dd.fortune_of(data["main_no"])
    tri = topic["trigram"]
    pi = duan["decision"]["primary"]

    parts = [f"【所问 · {topic['name']}】{q}"]
    if body["lower"] == body["upper"]:
        cp = f"内外皆{TRIGRAM_NAMES[body['lower']]}——{tri[body['lower']]}"
    else:
        cp = (f"内{TRIGRAM_NAMES[body['lower']]}——{tri[body['lower']]}；"
              f"外{TRIGRAM_NAMES[body['upper']]}——{tri[body['upper']]}")
    parts.append(f"【就事言象】{cp}")
    if duan["primary_title"]:
        parts.append(f"【主断 · {_short_title(duan['primary_title'])}】{duan['primary_text']}")
    if pi is not None:
        parts.append(f"【所处】{topic['stage'][pi]}")
    parts.append(f"【断语】{topic['verdict'][level]}")
    if data.get("changed_no"):
        cno = data["changed_no"]
        out_c = _fortune_shift(level, _fortune_of_no(dd, cno))
        cb = yj.body_reading(data["changed_lines"])
        cname = dd.HEXAGRAMS[cno - 1][2]
        parts.append(f"【后势 · {cname}】{tri[cb['upper']]}；{out_c}")
    if tail:
        parts.append("【提醒】卦象为古人之象，仅供参详；决策仍须结合现实，诸事自持。")
    return "\n".join(parts)

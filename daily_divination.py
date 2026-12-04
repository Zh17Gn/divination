#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
每日算卦 —— 易经六爻铜钱起卦

用三枚铜钱抛掷六次，自下而上得出六爻，生成本卦、变卦、互卦，
并附上卦辞与动爻爻辞。

铜钱规则（本脚本采用的传统规则）：
    字面（有字）为阴，记 2；背面（无字/国徽）为阳，记 3。
    三背 = 9 老阳（阳动，○）  二背一字 = 8 少阴（阴静）
    一背二字 = 7 少阳（阳静）  三字 = 6 老阴（阴动，×）

用法：
    python daily_divination.py                 # 起一卦
    python daily_divination.py "今日求职如何"   # 带着问题起卦
    python daily_divination.py --seed 42        # 固定随机种子（便于复现/测试）
    python daily_divination.py --history        # 查看历史记录
"""

import argparse
import random
import sys
from datetime import datetime
from pathlib import Path

import yijing as yj

# 打包成 exe 后，__file__ 指向临时解压目录；数据应放在 exe 所在目录
if getattr(sys, "frozen", False):
    APP_DIR = Path(sys.executable).resolve().parent
else:
    APP_DIR = Path(__file__).resolve().parent

# ----------------------------------------------------------------------------
# 八卦：键为三爻数值（初爻=1, 中爻=2, 上爻=4）
# ----------------------------------------------------------------------------
TRIGRAMS = {
    0: ("坤", "☷", "地"),
    1: ("震", "☳", "雷"),
    2: ("坎", "☵", "水"),
    3: ("兑", "☱", "泽"),
    4: ("艮", "☶", "山"),
    5: ("离", "☲", "火"),
    6: ("巽", "☴", "风"),
    7: ("乾", "☰", "天"),
}

# ----------------------------------------------------------------------------
# 六十四卦（文王卦序）
# 每项: (上卦, 下卦, 卦名, 卦辞, [初爻..上爻爻辞])
# 爻辞只存正文，爻题（初九/六二…）按阴阳自动生成
# ----------------------------------------------------------------------------
HEXAGRAMS = [
    (7, 7, "乾为天", "元亨利贞。", [
        "潜龙勿用。", "见龙在田，利见大人。", "君子终日乾乾，夕惕若厉，无咎。",
        "或跃在渊，无咎。", "飞龙在天，利见大人。", "亢龙有悔。"]),
    (0, 0, "坤为地", "元亨，利牝马之贞。君子有攸往，先迷后得主，利。西南得朋，东北丧朋。安贞，吉。", [
        "履霜，坚冰至。", "直方大，不习无不利。", "含章可贞，或从王事，无成有终。",
        "括囊，无咎无誉。", "黄裳，元吉。", "龙战于野，其血玄黄。"]),
    (2, 1, "水雷屯", "元亨利贞，勿用有攸往，利建侯。", [
        "磐桓，利居贞，利建侯。", "屯如邅如，乘马班如。匪寇婚媾，女子贞不字，十年乃字。",
        "即鹿无虞，惟入于林中，君子几，不如舍，往吝。", "乘马班如，求婚媾，往吉，无不利。",
        "屯其膏，小贞吉，大贞凶。", "乘马班如，泣血涟如。"]),
    (4, 2, "山水蒙", "亨。匪我求童蒙，童蒙求我。初筮告，再三渎，渎则不告。利贞。", [
        "发蒙，利用刑人，用说桎梏，以往吝。", "包蒙，吉。纳妇，吉。子克家。",
        "勿用取女，见金夫，不有躬，无攸利。", "困蒙，吝。", "童蒙，吉。",
        "击蒙，不利为寇，利御寇。"]),
    (2, 7, "水天需", "有孚，光亨，贞吉。利涉大川。", [
        "需于郊，利用恒，无咎。", "需于沙，小有言，终吉。", "需于泥，致寇至。",
        "需于血，出自穴。", "需于酒食，贞吉。", "入于穴，有不速之客三人来，敬之终吉。"]),
    (7, 2, "天水讼", "有孚窒惕，中吉，终凶。利见大人，不利涉大川。", [
        "不永所事，小有言，终吉。", "不克讼，归而逋，其邑人三百户，无眚。",
        "食旧德，贞厉，终吉。或从王事，无成。", "不克讼，复自命，渝安贞，吉。",
        "讼，元吉。", "或锡之鞶带，终朝三褫之。"]),
    (0, 2, "地水师", "贞，丈人吉，无咎。", [
        "师出以律，否臧凶。", "在师中，吉，无咎，王三锡命。", "师或舆尸，凶。",
        "师左次，无咎。", "田有禽，利执言，无咎。长子帅师，弟子舆尸，贞凶。",
        "大君有命，开国承家，小人勿用。"]),
    (2, 0, "水地比", "吉。原筮元永贞，无咎。不宁方来，后夫凶。", [
        "有孚比之，无咎。有孚盈缶，终来有他吉。", "比之自内，贞吉。", "比之匪人。",
        "外比之，贞吉。", "显比，王用三驱，失前禽，邑人不诫，吉。", "比之无首，凶。"]),
    (6, 7, "风天小畜", "亨。密云不雨，自我西郊。", [
        "复自道，何其咎，吉。", "牵复，吉。", "舆说辐，夫妻反目。",
        "有孚，血去惕出，无咎。", "有孚挛如，富以其邻。",
        "既雨既处，尚德载，妇贞厉。月几望，君子征凶。"]),
    (7, 3, "天泽履", "履虎尾，不咥人，亨。", [
        "素履，往无咎。", "履道坦坦，幽人贞吉。", "眇能视，跛能履，履虎尾，咥人，凶。武人为于大君。",
        "履虎尾，愬愬，终吉。", "夬履，贞厉。", "视履考祥，其旋元吉。"]),
    (0, 7, "地天泰", "小往大来，吉亨。", [
        "拔茅茹，以其汇，征吉。", "包荒，用冯河，不遐遗，朋亡，得尚于中行。",
        "无平不陂，无往不复，艰贞无咎。勿恤其孚，于食有福。",
        "翩翩，不富以其邻，不戒以孚。", "帝乙归妹，以祉元吉。",
        "城复于隍，勿用师，自邑告命，贞吝。"]),
    (7, 0, "天地否", "否之匪人，不利君子贞，大往小来。", [
        "拔茅茹，以其汇，贞吉，亨。", "包承，小人吉，大人否亨。", "包羞。",
        "有命无咎，畴离祉。", "休否，大人吉。其亡其亡，系于苞桑。", "倾否，先否后喜。"]),
    (7, 5, "天火同人", "同人于野，亨。利涉大川，利君子贞。", [
        "同人于门，无咎。", "同人于宗，吝。", "伏戎于莽，升其高陵，三岁不兴。",
        "乘其墉，弗克攻，吉。", "同人，先号啕而后笑。大师克相遇。", "同人于郊，无悔。"]),
    (5, 7, "火天大有", "元亨。", [
        "无交害，匪咎，艰则无咎。", "大车以载，有攸往，无咎。", "公用亨于天子，小人弗克。",
        "匪其彭，无咎。", "厥孚交如，威如，吉。", "自天佑之，吉无不利。"]),
    (0, 4, "地山谦", "亨，君子有终。", [
        "谦谦君子，用涉大川，吉。", "鸣谦，贞吉。", "劳谦，君子有终，吉。",
        "无不利，撝谦。", "不富以其邻，利用侵伐，无不利。", "鸣谦，利用行师，征邑国。"]),
    (1, 0, "雷地豫", "利建侯行师。", [
        "鸣豫，凶。", "介于石，不终日，贞吉。", "盱豫，悔。迟有悔。",
        "由豫，大有得。勿疑，朋盍簪。", "贞疾，恒不死。", "冥豫，成有渝，无咎。"]),
    (3, 1, "泽雷随", "元亨利贞，无咎。", [
        "官有渝，贞吉。出门交有功。", "系小子，失丈夫。", "系丈夫，失小子。随有求得，利居贞。",
        "随有获，贞凶。有孚在道，以明，何咎。", "孚于嘉，吉。",
        "拘系之，乃从维之，王用亨于西山。"]),
    (4, 6, "山风蛊", "元亨，利涉大川。先甲三日，后甲三日。", [
        "干父之蛊，有子，考无咎，厉终吉。", "干母之蛊，不可贞。", "干父之蛊，小有悔，无大咎。",
        "裕父之蛊，往见吝。", "干父之蛊，用誉。", "不事王侯，高尚其事。"]),
    (0, 3, "地泽临", "元亨利贞，至于八月有凶。", [
        "咸临，贞吉。", "咸临，吉无不利。", "甘临，无攸利。既忧之，无咎。",
        "至临，无咎。", "知临，大君之宜，吉。", "敦临，吉无咎。"]),
    (6, 0, "风地观", "盥而不荐，有孚颙若。", [
        "童观，小人无咎，君子吝。", "窥观，利女贞。", "观我生，进退。",
        "观国之光，利用宾于王。", "观我生，君子无咎。", "观其生，君子无咎。"]),
    (5, 1, "火雷噬嗑", "亨。利用狱。", [
        "屦校灭趾，无咎。", "噬肤灭鼻，无咎。", "噬腊肉，遇毒；小吝，无咎。",
        "噬乾胏，得金矢，利艰贞，吉。", "噬乾肉，得黄金，贞厉，无咎。", "何校灭耳，凶。"]),
    (4, 5, "山火贲", "亨。小利有攸往。", [
        "贲其趾，舍车而徒。", "贲其须。", "贲如濡如，永贞吉。",
        "贲如皤如，白马翰如，匪寇婚媾。", "贲于丘园，束帛戋戋，吝，终吉。", "白贲，无咎。"]),
    (4, 0, "山地剥", "不利有攸往。", [
        "剥床以足，蔑贞凶。", "剥床以辨，蔑贞凶。", "剥之，无咎。",
        "剥床以肤，凶。", "贯鱼，以宫人宠，无不利。", "硕果不食，君子得舆，小人剥庐。"]),
    (0, 1, "地雷复", "亨。出入无疾，朋来无咎。反复其道，七日来复，利有攸往。", [
        "不远复，无祗悔，元吉。", "休复，吉。", "频复，厉无咎。",
        "中行独复。", "敦复，无悔。",
        "迷复，凶，有灾眚。用行师，终有大败，以其国君凶，至于十年不克征。"]),
    (7, 1, "天雷无妄", "元亨利贞。其匪正有眚，不利有攸往。", [
        "无妄，往吉。", "不耕获，不菑畬，则利有攸往。", "无妄之灾，或系之牛，行人之得，邑人之灾。",
        "可贞，无咎。", "无妄之疾，勿药有喜。", "无妄，行有眚，无攸利。"]),
    (4, 7, "山天大畜", "利贞，不家食吉，利涉大川。", [
        "有厉，利已。", "舆说輹。", "良马逐，利艰贞。曰闲舆卫，利有攸往。",
        "童牛之牿，元吉。", "豮豕之牙，吉。", "何天之衢，亨。"]),
    (4, 1, "山雷颐", "贞吉。观颐，自求口实。", [
        "舍尔灵龟，观我朵颐，凶。", "颠颐，拂经，于丘颐，征凶。", "拂颐，贞凶，十年勿用，无攸利。",
        "颠颐，吉。虎视眈眈，其欲逐逐，无咎。", "拂经，居贞吉，不可涉大川。",
        "由颐，厉吉，利涉大川。"]),
    (3, 6, "泽风大过", "栋桡，利有攸往，亨。", [
        "藉用白茅，无咎。", "枯杨生稊，老夫得其女妻，无不利。", "栋桡，凶。",
        "栋隆，吉；有它吝。", "枯杨生华，老妇得其士夫，无咎无誉。", "过涉灭顶，凶，无咎。"]),
    (2, 2, "坎为水", "习坎，有孚，维心亨，行有尚。", [
        "习坎，入于坎窞，凶。", "坎有险，求小得。", "来之坎坎，险且枕，入于坎窞，勿用。",
        "樽酒簋贰，用缶，纳约自牖，终无咎。", "坎不盈，祗既平，无咎。",
        "系用徽纆，寘于丛棘，三岁不得，凶。"]),
    (5, 5, "离为火", "利贞，亨。畜牝牛，吉。", [
        "履错然，敬之，无咎。", "黄离，元吉。", "日昃之离，不鼓缶而歌，则大耋之嗟，凶。",
        "突如，其来如，焚如，死如，弃如。", "出涕沱若，戚嗟若，吉。",
        "王用出征，有嘉折首，获匪其丑，无咎。"]),
    (3, 4, "泽山咸", "亨，利贞，取女吉。", [
        "咸其拇。", "咸其腓，凶，居吉。", "咸其股，执其随，往吝。",
        "贞吉悔亡，憧憧往来，朋从尔思。", "咸其脢，无悔。", "咸其辅颊舌。"]),
    (1, 6, "雷风恒", "亨，无咎，利贞，利有攸往。", [
        "浚恒，贞凶，无攸利。", "悔亡。", "不恒其德，或承之羞，贞吝。",
        "田无禽。", "恒其德，贞，妇人吉，夫子凶。", "振恒，凶。"]),
    (7, 4, "天山遁", "亨，小利贞。", [
        "遁尾，厉，勿用有攸往。", "执之用黄牛之革，莫之胜说。", "系遁，有疾厉，畜臣妾吉。",
        "好遁，君子吉，小人否。", "嘉遁，贞吉。", "肥遁，无不利。"]),
    (1, 7, "雷天大壮", "利贞。", [
        "壮于趾，征凶，有孚。", "贞吉。", "小人用壮，君子用罔，贞厉。羝羊触藩，羸其角。",
        "贞吉悔亡，藩决不羸，壮于大舆之輹。", "丧羊于易，无悔。",
        "羝羊触藩，不能退，不能遂，无攸利，艰则吉。"]),
    (5, 0, "火地晋", "康侯用锡马蕃庶，昼日三接。", [
        "晋如摧如，贞吉。罔孚，裕无咎。", "晋如愁如，贞吉。受兹介福，于其王母。", "众允，悔亡。",
        "晋如鼫鼠，贞厉。", "悔亡，失得勿恤，往吉，无不利。",
        "晋其角，维用伐邑，厉吉，无咎，贞吝。"]),
    (0, 5, "地火明夷", "利艰贞。", [
        "明夷于飞，垂其翼。君子于行，三日不食。有攸往，主人有言。",
        "明夷，夷于左股，用拯马壮，吉。", "明夷于南狩，得其大首，不可疾贞。",
        "入于左腹，获明夷之心，出于门庭。", "箕子之明夷，利贞。", "不明晦，初登于天，后入于地。"]),
    (6, 5, "风火家人", "利女贞。", [
        "闲有家，悔亡。", "无攸遂，在中馈，贞吉。", "家人嗃嗃，悔厉吉；妇子嘻嘻，终吝。",
        "富家，大吉。", "王假有家，勿恤，吉。", "有孚威如，终吉。"]),
    (5, 3, "火泽睽", "小事吉。", [
        "悔亡。丧马勿逐，自复。见恶人，无咎。", "遇主于巷，无咎。",
        "见舆曳，其牛掣，其人天且劓，无初有终。", "睽孤，遇元夫，交孚，厉无咎。",
        "悔亡，厥宗噬肤，往何咎。",
        "睽孤，见豕负涂，载鬼一车，先张之弧，后说之弧，匪寇婚媾，往遇雨则吉。"]),
    (2, 4, "水山蹇", "利西南，不利东北。利见大人，贞吉。", [
        "往蹇，来誉。", "王臣蹇蹇，匪躬之故。", "往蹇，来反。", "往蹇，来连。",
        "大蹇，朋来。", "往蹇，来硕，吉，利见大人。"]),
    (1, 2, "雷水解", "利西南，无所往，其来复吉。有攸往，夙吉。", [
        "无咎。", "田获三狐，得黄矢，贞吉。", "负且乘，致寇至，贞吝。",
        "解而拇，朋至斯孚。", "君子维有解，吉，有孚于小人。",
        "公用射隼于高墉之上，获之，无不利。"]),
    (4, 3, "山泽损", "有孚，元吉，无咎，可贞，利有攸往。曷之用？二簋可用享。", [
        "已事遄往，无咎，酌损之。", "利贞，征凶，弗损益之。", "三人行，则损一人；一人行，则得其友。",
        "损其疾，使遄有喜，无咎。", "或益之十朋之龟，弗克违，元吉。",
        "弗损益之，无咎，贞吉，利有攸往，得臣无家。"]),
    (6, 1, "风雷益", "利有攸往，利涉大川。", [
        "利用为大作，元吉，无咎。", "或益之十朋之龟，弗克违，永贞吉。王用享于帝，吉。",
        "益之用凶事，无咎。有孚中行，告公用圭。", "中行，告公从，利用为依迁国。",
        "有孚惠心，勿问元吉。有孚惠我德。", "莫益之，或击之，立心勿恒，凶。"]),
    (3, 7, "泽天夬", "扬于王庭，孚号有厉。告自邑，不利即戎，利有攸往。", [
        "壮于前趾，往不胜，为吝。", "惕号，莫夜有戎，勿恤。",
        "壮于頄，有凶。君子夬夬，独行遇雨，若濡有愠，无咎。",
        "臀无肤，其行次且。牵羊悔亡，闻言不信。", "苋陆夬夬，中行无咎。", "无号，终有凶。"]),
    (7, 6, "天风姤", "女壮，勿用取女。", [
        "系于金柅，贞吉。有攸往，见凶，羸豕孚蹢躅。", "包有鱼，无咎，不利宾。",
        "臀无肤，其行次且，厉，无大咎。", "包无鱼，起凶。", "以杞包瓜，含章，有陨自天。",
        "姤其角，吝，无咎。"]),
    (3, 0, "泽地萃", "亨。王假有庙，利见大人，亨，利贞。用大牲吉，利有攸往。", [
        "有孚不终，乃乱乃萃，若号，一握为笑，勿恤，往无咎。", "引吉，无咎，孚乃利用禴。",
        "萃如嗟如，无攸利，往无咎，小吝。", "大吉，无咎。", "萃有位，无咎。匪孚，元永贞，悔亡。",
        "赍咨涕洟，无咎。"]),
    (0, 6, "地风升", "元亨，用见大人，勿恤，南征吉。", [
        "允升，大吉。", "孚乃利用禴，无咎。", "升虚邑。", "王用亨于岐山，吉，无咎。",
        "贞吉，升阶。", "冥升，利于不息之贞。"]),
    (3, 2, "泽水困", "亨，贞，大人吉，无咎。有言不信。", [
        "臀困于株木，入于幽谷，三岁不觌。", "困于酒食，朱绂方来，利用享祀。征凶，无咎。",
        "困于石，据于蒺藜，入于其宫，不见其妻，凶。", "来徐徐，困于金车，吝，有终。",
        "劓刖，困于赤绂，乃徐有说，利用祭祀。", "困于葛藟，于臲卼，曰动悔有悔，征吉。"]),
    (2, 6, "水风井", "改邑不改井，无丧无得，往来井井。汔至亦未繘井，羸其瓶，凶。", [
        "井泥不食，旧井无禽。", "井谷射鲋，瓮敝漏。", "井渫不食，为我心恻，可用汲，王明，并受其福。",
        "井甃，无咎。", "井冽，寒泉食。", "井收勿幕，有孚元吉。"]),
    (3, 5, "泽火革", "元亨利贞，悔亡。", [
        "巩用黄牛之革。", "巳日乃革之，征吉，无咎。", "征凶，贞厉。革言三就，有孚。",
        "悔亡，有孚改命，吉。", "大人虎变，未占有孚。", "君子豹变，小人革面，征凶，居贞吉。"]),
    (5, 6, "火风鼎", "元吉，亨。", [
        "鼎颠趾，利出否，得妾以其子，无咎。", "鼎有实，我仇有疾，不我能即，吉。",
        "鼎耳革，其行塞，雉膏不食，方雨亏悔，终吉。", "鼎折足，覆公餗，其形渥，凶。",
        "鼎黄耳金铉，利贞。", "鼎玉铉，大吉，无不利。"]),
    (1, 1, "震为雷", "亨。震来虩虩，笑言哑哑。震惊百里，不丧匕鬯。", [
        "震来虩虩，后笑言哑哑，吉。", "震来厉，亿丧贝，跻于九陵，勿逐，七日得。",
        "震苏苏，震行无眚。", "震遂泥。", "震往来厉，亿无丧，有事。",
        "震索索，视矍矍，征凶。震不于其躬，于其邻，无咎。婚媾有言。"]),
    (4, 4, "艮为山", "艮其背，不获其身，行其庭，不见其人，无咎。", [
        "艮其趾，无咎，利永贞。", "艮其腓，不拯其随，其心不快。", "艮其限，列其夤，厉薰心。",
        "艮其身，无咎。", "艮其辅，言有序，悔亡。", "敦艮，吉。"]),
    (6, 4, "风山渐", "女归吉，利贞。", [
        "鸿渐于干，小子厉，有言，无咎。", "鸿渐于磐，饮食衎衎，吉。",
        "鸿渐于陆，夫征不复，妇孕不育，凶；利御寇。", "鸿渐于木，或得其桷，无咎。",
        "鸿渐于陵，妇三岁不孕，终莫之胜，吉。", "鸿渐于陆，其羽可用为仪，吉。"]),
    (1, 3, "雷泽归妹", "征凶，无攸利。", [
        "归妹以娣，跛能履，征吉。", "眇能视，利幽人之贞。", "归妹以须，反归以娣。",
        "归妹愆期，迟归有时。", "帝乙归妹，其君之袂，不如其娣之袂良。月几望，吉。",
        "女承筐无实，士刲羊无血，无攸利。"]),
    (1, 5, "雷火丰", "亨。王假之，勿忧，宜日中。", [
        "遇其配主，虽旬无咎，往有尚。", "丰其蔀，日中见斗，往得疑疾，有孚发若，吉。",
        "丰其沛，日中见沫，折其右肱，无咎。", "丰其蔀，日中见斗，遇其夷主，吉。",
        "来章，有庆誉，吉。", "丰其屋，蔀其家，窥其户，阒其无人，三岁不觌，凶。"]),
    (5, 4, "火山旅", "小亨，旅贞吉。", [
        "旅琐琐，斯其所取灾。", "旅即次，怀其资，得童仆贞。", "旅焚其次，丧其童仆，贞厉。",
        "旅于处，得其资斧，我心不快。", "射雉，一矢亡，终以誉命。",
        "鸟焚其巢，旅人先笑后号啕。丧牛于易，凶。"]),
    (6, 6, "巽为风", "小亨，利有攸往，利见大人。", [
        "进退，利武人之贞。", "巽在床下，用史巫纷若，吉，无咎。", "频巽，吝。",
        "悔亡，田获三品。", "贞吉悔亡，无不利。无初有终，先庚三日，后庚三日，吉。",
        "巽在床下，丧其资斧，贞凶。"]),
    (3, 3, "兑为泽", "亨，利贞。", [
        "和兑，吉。", "孚兑，吉，悔亡。", "来兑，凶。", "商兑未宁，介疾有喜。",
        "孚于剥，有厉。", "引兑。"]),
    (6, 2, "风水涣", "亨。王假有庙，利涉大川，利贞。", [
        "用拯马壮，吉。", "涣奔其机，悔亡。", "涣其躬，无悔。",
        "涣其群，元吉。涣有丘，匪夷所思。", "涣汗其大号，涣王居，无咎。", "涣其血，去逖出，无咎。"]),
    (2, 3, "水泽节", "亨。苦节不可贞。", [
        "不出户庭，无咎。", "不出门庭，凶。", "不节若，则嗟若，无咎。",
        "安节，亨。", "甘节，吉，往有尚。", "苦节，贞凶，悔亡。"]),
    (6, 3, "风泽中孚", "豚鱼吉，利涉大川，利贞。", [
        "虞吉，有他不燕。", "鸣鹤在阴，其子和之。我有好爵，吾与尔靡之。",
        "得敌，或鼓或罢，或泣或歌。", "月几望，马匹亡，无咎。", "有孚挛如，无咎。", "翰音登于天，贞凶。"]),
    (1, 4, "雷山小过", "亨，利贞，可小事，不可大事。飞鸟遗之音，不宜上宜下，大吉。", [
        "飞鸟以凶。", "过其祖，遇其妣；不及其君，遇其臣，无咎。", "弗过防之，从或戕之，凶。",
        "无咎，弗过遇之。往厉必戒，勿用永贞。", "密云不雨，自我西郊，公弋取彼在穴。",
        "弗遇过之，飞鸟离之，凶，是谓灾眚。"]),
    (2, 5, "水火既济", "亨小，利贞，初吉终乱。", [
        "曳其轮，濡其尾，无咎。", "妇丧其茀，勿逐，七日得。", "高宗伐鬼方，三年克之，小人勿用。",
        "繻有衣袽，终日戒。", "东邻杀牛，不如西邻之禴祭，实受其福。", "濡其首，厉。"]),
    (5, 2, "火水未济", "亨。小狐汔济，濡其尾，无攸利。", [
        "濡其尾，吝。", "曳其轮，贞吉。", "未济，征凶，利涉大川。",
        "贞吉，悔亡，震用伐鬼方，三年有赏于大国。", "贞吉，无悔，君子之光，有孚，吉。",
        "有孚于饮酒，无咎。濡其首，有孚失是。"]),
]

# 卦序查找：(下卦 + 8 × 上卦) -> 序号(1..64)
HEX_LOOKUP = {lower + 8 * upper: i + 1 for i, (upper, lower, *_rest) in enumerate(HEXAGRAMS)}

LINE_NAMES_YANG = ["初九", "九二", "九三", "九四", "九五", "上九"]
LINE_NAMES_YIN = ["初六", "六二", "六三", "六四", "六五", "上六"]

# 老阳/少阳/少阴/老阴 -> (阴阳, 是否动爻, 显示符号, 说明)
LINE_INFO = {
    9: (1, True, "○", "老阳（阳动）"),
    8: (0, False, "▅▅ ▅▅", "少阴（阴静）"),
    7: (1, False, "▅▅▅▅▅", "少阳（阳静）"),
    6: (0, True, "×", "老阴（阴动）"),
}

# 六十四卦每日建议（文王卦序，与 HEXAGRAMS 一一对应）
ADVICE = [
    "自强不息，宜主动出击，但忌锋芒太露。",
    "厚德载物，宜顺势而为，静守待时。",
    "初创艰难，宜扎根奠基，勿急扩张。",
    "蒙昧待启，宜虚心求教，破除疑惑。",
    "时机未到，宜蓄力等待，不可冒进。",
    "争端宜和解，强争终凶。",
    "需纪律与规则，宜有序推进。",
    "宜亲比合作，择善而从。",
    "力量尚小，宜积累，密云未雨。",
    "如履虎尾，宜谨慎守礼。",
    "通泰顺遂，宜把握良机推进。",
    "闭塞不通，宜收敛自保。",
    "宜与人同心，广结善缘。",
    "盛大富有，宜谦以持盈。",
    "谦逊有益，宜低调务事。",
    "安逸易生懈怠，宜乐而有节。",
    "宜随顺时势，择善而从。",
    "积弊待整，宜拨乱反正。",
    "临近上升，宜积极但防盛极。",
    "宜观察反省，以静观动。",
    "有阻碍需决断，宜依法行事。",
    "修饰之美，宜重内涵而非表面。",
    "剥落衰退，宜守固本源。",
    "一阳来复，宜重新开始。",
    "宜守正，勿存妄念。",
    "厚积薄发，宜蓄养实力。",
    "宜慎言慎食，养身养德。",
    "负担过重，宜减负或寻求支撑。",
    "险境重重，宜坚定信心，步步为营。",
    "附丽光明，宜守正依附。",
    "感应相通，宜真诚待人。",
    "持之以恒，宜守常道。",
    "宜退避守身，勿恋栈。",
    "势盛，宜守正勿妄动。",
    "上升进益，宜顺势而为。",
    "光明受损，宜内明外柔，守晦。",
    "宜正家道，内部治理为先。",
    "分歧之时，宜求同存异。",
    "行路艰难，宜止而反求诸己。",
    "困局将解，宜把握时机化解。",
    "宜减损私欲，舍小得大。",
    "宜损上益下，积极施为。",
    "决断之时，宜果决但戒骄。",
    "意外相遇，宜防微杜渐。",
    "聚集之时，宜聚人心、备物资。",
    "上升之象，宜稳步精进。",
    "困顿之时，宜守正待援。",
    "宜修己利人，持之以恒。",
    "变革之时，宜顺势革新。",
    "稳固成就，宜守成调理。",
    "震动警醒，宜恐惧修省。",
    "止静之时，宜知止守定。",
    "循序渐进，宜稳扎稳打。",
    "名分不正，宜守礼勿躁。",
    "丰盛之极，宜持盈保泰。",
    "漂泊在外，宜谦顺谨慎。",
    "谦逊入微，宜柔顺行事。",
    "喜悦和悦，宜和人勿佞。",
    "涣散之时，宜凝聚人心。",
    "节制有度，宜立规矩。",
    "诚信为本，宜以诚感人。",
    "小有过越，宜宜下不宜上。",
    "事已成，宜防初吉终乱。",
    "事未成，宜审慎推进，终可济。",
]

# 爻位提示：按动爻所处位置给出行动阶段建议
POSITION_ADVICE = [
    "事情刚起步，宜谨慎观察，勿急于求成。",
    "渐入佳境，宜扎实积累，把握中段机会。",
    "进退转折处，宜防范风险，多行审慎。",
    "临近上位，宜灵活应变，注意沟通。",
    "居主导位，宜持正决策，担起责任。",
    "事近终结，宜知进退，防盛极而衰。",
]

# 吉凶等级：依据卦辞与《彖》《象》传统倾向做的粗略分级，仅供参考
# 等级：大吉 / 吉 / 小吉 / 平 / 小凶 / 凶 / 大凶
FORTUNE = [
    "大吉", "吉", "平", "平", "吉", "凶", "平", "吉", "小吉", "平",
    "大吉", "凶", "吉", "大吉", "吉", "吉", "吉", "平", "吉", "平",
    "平", "小吉", "凶", "吉", "平", "吉", "平", "平", "凶", "吉",
    "吉", "吉", "平", "平", "吉", "凶", "平", "小凶", "凶", "吉",
    "小吉", "大吉", "平", "小凶", "吉", "吉", "凶", "平", "吉", "大吉",
    "平", "平", "吉", "凶", "吉", "平", "平", "吉", "平", "平",
    "吉", "小吉", "小吉", "平",
]

FORTUNE_NOTE = {
    "大吉": "元亨之象，诸事顺遂",
    "吉": "吉而无咎，可顺势而行",
    "小吉": "小有利往，宜守正渐进",
    "平": "无咎无誉，宜静观其变",
    "小凶": "小有阻滞，宜谨慎自省",
    "凶": "凶吝之象，宜退守防患",
    "大凶": "险象丛生，宜止事静守",
}


def fortune_of(no):
    """返回某卦的吉凶等级。"""
    return FORTUNE[no - 1]


def toss_one_line(rng: random.Random):
    """抛三枚铜钱，返回 (点数, 阴阳, 是否动爻, 三枚结果, 说明)。"""
    # True = 背面（阳，3），False = 字面（阴，2）
    coins = [rng.random() < 0.5 for _ in range(3)]
    total = sum(3 if c else 2 for c in coins)
    yang, moving, symbol, desc = LINE_INFO[total]
    faces = "".join("背" if c else "字" for c in coins)
    return total, yang, moving, faces, symbol, desc


def trigram_value(bits):
    """三爻（自下而上，1=阳）转为八卦数值。"""
    return bits[0] + 2 * bits[1] + 4 * bits[2]


def hexagram_no(lines):
    """六爻（自下而上，1=阳）转文王卦序。"""
    lower = trigram_value(lines[0:3])
    upper = trigram_value(lines[3:6])
    return HEX_LOOKUP[lower + 8 * upper]


def trigram_desc(bits):
    """八卦的体例描述：名 + 卦符 + （取象·卦德），如「兑☱（泽·说）」。"""
    value = trigram_value(bits)
    name, symbol, element = TRIGRAMS[value]
    virtue = yj.TRIGRAM_VIRTUE[value]
    return f"{name}{symbol}（{element}·{virtue}）"


def render_lines(lines, moving_lines):
    """画出六爻图：自上而下（上爻在最上），右标爻题，动爻以 ○（阳动）/ ×（阴动）识之。"""
    out = []
    for idx in range(5, -1, -1):
        yang = lines[idx] == 1
        move = moving_lines[idx]
        base = "▅▅▅▅▅" if yang else "▅▅ ▅▅"
        mark = "○" if (move and yang) else ("×" if move else "")
        out.append(f"        {base}   {line_title(idx, yang)}  {mark}")
    return "\n".join(out)


def line_title(idx, yang):
    return LINE_NAMES_YANG[idx] if yang else LINE_NAMES_YIN[idx]


def hexagram_head(no, lines):
    """卦头一行：第45卦 ䷬ 泽地萃（上兑下坤）。"""
    upper, lower, name, _j, _y = HEXAGRAMS[no - 1]
    symbol = chr(0x4DC0 + no - 1)
    return f"第{no}卦 {symbol} {name}（上{TRIGRAMS[upper][0]}下{TRIGRAMS[lower][0]}）"


def format_hexagram_block(no, lines, moving_lines, title):
    upper, lower, name, judgment, _yao = HEXAGRAMS[no - 1]
    body = yj.body_reading(lines)
    block = [
        f"【{title}】{hexagram_head(no, lines)}",
        f"  上卦：{trigram_desc(lines[3:6])}    下卦：{trigram_desc(lines[0:3])}",
        f"  卦体：{body['virtue_text']}；{body['tone']}；当位 {body['dangwei']} 爻",
        f"  卦辞：{judgment}",
    ]
    words = yj.portents(judgment)
    if words:
        block.append(f"  占辞：{'、'.join(words)}")
    block.extend(["", render_lines(lines, moving_lines)])
    return "\n".join(block)


def compute_reading(question="", seed=None):
    """纯计算：返回卦象数据字典，不打印、不存档。"""
    rng = random.Random(seed) if seed is not None else random.SystemRandom()
    now = datetime.now()

    tosses, lines, moving = [], [], []
    for _ in range(6):
        total, yang, move, faces, _symbol, desc = toss_one_line(rng)
        tosses.append({"total": total, "faces": faces, "desc": desc})
        lines.append(yang)
        moving.append(move)

    main_no = hexagram_no(lines)
    changed = [1 - v if moving[i] else v for i, v in enumerate(lines)]
    changed_no = hexagram_no(changed) if any(moving) else None

    # 互卦：取二三四爻为下卦，三四五爻为上卦
    mutual_lines = [lines[1], lines[2], lines[3], lines[2], lines[3], lines[4]]
    mutual_no = hexagram_no(mutual_lines)

    return {
        "datetime": now,
        "question": question,
        "tosses": tosses,
        "lines": lines,
        "moving": moving,
        "main_no": main_no,
        "changed_lines": changed,
        "changed_no": changed_no,
        "mutual_lines": mutual_lines,
        "mutual_no": mutual_no,
    }


def duan_info(data):
    """依朱熹《易学启蒙·考变占》整理断卦取用之法。

    动爻数不同，取用亦不同，此为断卦正宗：
        0 动  以本卦卦辞断
        1 动  以本卦动爻爻辞断
        2 动  以本卦两动爻爻辞断，以上爻为主
        3 动  以本卦卦辞为贞、变卦卦辞为悔
        4 动  以变卦两不变爻爻辞断，以下爻为主
        5 动  以变卦唯一不变爻爻辞断
        6 动  乾用九、坤用六，余卦以变卦卦辞断
    """
    main_no = data["main_no"]
    lines, moving = data["lines"], data["moving"]
    changed_no = data.get("changed_no")
    changed_lines = data.get("changed_lines") or [0] * 6

    midx = [i for i, m in enumerate(moving) if m]
    decision = yj.duan_decision(midx)

    main_name = HEXAGRAMS[main_no - 1][2]
    main_judgment = HEXAGRAMS[main_no - 1][3]
    main_yao = HEXAGRAMS[main_no - 1][4]
    changed_name = HEXAGRAMS[changed_no - 1][2] if changed_no else ""
    changed_judgment = HEXAGRAMS[changed_no - 1][3] if changed_no else ""

    primary_title = primary_text = primary_src = ""
    extra = []
    n = decision["count"]

    if n == 0:
        primary_title = f"本卦「{main_name}」卦辞"
        primary_text = main_judgment
        primary_src = "六爻皆静，卦体未动，专看本卦卦辞"
    elif n == 6:
        if main_no == 1:
            primary_title, primary_text = "用九", "见群龙无首，吉。"
            primary_src = "乾卦六爻皆动，不用卦辞而用九"
        elif main_no == 2:
            primary_title, primary_text = "用六", "利永贞。"
            primary_src = "坤卦六爻皆动，不用卦辞而用六"
        elif changed_no:
            primary_title = f"变卦「{changed_name}」卦辞"
            primary_text = changed_judgment
            primary_src = "六爻皆动，全体皆变，以变卦为归"
    elif n == 3:
        primary_title = f"本卦「{main_name}」卦辞（贞）"
        primary_text = main_judgment
        primary_src = "三爻俱动，本卦为贞、变卦为悔，贞悔相参"
        if changed_no:
            extra.append((f"变卦「{changed_name}」卦辞（悔）", changed_judgment))
    elif decision["use_changed_yao"] and changed_no:
        c_yao = HEXAGRAMS[changed_no - 1][4]
        pi = decision["primary"]
        if pi is not None:
            primary_title = yj.yao_name(pi, changed_lines[pi] == 1)
            primary_text = c_yao[pi]
            primary_src = f"动多静少，反取变卦「{changed_name}」之静爻"
        for si in decision["secondary"]:
            extra.append((yj.yao_name(si, changed_lines[si] == 1), c_yao[si]))
    else:
        pi = decision["primary"]
        if pi is not None:
            primary_title = yj.yao_name(pi, lines[pi] == 1)
            primary_text = main_yao[pi]
            primary_src = f"取本卦「{main_name}」动爻"
        for si in decision["secondary"]:
            extra.append((yj.yao_name(si, lines[si] == 1), main_yao[si]))

    return {
        "decision": decision,
        "moving_idx": midx,
        "primary_title": primary_title,
        "primary_text": primary_text,
        "primary_src": primary_src,
        "extra": extra,
    }


def generate_advice(data, with_topic=True, with_duan=True):
    """给建议。

    with_topic  是否在有所问之事时先给「因事断卦」（须贴题）
    with_duan   是否复述主断之爻——详报中〈断法〉段已列，可置 False 免重复
    """
    main_no = data["main_no"]
    changed_no, mutual_no = data["changed_no"], data["mutual_no"]
    info = duan_info(data)
    n = info["decision"]["count"]

    main_name = HEXAGRAMS[main_no - 1][2]
    question = (data.get("question") or "").strip()

    parts = []
    has_topic_head = False
    # 有所问：事类化解读在前，直接回应所问
    if question and with_topic:
        import matter
        head = matter.matter_advice(data, question, tail=False)
        if head:
            parts.append(head)
            has_topic_head = True

    # 主断：变占法所定之爻（或卦辞）。若主断即卦辞，卦义留待【主卦】段，不重复。
    # 已由因事断卦段给出主断时，此处不再重复同一句。
    if info["primary_title"] and not has_topic_head and with_duan:
        parts.append(f"【主断 · {info['primary_title']}】{info['primary_text']}")
        if n in (1, 2, 4, 5) and info["decision"]["primary"] is not None:
            parts.append(f"　{POSITION_ADVICE[info['decision']['primary']]}")
    if with_duan:
        for title, text in info["extra"]:
            parts.append(f"【兼参 · {title}】{text}")

    parts.append(f"【主卦 · {main_name}】{ADVICE[main_no - 1]}")

    if changed_no:
        changed_name = HEXAGRAMS[changed_no - 1][2]
        parts.append(f"【趋势 · 变卦 {changed_name}】{ADVICE[changed_no - 1]}")
    else:
        parts.append("【趋势】六爻皆静，事无转折，依主卦之意行事即可。")

    mutual_name = HEXAGRAMS[mutual_no - 1][2]
    parts.append(f"【内情 · 互卦 {mutual_name}】{ADVICE[mutual_no - 1]}")
    parts.append("【提醒】卦象为古人之象，仅供参详；决策仍须结合现实，诸事自持。")
    return "\n".join(parts)


def format_reading(data):
    """把卦象数据格式化为完整文本报告（依《周易》体例排布）。"""
    now = data["datetime"]
    ts = now.strftime("%Y-%m-%d %H:%M:%S") if hasattr(now, "strftime") else str(now)
    main_no = data["main_no"]
    lines, moving = data["lines"], data["moving"]
    changed_no, mutual_no = data["changed_no"], data["mutual_no"]
    main_judgment = HEXAGRAMS[main_no - 1][3]

    try:
        import lunar_calendar as lc
        cal = lc.daily_info(now if hasattr(now, "date") else datetime.now())
    except Exception:  # 农历信息不影响起卦本体
        cal = {}

    bar = "═" * 56
    out = [bar, "              易 经 六 爻 · 铜 钱 起 卦", bar]

    head = f"起卦  {ts}"
    if cal.get("lunar") or cal.get("shichen"):
        head += f"　（{cal.get('lunar', '')} {cal.get('shichen', '')}）"
    out.append(head)
    if data.get("question"):
        out.append(f"所问  {data['question']}")

    out.extend(["", "〈仪轨〉净手澄心，正坐端念所问；三枚铜钱合于掌中，摇而掷之；"
                    "六掷成卦，自下而上。"])

    out.extend(["", "〈六爻〉自下而上，初爻先记"])
    for i, toss in enumerate(data["tosses"]):
        out.append(f"  {line_title(i, lines[i] == 1)}  {toss['faces']} = {toss['total']}   {toss['desc']}")

    out.extend(["", format_hexagram_block(main_no, lines, moving, "本卦")])

    # 动爻与爻位体例
    midx = [i for i, m in enumerate(moving) if m]
    if midx:
        out.extend(["", f"〈动爻〉{len(midx)} 爻动"])
        yao_texts = HEXAGRAMS[main_no - 1][4]
        for i in midx:
            out.append(f"  {line_title(i, lines[i] == 1)}  {yao_texts[i]}")
            out.append(f"        {yj.line_summary(i, lines[i] == 1, lines)}")
        if main_no == 1 and all(moving):
            out.append("  用九  见群龙无首，吉。")
        if main_no == 2 and all(moving):
            out.append("  用六  利永贞。")
    else:
        out.extend(["", "〈动爻〉无（六爻皆静，以本卦卦辞断之）"])

    # 变占法取用
    duan = duan_info(data)
    dec = duan["decision"]
    out.extend(["", f"〈断法〉{dec['method']}"])
    out.append(f"  {dec['note']}")
    if duan["primary_title"]:
        out.append(f"  主断：{duan['primary_title']}「{duan['primary_text']}」")
        if duan["primary_src"]:
            out.append(f"        （{duan['primary_src']}）")
    for title, text in duan["extra"]:
        out.append(f"  兼参：{title}「{text}」")

    if changed_no:
        out.extend(["", format_hexagram_block(
            changed_no, data["changed_lines"], [False] * 6, "变卦")])
        out.append("  （变卦主事之后来趋向，由动爻所生）")

    out.extend(["", format_hexagram_block(
        mutual_no, data["mutual_lines"], [False] * 6, "互卦")])
    out.append("  （互卦取二三四为下、三四五为上，主事之内情与中间过程）")

    fortune = fortune_of(main_no)
    words = yj.portents(main_judgment)
    body = yj.body_reading(lines)
    out.extend(["", f"〈吉凶〉{fortune} —— {FORTUNE_NOTE[fortune]}"])
    out.append(f"  象数　{body['tone']}；当位 {body['dangwei']} 爻")
    if main_no in yj.XIAOXI:
        x_name, x_month, x_qi, x_note = yj.XIAOXI[main_no]
        out.append(f"  消息　{x_name}卦 · {x_month} · {x_qi}（{x_note}）")
    if words:
        out.append(f"  辞占　{'、'.join(words)}")
    out.append("  辞象互参：占辞多就一偏立戒，卦义则举其大体，二者合观方为全断。")

    # 有所问之事：另起「因事断卦」，把卦象译成所问那件事（同卦异断）
    question = (data.get("question") or "").strip()
    if question:
        import matter
        mr = matter.matter_reading(data, question)
        if mr:
            out.extend(["", "〈因事断卦〉就所问而言，同卦异断", mr])

    out.extend(["", "〈占断〉", generate_advice(data, with_topic=False, with_duan=False), "",
                bar,
                "提示：卦辞爻辞为古人之象，仅供参详；占卦不替决断，诸事仍须自持。",
                bar])
    return "\n".join(out)


def run_divination(question="", seed=None):
    """命令行入口：起卦 + 打印 + 存档。"""
    data = compute_reading(question, seed)
    text = format_reading(data)

    try:
        history_dir = APP_DIR / "divination_history"
        history_dir.mkdir(exist_ok=True)
        filename = data["datetime"].strftime("%Y%m%d_%H%M%S") + ".txt"
        (history_dir / filename).write_text(text, encoding="utf-8")
        text += f"\n（已存档：{history_dir / filename}）"
    except OSError as exc:
        text += f"\n（存档失败：{exc}）"

    return text


def show_history():
    history_dir = APP_DIR / "divination_history"
    files = sorted(history_dir.glob("*.txt"), reverse=True) if history_dir.exists() else []
    if not files:
        return "暂无历史记录。"
    lines = [f"共有 {len(files)} 条记录（最近 10 条）：", ""]
    for f in files[:10]:
        lines.append(f"  {f.name}  ({f.stat().st_size} bytes)")
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description="易经六爻铜钱起卦")
    parser.add_argument("question", nargs="?", default="", help="所问之事，可选")
    parser.add_argument("--seed", type=int, default=None, help="随机种子（测试用）")
    parser.add_argument("--history", action="store_true", help="查看历史记录")
    args = parser.parse_args()

    if args.history:
        print(show_history())
        return

    print(run_divination(args.question, args.seed))


if __name__ == "__main__":
    main()

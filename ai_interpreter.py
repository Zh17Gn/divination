#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""本地 Ollama 模型接入：卦象 AI 解读"""

import json
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path

import daily_divination as dd

# 打包后数据放在 exe 所在目录，而不是 _MEI 临时解压目录
if getattr(sys, "frozen", False):
    BASE_DIR = Path(sys.executable).resolve().parent
else:
    BASE_DIR = Path(__file__).resolve().parent
CONFIG_PATH = BASE_DIR / "ai_config.json"

DEFAULT_CONFIG = {
    "base_url": "http://localhost:11434",
    "model": "qwen2.5-coder:7b",
    "temperature": 0.7,
    "timeout": 180,
}

SYSTEM_PROMPT = """你是一位熟悉《周易》经传与象数体例的解读顾问。用户会提供一次六爻铜钱起卦的完整资料。

请严格依据资料中给出的卦辞、爻辞、卦象结构来解读：
- 断卦以资料首行「断卦取用」所定的主断之爻（或卦辞）为准，不得自行另取他爻；兼参之爻仅作补充；
- 卦德（乾健、坤顺、震动、巽入、坎陷、离丽、艮止、兑说）与爻位（当位、得中、相应）可用于阐释事理；
- 变卦看事之后来趋向，互卦看内情与中间过程；
- 不得编造卦爻辞原文，不得声称能预测未来或保证结果。

输出中文，简洁分点，使用以下固定结构：

【整体判断】
用 2-3 句话说清这一卦的核心态势。

【关键要点】
1. ……
2. ……
3. ……（最多 3 点）

【行动建议】
给出 2-3 条具体、可执行、贴近日常的建议。

【风险提示】
指出 1-2 个需要注意或避免的地方。

语气平和克制，避免绝对化的吉凶断言。结尾提醒：卦象仅供参详，决定仍在自己。"""

# 有所问之事时专用：同卦异断，必须贴着所问讲
SYSTEM_QUESTION = """你是一位熟悉《周易》经传与象数体例的解读顾问。用户提出了一个具体问题，并为此起了一卦。

《周易》占必有问，同卦异断——问功名与问疾病，同一卦象所断截然不同。因此你的解读必须紧扣用户所问的那件事：

- 先看清所问之事究竟在问什么：问的是成与不成、该与不该、早与迟，还是吉与凶；
- 每一条判断都要落到这件事上，用这件事的具体情境说话，不得泛泛讲卦义、不得输出与所问无关的通套建议；
- 资料首行【断卦取用】已给出唯一的主断之爻或卦辞，必须以此为准；若资料说六爻皆静，则只以本卦卦辞断，不得自行挑某一爻充当主断；若说三爻俱动，则取本卦卦辞为贞、变卦卦辞为悔，不得取某爻；
- 用卦象作论据：主断之爻（依资料「断卦取用」）、卦德、爻位当位得中相应、变卦为后势、互卦为内情，须指明是哪个卦象要素支撑该判断；
- 若所问之事含具体人事（某人、某个机会、某个物件、某个身体部位），解读要指出该人事在卦象中的对应之象；
- 可以给出倾向性判断（偏成、偏不成、宜缓、宜速），但不得作绝对保证，不得声称能预测未来；
- 不得编造卦爻辞原文。

输出中文，简洁分点，严格用以下结构（小标题照抄）：

【所问何事】
一句话复述用户真正关切的是什么（点出其中的人、事或利害）。

【就卦而论】
2-3 句直接回应所问。每句须指明所据的卦象要素（如「主断六二得中，故…」「外卦坎为险，故…」）。

【关键所在】
1. ……（落到这件事的关键点）
2. ……
3. ……（最多 3 点）

【可行之策】
2-3 条具体到这件事的动作，要能照着做，不要写「保持积极心态」这类空话。

【须防之处】
1-2 点，指出这件事上最该避开的具体做法或时机。

语气平和克制。结尾一句：卦象仅供参详，决定仍在自己。"""


def load_config():
    config = dict(DEFAULT_CONFIG)
    if CONFIG_PATH.exists():
        try:
            config.update(json.loads(CONFIG_PATH.read_text(encoding="utf-8")))
        except (OSError, json.JSONDecodeError):
            pass
    return config


def save_config(config):
    CONFIG_PATH.write_text(json.dumps(config, ensure_ascii=False, indent=2), encoding="utf-8")


def list_models(base_url=None):
    """从 Ollama 拉取本地模型列表，返回模型名列表。"""
    url = (base_url or load_config()["base_url"]).rstrip("/") + "/api/tags"
    try:
        with urllib.request.urlopen(url, timeout=5) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        return sorted(m["name"] for m in data.get("models", []))
    except (urllib.error.URLError, OSError, json.JSONDecodeError, KeyError):
        return []


def build_prompt(data, advice_text):
    """把卦象数据整理成给模型的输入。有所问之事时，问题置于最前并标明事类。"""
    import matter

    main_no = data["main_no"]
    upper, lower, main_name, judgment, yao_texts = dd.HEXAGRAMS[main_no - 1]
    lines, moving = data["lines"], data["moving"]
    question = (data.get("question") or "").strip()

    body = dd.yj.body_reading(lines)
    duan = dd.duan_info(data)
    dec = duan["decision"]
    blocks = []
    if question:
        topic = matter.classify(question)
        blocks.append(f"【所问之事】{question}")
        if topic:
            blocks.append(f"【事类】{topic['name']}——{topic['focus']}")
    else:
        blocks.append("【所问之事】无（每日一卦，未指定所问，请就当日行事作一般参详）")

    # 断卦取用摘要置于最前，避免小模型自行取错爻（尤其六爻皆静、三爻动时）
    _n = dec["count"]
    if _n == 0:
        _note = "（六爻皆静，只以本卦卦辞断，不得自取某一爻充当主断）"
    elif _n == 3:
        _note = "（三爻俱动，不取爻辞，只以本卦卦辞为贞、变卦卦辞为悔相参）"
    else:
        _note = "（此为唯一可据以断卦的取用，不得另行自取他爻）"
    blocks.append(f"【断卦取用】{dec['method']}；主断：{duan['primary_title'] or '（见下）'}"
                  f"「{duan['primary_text']}」{_note}")

    blocks.extend([
        f"起卦时间：{data['datetime']}",
        "",
        f"本卦：第{main_no}卦 {main_name}",
        f"上卦：{dd.trigram_desc(lines[3:6])}　下卦：{dd.trigram_desc(lines[0:3])}",
        f"卦体：{body['virtue_text']}；{body['tone']}；当位 {body['dangwei']} 爻",
        f"卦辞：{judgment}",
        f"吉凶倾向：{dd.fortune_of(main_no)}（{dd.FORTUNE_NOTE[dd.fortune_of(main_no)]}）",
        "",
        "六爻（自下而上）：",
    ])
    midx = [i + 1 for i, m in enumerate(moving) if m]
    blocks.append("  动爻：" + ("无（六爻皆静）" if not midx
                              else "第 " + "、".join(str(i) for i in midx) + " 爻（其余为静爻）"))
    for i, toss in enumerate(data["tosses"]):
        mark = "【动爻】" if moving[i] else "静爻"
        blocks.append(f"  第{i + 1}爻 {dd.line_title(i, lines[i] == 1)}：{toss['faces']} = {toss['total']} {toss['desc']} {mark}")
        if moving[i]:
            blocks.append(f"    爻辞：{yao_texts[i]}")

    if all(moving) and main_no == 1:
        blocks.append("  用九：见群龙无首，吉。")
    if all(moving) and main_no == 2:
        blocks.append("  用六：利永贞。")

    if data["changed_no"]:
        cno = data["changed_no"]
        cname = dd.HEXAGRAMS[cno - 1][2]
        blocks.extend(["", f"变卦：第{cno}卦 {cname}，卦辞：{dd.HEXAGRAMS[cno - 1][3]}"])
    else:
        blocks.extend(["", "变卦：无（六爻皆静）"])

    mno = data["mutual_no"]
    blocks.append(f"互卦：第{mno}卦 {dd.HEXAGRAMS[mno - 1][2]}，卦辞：{dd.HEXAGRAMS[mno - 1][3]}")

    blocks.extend(["", f"断卦取用之详（依朱熹《易学启蒙·考变占》）：动爻 {dec['count']} 个"])
    for t, x in duan["extra"]:
        blocks.append(f"  兼参：{t} —— {x}")

    q = data.get("question") or ""
    if q.strip():
        blocks.extend(["", "已有的规则化建议（因事断卦，供参考；可补充深化，不必逐句重复）：", advice_text])
        blocks.extend(["", "请就上述【所问之事】作答，每一条都要落到这件事上，不要泛泛讲卦义。"])
    else:
        blocks.extend(["", "已有的规则化建议（供参考，可补充但不必重复）：", advice_text])
        blocks.extend(["", "本次为每日一卦，无所问之具体事，请就此日行事作一般性参详。"])
    return "\n".join(blocks)


def clean_response(text):
    """去掉 deepseek-r1 的 <think> 思考块。"""
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.S)
    text = re.sub(r"^<think>.*", "", text, flags=re.S)
    return text.strip()


def interpret(data, config=None, progress=None):
    """同步调用 Ollama 生成解读，返回文本。progress 为可选回调。"""
    cfg = dict(load_config())
    if config:
        cfg.update(config)

    prompt = build_prompt(data, dd.generate_advice(data))
    # 有所问之事：用「同卦异断」的贴题提示词；每日一卦：用通用提示词
    system = SYSTEM_QUESTION if (data.get("question") or "").strip() else SYSTEM_PROMPT
    url = cfg["base_url"].rstrip("/") + "/api/chat"
    payload = {
        "model": cfg["model"],
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": prompt},
        ],
        "stream": False,
        "options": {"temperature": cfg["temperature"]},
    }
    req = urllib.request.Request(
        url,
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    if progress:
        progress(f"正在调用 {cfg['model']}，首次加载模型可能需要几十秒……")

    with urllib.request.urlopen(req, timeout=cfg["timeout"]) as resp:
        result = json.loads(resp.read().decode("utf-8"))
    content = result.get("message", {}).get("content", "")
    if not content:
        raise RuntimeError("模型返回空内容")
    return clean_response(content)

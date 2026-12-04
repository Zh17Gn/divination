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
- 断卦以资料中「断卦取用」所定的主断之爻（或卦辞）为准，兼参之爻仅作补充；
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
    """把卦象数据整理成给模型的输入。"""
    main_no = data["main_no"]
    upper, lower, main_name, judgment, yao_texts = dd.HEXAGRAMS[main_no - 1]
    lines, moving = data["lines"], data["moving"]

    body = dd.yj.body_reading(lines)
    blocks = [
        f"起卦时间：{data['datetime']}",
        f"所问之事：{data.get('question') or '（未填写）'}",
        "",
        f"本卦：第{main_no}卦 {main_name}",
        f"上卦：{dd.trigram_desc(lines[3:6])}　下卦：{dd.trigram_desc(lines[0:3])}",
        f"卦体：{body['virtue_text']}；{body['tone']}；当位 {body['dangwei']} 爻",
        f"卦辞：{judgment}",
        f"吉凶倾向：{dd.fortune_of(main_no)}（{dd.FORTUNE_NOTE[dd.fortune_of(main_no)]}）",
        "",
        "六爻（自下而上）：",
    ]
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

    duan = dd.duan_info(data)
    dec = duan["decision"]
    blocks.extend(["", "断卦取用（依朱熹《易学启蒙·考变占》）：",
                   f"  动爻 {dec['count']} 个；取用之法：{dec['method']}"])
    if duan["primary_title"]:
        blocks.append(f"  主断：{duan['primary_title']} —— {duan['primary_text']}")
    for t, x in duan["extra"]:
        blocks.append(f"  兼参：{t} —— {x}")

    blocks.extend(["", "已有的规则化建议（供参考，可补充但不必重复）：", advice_text])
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
    url = cfg["base_url"].rstrip("/") + "/api/chat"
    payload = {
        "model": cfg["model"],
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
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

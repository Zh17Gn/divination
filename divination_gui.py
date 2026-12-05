#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
每日算卦 · 桌面窗口版

功能：
  1. 三枚铜钱六爻起卦，窗口化展示卦象、卦辞、动爻、变卦、互卦
  2. 每日一卦：一键起卦，一天一次，存入 daily_readings 表
  3. 所问之事：根据输入内容占问，不限次数，存入 question_readings 表
  4. 两类卦象分表存储、分栏回看，均记录起卦时间；所问之事可单选/多选/清空删除
  5. 自动生成建议：所问之事按事类「因事断卦」贴题而断，每日一卦给当日通用建议

运行：python divination_gui.py
"""

import json
import math
import os
import sqlite3
import sys
import threading
import tkinter as tk
from datetime import date, datetime
from pathlib import Path
from tkinter import messagebox, scrolledtext, ttk

import ai_interpreter as ai
import daily_divination as dd
import lunar_calendar as lc

if getattr(sys, "frozen", False):
    BASE_DIR = Path(sys.executable).resolve().parent
else:
    BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "divination.db"
# 后台日志：删除只打标记（软删除），记录仍留在数据库，同时追加一行到该文本日志
LOG_DIR = BASE_DIR / "logs"
DELETE_LOG = LOG_DIR / "deleted_readings.log"


def log_event(text):
    """把一次删除/恢复动作追加写入本机日志文件（失败不影响主流程）。"""
    try:
        LOG_DIR.mkdir(parents=True, exist_ok=True)
        with open(DELETE_LOG, "a", encoding="utf-8") as fp:
            fp.write(text + "\n")
    except OSError:
        pass


def resource_path(name):
    """读取打包时一起打进去的资源（如图标）。"""
    base = getattr(sys, "_MEIPASS", None)
    if base:
        candidate = Path(base) / name
        if candidate.exists():
            return candidate
    return BASE_DIR / name


FONT_TITLE = ("Microsoft YaHei", 18, "bold")
FONT_SUB = ("Microsoft YaHei", 10)
FONT_BODY = ("Microsoft YaHei", 10)
FONT_SMALL = ("Microsoft YaHei", 9)
FONT_BIG = ("Microsoft YaHei", 13, "bold")

# ============================================================
# 主题：方案 A「清曜」— 明亮雅致 · 现代卡片风
# 暖纸底 + 克制金铜 + 沉稳朱红，颜色集中于此便于统一调整
# ============================================================
BG_PAGE = "#ede8dc"        # 窗口外围底色
BG_PAPER = "#f7f4ec"       # 主背景（暖纸）
BG_CARD = "#ffffff"        # 卡片 / 面板
BG_SOFT = "#faf8f2"        # 输入框 / 记录区浅底
BG_GOLD_SOFT = "#f5eedc"   # 金色浅底（徽章说明、chip、选中行）
FG_TEXT = "#2e2b26"        # 主文字
FG_SUB = "#5c574e"         # 次级文字
FG_MUTED = "#918a7c"       # 弱化文字
ACCENT = "#a9883f"         # 金铜（主色）
ACCENT_LIGHT = "#c9a961"   # 亮金（按钮渐变起点）
ACCENT_LINE = "#e4d6af"    # 金色描边
BORDER = "#eae4d7"         # 分隔线 / 边框
MOVING = "#b5453a"         # 动爻朱红
MOVING_SOFT = "#fbeae7"    # 动爻浅底
WHITE = "#ffffff"

# 吉凶徽章配色（方案 A：由暖金到沉稳红紫，保持等级可辨）
FORTUNE_STYLE = {
    "大吉": ("#c0392b", "大吉"),
    "吉": ("#a9883f", "吉"),
    "小吉": ("#b7950b", "小吉"),
    "平": ("#5d6d7e", "平"),
    "小凶": ("#8e6a1a", "小凶"),
    "凶": ("#8e44ad", "凶"),
    "大凶": ("#641220", "大凶"),
}


TABLES = {"daily": "daily_readings", "question": "question_readings"}


def init_db():
    """数据库：每日卦与所问之事分表存储。

    - daily_readings    每日一卦，day 唯一，一天仅一条
    - question_readings 所问之事，按记录 id 存档，同日可多次占问
    - readings          旧版单表，迁移后保留作备份，程序不再写入
    """
    conn = sqlite3.connect(DB_PATH)

    # 先看新表是否已存在，判断是否需要从旧表单表迁移
    has_new = conn.execute(
        "SELECT COUNT(*) FROM sqlite_master WHERE type='table' "
        "AND name IN ('daily_readings', 'question_readings')"
    ).fetchone()[0] == 2

    conn.execute("""
        CREATE TABLE IF NOT EXISTS daily_readings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            day TEXT NOT NULL UNIQUE,
            created_at TEXT NOT NULL,
            main_no INTEGER,
            main_name TEXT,
            moving_count INTEGER,
            payload TEXT NOT NULL,
            full_text TEXT NOT NULL,
            ai_text TEXT NOT NULL DEFAULT ''
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS question_readings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            day TEXT NOT NULL,
            created_at TEXT NOT NULL,
            question TEXT,
            main_no INTEGER,
            main_name TEXT,
            moving_count INTEGER,
            payload TEXT NOT NULL,
            full_text TEXT NOT NULL,
            ai_text TEXT NOT NULL DEFAULT ''
        )
    """)
    conn.execute("CREATE INDEX IF NOT EXISTS idx_question_day "
                 "ON question_readings(day)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_question_time "
                 "ON question_readings(created_at DESC)")

    # 软删除：删除只打时间标记，数据保留，界面查询时过滤掉
    q_cols = {r[1] for r in conn.execute("PRAGMA table_info(question_readings)")}
    if "deleted_at" not in q_cols:
        conn.execute("ALTER TABLE question_readings ADD COLUMN deleted_at TEXT")
    if "deleted_reason" not in q_cols:
        conn.execute("ALTER TABLE question_readings "
                     "ADD COLUMN deleted_reason TEXT NOT NULL DEFAULT ''")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_question_alive "
                 "ON question_readings(deleted_at)")

    if not has_new:
        legacy = conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='readings'"
        ).fetchone()
        if legacy:
            cols = {r[1] for r in conn.execute("PRAGMA table_info(readings)")}
            kind_expr = "kind" if "kind" in cols else "'daily'"
            ai_expr = "ai_text" if "ai_text" in cols else "''"
            # 每日卦：同一天只保留第一条，避免旧库罕见重复触发唯一约束
            conn.execute(f"""
                INSERT OR IGNORE INTO daily_readings
                    (id, day, created_at, main_no, main_name, moving_count,
                     payload, full_text, ai_text)
                SELECT id, day, created_at, main_no, main_name, moving_count,
                       payload, full_text, COALESCE({ai_expr}, '')
                FROM readings WHERE {kind_expr} = 'daily'
            """)
            conn.execute(f"""
                INSERT INTO question_readings
                    (id, day, created_at, question, main_no, main_name,
                     moving_count, payload, full_text, ai_text)
                SELECT id, day, created_at, question, main_no, main_name,
                       moving_count, payload, full_text, COALESCE({ai_expr}, '')
                FROM readings WHERE {kind_expr} = 'question'
            """)
    conn.commit()
    return conn


def serialize(data):
    """把卦象数据转成可存 JSON 的字典。"""
    out = dict(data)
    dt = out.get("datetime")
    out["datetime"] = dt.isoformat() if hasattr(dt, "isoformat") else str(dt)
    return out


def center_window(win, parent=None):
    win.update_idletasks()
    w, h = win.winfo_width(), win.winfo_height()
    if parent:
        px, py = parent.winfo_x(), parent.winfo_y()
        pw, ph = parent.winfo_width(), parent.winfo_height()
        x, y = px + (pw - w) // 2, py + (ph - h) // 2
    else:
        x = (win.winfo_screenwidth() - w) // 2
        y = (win.winfo_screenheight() - h) // 2
    win.geometry(f"+{max(0, x)}+{max(0, y)}")


class DivinationApp:
    def __init__(self, root):
        self.root = root
        self.conn = init_db()
        self.root.title("每日算卦 · 六爻铜钱")
        self.root.geometry("1000x780")
        self.root.minsize(760, 560)
        self.root.configure(bg=BG_PAPER)
        # 窗口/任务栏图标（用 PNG 更可靠，ICO 在某些 Tk 版本上不生效）
        icon_file = resource_path("app_icon.png")
        if icon_file.exists():
            try:
                self._app_icon = tk.PhotoImage(file=str(icon_file))
                self.root.iconphoto(True, self._app_icon)
            except tk.TclError:
                pass

        style = ttk.Style()
        style.theme_use("clam")
        style.configure("TFrame", background=BG_PAPER)
        style.configure("Card.TFrame", background=BG_CARD, relief="flat")
        style.configure("TLabel", background=BG_PAPER, foreground=FG_TEXT, font=FONT_BODY)
        style.configure("Title.TLabel", background=BG_PAPER, foreground=FG_TEXT, font=FONT_TITLE)
        style.configure("Sub.TLabel", background=BG_PAPER, foreground=FG_MUTED, font=FONT_SUB)
        style.configure("Heading.TLabel", background=BG_CARD, foreground=ACCENT, font=FONT_BIG)
        style.configure("TButton", font=FONT_BODY, padding=6, background=BG_CARD,
                        foreground=FG_SUB, borderwidth=1, relief="flat")
        style.map("TButton", background=[("active", BG_GOLD_SOFT)],
                  foreground=[("active", ACCENT)])
        # 主操作按钮：金铜底色（方案 A 的视觉焦点）
        style.configure("Accent.TButton", font=("Microsoft YaHei", 11, "bold"),
                        padding=(16, 9), background=ACCENT, foreground=WHITE,
                        borderwidth=0, relief="flat")
        style.map("Accent.TButton", background=[("active", ACCENT_LIGHT),
                  ("disabled", "#c9c4b8")], foreground=[("disabled", FG_MUTED)])
        style.configure("TNotebook", background=BG_PAPER, borderwidth=0)
        style.configure("TNotebook.Tab", font=FONT_BODY, padding=(14, 7),
                        background="#f1ede2", foreground=FG_SUB, borderwidth=0)
        style.map("TNotebook.Tab", background=[("selected", BG_CARD)],
                  foreground=[("selected", ACCENT)])
        style.configure("Treeview", background=BG_CARD, foreground=FG_TEXT,
                        fieldbackground=BG_CARD, borderwidth=0)
        style.configure("Treeview.Heading", background=BG_SOFT, foreground=FG_SUB,
                        font=("Microsoft YaHei", 9, "bold"), borderwidth=0)
        style.map("Treeview", background=[("selected", BG_GOLD_SOFT)],
                  foreground=[("selected", "#7a5e12")])

        self._casting = False  # 起卦动画进行中标志，防止重复点击与切页签干扰
        self.build_ui()
        self.load_today()
        center_window(self.root)
        # 窗口绘制完成后再调整初始分栏（必须在 map 之后，否则 sashpos 无效）
        self.root.after(50, self._init_sash)
        self.root.bind("<Configure>", self._on_window_resize)
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)
        # 删除日志改为隐藏入口：界面不设任何按钮，只留 Ctrl+Shift+L 自行调出
        self._delete_log_win = None
        self.root.bind_all("<Control-Shift-KeyPress-L>", self._hidden_delete_log, add="+")

    # ------------------------------------------------------------------ UI
    def build_ui(self):
        root = self.root

        # ---- 顶栏：品牌 + 历法信息整合成一条带，去掉割裂的独立信息卡
        header_wrap = ttk.Frame(root, padding=(18, 12, 18, 4))
        header_wrap.pack(fill="x")
        header = tk.Frame(header_wrap, bg=BG_CARD, highlightbackground=BORDER,
                          highlightthickness=1, padx=16, pady=9)
        header.pack(fill="x")

        brand = tk.Frame(header, bg=BG_CARD)
        brand.pack(side="left")
        brand_head = tk.Frame(brand, bg=BG_CARD)
        brand_head.pack(anchor="w")
        tk.Frame(brand_head, bg=ACCENT, width=4).pack(side="left", fill="y", padx=(0, 10))
        tk.Label(brand_head, text="每日算卦", bg=BG_CARD, fg=FG_TEXT,
                 font=FONT_TITLE).pack(side="left")
        tk.Label(brand, text="易经六爻 · 三枚铜钱起卦 · 每日一卦", bg=BG_CARD,
                 fg=FG_MUTED, font=FONT_SMALL).pack(anchor="w", padx=(14, 0), pady=(2, 0))

        tk.Frame(header, bg=BORDER, width=1).pack(side="left", fill="y", padx=18)

        info_card = tk.Frame(header, bg=BG_CARD)
        info_card.pack(side="left", fill="x", expand=True)
        info_card.columnconfigure(0, weight=1)
        self._info_vars = {
            key: tk.StringVar(value="")
            for key in ("calendar", "clock", "lunar", "sky")
        }
        tk.Label(info_card, textvariable=self._info_vars["calendar"], bg=BG_CARD,
                 fg=FG_TEXT, font=("Microsoft YaHei", 10, "bold")).grid(
            row=0, column=0, sticky="w")
        tk.Label(info_card, textvariable=self._info_vars["clock"], bg=BG_CARD,
                 fg=FG_MUTED, font=FONT_SMALL).grid(row=0, column=1, sticky="e", padx=(18, 0))
        tk.Label(info_card, textvariable=self._info_vars["lunar"], bg=BG_CARD,
                 fg=ACCENT, font=FONT_SMALL).grid(row=1, column=0, columnspan=2,
                                                  sticky="w", pady=(3, 0))
        tk.Label(info_card, textvariable=self._info_vars["sky"], bg=BG_CARD,
                 fg=FG_SUB, font=FONT_SMALL, wraplength=520).grid(row=2, column=0,
                                                                  columnspan=2,
                                                                  sticky="w", pady=(2, 0))
        self._last_info_day = None
        self._tick_info()

        # ---- 主控台：上排操作与吉凶，下排黄历宜忌，合并为一张卡片避免大块留白
        dash_wrap = ttk.Frame(root, padding=(18, 2, 18, 6))
        dash_wrap.pack(fill="x")
        dash = tk.Frame(dash_wrap, bg=BG_CARD, highlightbackground=BORDER,
                        highlightthickness=1, padx=16, pady=10)
        dash.pack(fill="x")
        dash.columnconfigure(0, weight=0, minsize=210)
        dash.columnconfigure(2, weight=1)
        dash.columnconfigure(4, weight=0, minsize=178)

        def group(parent, title, hint=""):
            """控制台里的一组：顶部小标题（可带右侧提示）。"""
            box = tk.Frame(parent, bg=BG_CARD)
            head = tk.Frame(box, bg=BG_CARD)
            head.pack(fill="x")
            tk.Label(head, text=title, bg=BG_CARD, fg=FG_MUTED,
                     font=("Microsoft YaHei", 9, "bold")).pack(side="left")
            if hint:
                tk.Label(head, text=hint, bg=BG_CARD, fg=FG_MUTED,
                         font=FONT_SMALL).pack(side="right")
            return box

        # 组 1：每日一卦（一天一次，无需输入）
        g_daily = group(dash, "今 日 一 卦", "一天一次")
        g_daily.grid(row=0, column=0, sticky="nsew")
        d_row = tk.Frame(g_daily, bg=BG_CARD)
        d_row.pack(anchor="w", pady=(6, 0))
        self.daily_btn = ttk.Button(d_row, text="✦ 每 日 一 卦", command=self.cast_daily,
                                    style="Accent.TButton")
        self.daily_btn.pack(side="left")
        self.daily_hint_var = tk.StringVar(value="")
        tk.Label(d_row, textvariable=self.daily_hint_var, bg=BG_CARD, fg=FG_MUTED,
                 font=FONT_SMALL).pack(side="left", padx=(8, 0))

        tk.Frame(dash, bg=BORDER, width=1).grid(row=0, column=1, sticky="ns", padx=18)

        # 组 2：所问之事（随时可多次占问）
        g_q = group(dash, "所 问 之 事", "随时可占 · Ctrl+Enter")
        g_q.grid(row=0, column=2, sticky="nsew")
        q_row = tk.Frame(g_q, bg=BG_CARD)
        q_row.pack(fill="x", pady=(6, 0))
        # 先放陪按钮（right），再放输入框，窄窗口下按钮才不会被挤压变形
        self.question_btn = ttk.Button(q_row, text="起卦 →", command=self.cast_question)
        self.question_btn.pack(side="right", anchor="n", padx=(8, 0))
        self.question_text = tk.Text(
            q_row, height=2, width=12, font=FONT_BODY, bg=BG_SOFT, fg=FG_TEXT,
            wrap=tk.WORD, relief="flat", bd=0, padx=8, pady=5,
            highlightbackground=BORDER, highlightcolor=ACCENT_LINE, highlightthickness=1,
        )
        self.question_text.pack(side="left", fill="x", expand=True)
        self.question_text.bind("<Control-Return>", lambda _e: self.cast_question())

        tk.Frame(dash, bg=BORDER, width=1).grid(row=0, column=3, sticky="ns", padx=18)

        # 组 3：当前吉凶（徽章 + 来源与说明）
        g_f = group(dash, "当 前 吉 凶")
        g_f.grid(row=0, column=4, sticky="nsew")
        self.fortune_badge = tk.Label(
            g_f, text="未起卦", bg="#bdb7ab", fg="white",
            font=("Microsoft YaHei", 14, "bold"), padx=16, pady=4,
        )
        self.fortune_badge.pack(pady=(6, 0))
        self.fortune_note_var = tk.StringVar(value="")
        tk.Label(g_f, textvariable=self.fortune_note_var, bg=BG_CARD, fg=FG_MUTED,
                 font=FONT_SMALL, wraplength=168, justify="center").pack(pady=(4, 0))

        # ---- 下排：黄历宜忌横排四格铺满卡片，宜 / 忌之间用细线分组
        tk.Frame(dash, bg=BORDER, height=1).grid(
            row=1, column=0, columnspan=5, sticky="ew", pady=(10, 6))
        al = tk.Frame(dash, bg=BG_SOFT, padx=10, pady=6)
        al.grid(row=2, column=0, columnspan=5, sticky="ew")
        al.columnconfigure(0, weight=0)
        for c in (1, 2, 4, 5):
            al.columnconfigure(c, weight=1, uniform="almanac")
        al.columnconfigure(3, weight=0)
        al.columnconfigure(6, weight=0)
        tk.Label(al, text="今日黄历", bg=BG_SOFT, fg=ACCENT,
                 font=("Microsoft YaHei", 9, "bold")).grid(
            row=0, column=0, sticky="w", padx=(0, 12))
        self.almanac_tag_var = tk.StringVar(value="")
        tk.Label(al, textvariable=self.almanac_tag_var, bg=BG_SOFT, fg=FG_MUTED,
                 font=FONT_SMALL).grid(row=0, column=6, sticky="e", padx=(12, 0))
        tk.Frame(al, bg=BORDER, width=1).grid(row=0, column=3, sticky="ns", padx=10)

        self._almanac_cells = []
        for col, kind in ((1, "宜"), (2, "宜"), (4, "忌"), (5, "忌")):
            cell = tk.Frame(al, bg=BG_SOFT)
            cell.grid(row=0, column=col, sticky="w")
            title_var = tk.StringVar(value=f"{kind}：—")
            note_var = tk.StringVar(value="")
            tk.Label(cell, textvariable=title_var, bg=BG_SOFT,
                     fg="#c0392b" if kind == "宜" else "#4a453d",
                     font=("Microsoft YaHei", 11, "bold")).pack(anchor="w")
            tk.Label(cell, textvariable=note_var, bg=BG_SOFT, fg=FG_MUTED,
                     font=FONT_SMALL).pack(anchor="w")
            self._almanac_cells.append((kind, title_var, note_var))
        self._update_almanac(datetime.now())

        self.status_var = tk.StringVar()
        status = ttk.Label(root, textvariable=self.status_var, style="Sub.TLabel",
                           padding=(20, 2, 20, 6))
        status.pack(fill="x")

        paned = ttk.PanedWindow(root, orient="horizontal")
        paned.pack(fill="both", expand=True, padx=18, pady=4)
        self.paned = paned

        # 左栏：整体可滚动容器（小窗口下也能看到被遮挡的卦象与掷钱记录）
        left_outer = ttk.Frame(paned)
        paned.add(left_outer, weight=1)

        left_canvas = tk.Canvas(left_outer, bg=BG_PAPER, highlightthickness=0)
        self._left_canvas = left_canvas
        left_scroll = ttk.Scrollbar(left_outer, orient="vertical", command=left_canvas.yview)
        left_canvas.configure(yscrollcommand=left_scroll.set)
        left_canvas.pack(side="left", fill="both", expand=True)
        left_scroll.pack(side="right", fill="y")

        left = ttk.Frame(left_canvas, style="Card.TFrame", padding=14)
        self._left_window = left_canvas.create_window((0, 0), window=left, anchor="nw")

        def _left_scrollregion(_event=None):
            left_canvas.configure(scrollregion=left_canvas.bbox("all"))

        def _left_width(event):
            left_canvas.itemconfig(self._left_window, width=event.width)

        left.bind("<Configure>", _left_scrollregion)
        left_canvas.bind("<Configure>", _left_width)

        def _left_wheel(event):
            if getattr(event, "delta", 0):
                left_canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")
            elif getattr(event, "num", None) == 4:
                left_canvas.yview_scroll(-1, "units")
            elif getattr(event, "num", None) == 5:
                left_canvas.yview_scroll(1, "units")

        self._left_wheel = _left_wheel

        ttk.Label(left, text="本 卦", style="Heading.TLabel").pack(anchor="center")
        self.canvas = tk.Canvas(left, width=300, height=210, bg=BG_CARD, highlightthickness=0)
        self.canvas.pack(pady=(6, 4))

        self.hex_title = tk.StringVar(value="尚未起卦")
        tk.Label(left, textvariable=self.hex_title, bg=BG_CARD, fg=FG_TEXT,
                 font=("Microsoft YaHei", 15, "bold"), wraplength=300, justify="center").pack()
        self.hex_judgment = tk.StringVar(value="")
        tk.Label(left, textvariable=self.hex_judgment, bg=BG_CARD, fg=FG_SUB,
                 font=FONT_SMALL, wraplength=300, justify="center").pack(pady=(4, 8))

        self.other_var = tk.StringVar(value="")
        tk.Label(left, textvariable=self.other_var, bg=BG_CARD, fg=FG_TEXT,
                 font=FONT_SMALL, wraplength=300, justify="left").pack(anchor="w", pady=(0, 8))

        ttk.Label(left, text="掷钱记录（自下而上）", style="Sub.TLabel").pack(anchor="w")
        # 掷钱记录固定 6 行、由外层容器统一滚动，避免嵌套滚动导致"滑不动"
        self.toss_text = tk.Text(left, height=7, font=FONT_SMALL,
                                 bg=BG_SOFT, fg=FG_SUB, wrap=tk.WORD,
                                 relief="flat", padx=8, pady=6)
        self.toss_text.pack(fill="x", pady=(0, 4))
        self.toss_text.configure(state="disabled")

        # 鼠标停在左栏任意子控件上滚动时，统一滚动整个左栏
        def _bind_wheel(widget):
            widget.bind("<MouseWheel>", _left_wheel)
            widget.bind("<Button-4>", _left_wheel)
            widget.bind("<Button-5>", _left_wheel)
            for child in widget.winfo_children():
                _bind_wheel(child)

        _bind_wheel(left)

        # 右栏：详解 / 建议 / 每日卦象 / AI 解读
        right = ttk.Frame(paned, padding=(8, 0, 0, 0))
        paned.add(right, weight=2)

        self.notebook = ttk.Notebook(right)
        self.notebook.pack(fill="both", expand=True)
        self.notebook.bind("<<NotebookTabChanged>>", self.on_tab_changed)

        detail_frame = ttk.Frame(self.notebook, padding=6)
        self.notebook.add(detail_frame, text="卦爻详解")
        self.detail_text = scrolledtext.ScrolledText(detail_frame, font=FONT_BODY,
                                                     bg=BG_CARD, fg=FG_SUB, wrap=tk.WORD,
                                                     relief="flat", padx=12, pady=10)
        self.detail_text.pack(fill="both", expand=True)
        self.detail_text.configure(state="disabled")

        advice_frame = ttk.Frame(self.notebook, padding=6)
        self.notebook.add(advice_frame, text="建议")
        self.advice_text = scrolledtext.ScrolledText(advice_frame, font=("Microsoft YaHei", 11),
                                                     bg="#fdfaf0", fg="#7a5e12", wrap=tk.WORD,
                                                     relief="flat", padx=14, pady=12,
                                                     spacing1=4, spacing3=4)
        self.advice_text.pack(fill="both", expand=True)
        self.advice_text.configure(state="disabled")

        # 两个独立的历史列表：每日卦象 / 所问之事（分表存储、分开展示）
        self._col_ratios = {"day": 0.24, "time": 0.29, "question": 0.21, "main": 0.16, "moving": 0.10}
        self._col_labels = {"day": "日期", "time": "起卦时间", "question": "所问之事", "main": "本卦", "moving": "动爻"}
        self.daily_tree = self.build_list_tab("每日卦象", "daily",
                                              "点击任意一行回看当日卦象与起卦时间")
        self.question_tree = self.build_list_tab("所问之事", "question",
                                                 "点击任意一行回看本次占问的卦象")
        self._fit_columns()

        # AI 解读
        ai_frame = ttk.Frame(self.notebook, padding=6)
        self.notebook.add(ai_frame, text="AI 解读")
        # 工具栏拆成两行，窄窗口下按钮也不会被挤出可视区
        ai_bar = ttk.Frame(ai_frame)
        ai_bar.pack(fill="x", pady=(0, 2))
        ttk.Label(ai_bar, text="模型：").pack(side="left")
        self.model_var = tk.StringVar()
        self.model_combo = ttk.Combobox(ai_bar, textvariable=self.model_var, width=22, state="readonly")
        self.model_combo.pack(side="left", padx=(0, 6), fill="x", expand=True)
        ttk.Button(ai_bar, text="刷新", command=self.refresh_models, width=6).pack(side="left")

        ai_actions = ttk.Frame(ai_frame)
        ai_actions.pack(fill="x", pady=(2, 4))
        self.ai_btn = ttk.Button(ai_actions, text="生成解读", command=self.generate_ai, width=12)
        self.ai_btn.pack(side="left", padx=(0, 6))
        ttk.Button(ai_actions, text="设置", command=self.open_ai_settings, width=8).pack(side="left")

        self.ai_status_var = tk.StringVar(value="")
        ttk.Label(ai_frame, textvariable=self.ai_status_var, style="Sub.TLabel").pack(anchor="w", pady=(0, 4))
        self.ai_text_widget = scrolledtext.ScrolledText(ai_frame, font=FONT_BODY,
                                                        bg="#f7fafb", fg=FG_SUB, wrap=tk.WORD,
                                                        relief="flat", padx=14, pady=12,
                                                        spacing1=4, spacing3=4)
        self.ai_text_widget.pack(fill="both", expand=True)
        self.ai_text_widget.configure(state="disabled")

        self.current_data = None
        self.refresh_models()

        bottom = ttk.Frame(root, padding=(18, 8, 18, 14))
        bottom.pack(fill="x")
        ttk.Button(bottom, text="历史卦象", command=self.show_history).pack(side="left")
        ttk.Button(bottom, text="复制建议", command=self.copy_advice).pack(side="left", padx=8)
        ttk.Button(bottom, text="退 出", command=self.on_close).pack(side="right")
        ttk.Label(bottom, text="存于本机 · 卦象与所问仅自己可见",
                  style="Sub.TLabel").pack(side="right", padx=12)

    def build_list_tab(self, title, kind, hint):
        """创建一个历史列表页签（每日卦与所问之事各一个）。"""
        frame = ttk.Frame(self.notebook, padding=6)
        self.notebook.add(frame, text=title)

        bar = ttk.Frame(frame)
        bar.pack(fill="x", pady=(0, 6))
        ttk.Button(bar, text="返回今日", command=self.back_to_today).pack(side="left")
        ttk.Label(bar, text=hint, style="Sub.TLabel").pack(side="left", padx=10)
        if kind == "question":
            # 只有所问之事可删除；每日卦保持一天一次、不可随意删除
            ttk.Button(bar, text="删除选中", command=self.delete_selected_questions,
                       width=9).pack(side="right", padx=(6, 0))
            ttk.Button(bar, text="清空全部", command=self.clear_all_questions,
                       width=9).pack(side="right")

        list_frame = ttk.Frame(frame)
        list_frame.pack(fill="both", expand=True)
        cols = ("day", "time", "question", "main", "moving")
        tree = ttk.Treeview(list_frame, columns=cols, show="headings", height=14,
                            selectmode=("extended" if kind == "question" else "browse"))
        for key in cols:
            tree.heading(key, text=self._col_labels[key])
            tree.column(key, width=80, minwidth=40, anchor="w", stretch=False)
        sb = ttk.Scrollbar(list_frame, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=sb.set)
        tree.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        tree.bind("<<TreeviewSelect>>",
                  self.on_daily_select if kind == "daily" else self.on_question_select)
        if kind == "question":
            tree.bind("<Button-3>", self.on_question_right_click)  # 右键菜单删除
        return tree

    def _update_almanac(self, moment=None):
        """按建除十二神刷新当日黄历宜忌（宜红、忌墨，每项附小注）。"""
        if not getattr(self, "_almanac_cells", None):
            return
        try:
            data = lc.almanac(moment or datetime.now())
        except Exception:  # noqa: BLE001 - 黄历卡片不影响核心起卦功能
            return
        self.almanac_tag_var.set(f"{data['jianchu']} · {data['ganzhi_day']} · "
                                 f"{data['pengzu']}")
        items = [data["yi"][0], data["yi"][1], data["ji"][0], data["ji"][1]]
        for (kind, title_var, note_var), (name, note) in zip(self._almanac_cells, items):
            title_var.set(f"{kind}：{name}")
            note_var.set(note)

    # --------------------------------------------------------- 右上角时钟信息
    def _tick_info(self):
        """每秒刷新右上角信息卡（农历/月相/节气按天刷新，时钟每秒刷新）。"""
        if not hasattr(self, "_info_vars"):
            return
        now = datetime.now()
        if self._last_info_day != now.date():
            self._last_info_day = now.date()
            try:
                info = lc.daily_info(now)
                _name, symbol, age, illum = lc.moon_info(now)
                moon_txt = f"{symbol} {_name} · 月龄{age:.0f}天 · 亮{illum}%"
            except Exception:  # noqa: BLE001 - 信息卡片不影响核心起卦功能
                info, moon_txt = {}, ""
            self._info_vars["calendar"].set(
                f"{info.get('date', '')} {info.get('weekday', '')}".strip()
            )
            self._info_vars["lunar"].set(
                f"{info.get('lunar', '')} · {info.get('zodiac', '')}年 · {info.get('shichen', '')}"
            )
            sky = [part for part in (moon_txt,
                                     info.get("term", "")) if part]
            term = info.get("term", "")
            days = info.get("days_to_next_term")
            if term and days is not None:
                sky[-1] = f"{term} · 距下节气 {days} 天"
            self._info_vars["sky"].set(" · ".join(sky))
            self._update_almanac(now)
        self._info_vars["clock"].set(now.strftime("%H:%M:%S"))
        self.root.after(1000, self._tick_info)

    # ------------------------------------------------------------- 绘制卦象
    def draw_hexagram(self, lines, moving):
        c = self.canvas
        c.delete("all")
        w, h = 300, 210
        row_h = h / 7
        line_w = 150
        for row, idx in enumerate(range(5, -1, -1)):
            y = row_h * (row + 0.8)
            yang = lines[idx] == 1
            move = moving[idx]
            color = MOVING if move else (ACCENT if yang else FG_TEXT)
            width = 6 if move else 4
            left, right = (w - line_w) / 2, (w + line_w) / 2
            if yang:
                c.create_line(left, y, right, y, fill=color, width=width, capstyle="round")
            else:
                gap = 18
                seg = (line_w - gap) / 2
                c.create_line(left, y, left + seg, y, fill=color, width=width, capstyle="round")
                c.create_line(right - seg, y, right, y, fill=color, width=width, capstyle="round")
            tag = dd.line_title(idx, yang) + ("○" if (move and yang) else ("×" if move else ""))
            c.create_text(right + 14, y, text=tag, anchor="w", fill=color, font=FONT_SMALL)

    # ------------------------------------------------------------- 起卦动画
    def _play_cast(self, data, on_done):
        """播放抛铜钱 + 六爻浮现动画，结束后回调 on_done 真正存档渲染。"""
        if getattr(self, "_casting", False):
            return
        self._casting = True
        self._anim_data = data
        self._anim_done = on_done
        # 起卦期间锁定控件并给出状态反馈，动画结束由 render 统一恢复
        self.daily_btn.configure(state="disabled")
        self.question_btn.configure(state="disabled")
        self.question_text.configure(state="disabled")
        self.fortune_badge.configure(text="起卦中", bg=ACCENT)
        self.fortune_note_var.set("三枚铜钱起卦中 · 请稍候…")
        self.status_var.set("掷钱中 · 六爻将自下而上浮现…")
        self.hex_title.set("起 卦 中 …")
        self.hex_judgment.set("")
        self.other_var.set("")
        self.set_text(self.toss_text, "")
        self.root.after(0, self._animate_toss)

    def _draw_coin(self, cx, cy, r, face, squash):
        """画一枚铜钱：金圆 + 内圈 + 字/背；squash 模拟翻面时的宽度压缩。"""
        c = self.canvas
        rw = r * squash  # squash 下限 0.35，避免翻到侧面时变成细线
        c.create_oval(cx - rw, cy - r, cx + rw, cy + r,
                      fill=ACCENT_LIGHT, outline=ACCENT, width=2, tags="anim")
        if squash > 0.55:
            c.create_oval(cx - rw * 0.72, cy - r * 0.72, cx + rw * 0.72, cy + r * 0.72,
                          outline=ACCENT_LINE, width=1, tags="anim")
            c.create_text(cx, cy, text=("字" if face else "背"), fill=FG_TEXT,
                          font=("Microsoft YaHei", 11, "bold"), tags="anim")

    def _animate_toss(self, frame=0):
        """阶段一：三枚铜钱从上方抛落、弹跳并翻转，约 1 秒。"""
        if not getattr(self, "_casting", False):
            return
        c = self.canvas
        c.delete("all")
        w = 300
        total = 34
        t = frame / total
        c.create_oval(w / 2 - 92, 152, w / 2 + 92, 180,
                      fill=BG_GOLD_SOFT, outline="", tags="anim")  # 桌面投影
        for i, xoff in enumerate((-58, 0, 58)):
            cx = w / 2 + xoff
            if t < 0.6:  # 加速下落
                p = t / 0.6
                cy = -10 + 134 * (p * p)
            else:        # 落地弹跳一次
                p = (t - 0.6) / 0.4
                cy = 124 - 34 * math.sin(math.pi * p)
            spin = frame * 0.42 + i * 2.0
            squash = 0.35 + 0.65 * abs(math.cos(spin))  # 下限 0.35
            face = math.cos(spin) >= 0
            self._draw_coin(cx, cy, 20, face, squash)
        if frame < total:
            self.root.after(22, lambda: self._animate_toss(frame + 1))
        else:
            self.root.after(140, self._animate_lines)

    def _anim_line(self, idx, shown):
        """绘制单爻（0 为最下爻），最新落定的一爻加金色高亮。"""
        c = self.canvas
        w, h = 300, 210
        data = self._anim_data
        yang = data["lines"][idx] == 1
        move = data["moving"][idx]
        row = 5 - idx  # 第1爻在最下(row5)，第6爻在最上(row0)
        y = (h / 7) * (row + 0.8)
        color = MOVING if move else (ACCENT if yang else FG_TEXT)
        width = 6 if move else 4
        left, right = (w - 150) / 2, (w + 150) / 2
        if yang:
            c.create_line(left, y, right, y, fill=color, width=width,
                          capstyle="round", tags="anim")
        else:
            seg = (150 - 18) / 2
            c.create_line(left, y, left + seg, y, fill=color, width=width,
                          capstyle="round", tags="anim")
            c.create_line(right - seg, y, right, y, fill=color, width=width,
                          capstyle="round", tags="anim")
        if idx == shown - 1:
            c.create_oval(left - 10, y - 11, right + 10, y + 11,
                          outline=ACCENT_LIGHT, width=2, tags="anim")
        toss = data["tosses"][idx]
        c.create_text(right + 16, y, text=f"{dd.line_title(idx, yang)} · {toss['total']}",
                      anchor="w", fill=color, font=FONT_SMALL, tags="anim")

    def _animate_lines(self, shown=0):
        """阶段二：六爻自下而上依次落定，每爻短暂停顿。"""
        if not getattr(self, "_casting", False):
            return
        c = self.canvas
        c.delete("all")
        for idx in range(shown):
            self._anim_line(idx, shown)
        if shown < 6:
            self.root.after(130, lambda: self._animate_lines(shown + 1))
        else:
            self.root.after(200, self._finish_cast_animation)

    def _finish_cast_animation(self):
        """动画收尾：绘制完整卦象并回调存档渲染。"""
        data = getattr(self, "_anim_data", None)
        self.canvas.delete("anim")
        if data is not None:
            self.draw_hexagram(data["lines"], data["moving"])
        self._casting = False
        on_done = getattr(self, "_anim_done", None)
        self._anim_done = None
        if on_done:
            on_done()

    # --------------------------------------------------------------- 数据层
    @staticmethod
    def _table(kind):
        return TABLES.get(kind, "daily_readings")

    def daily_row_today(self):
        """今日的每日一卦，从 daily_readings 读取，一天仅一条。"""
        return self.conn.execute(
            "SELECT id, payload, full_text, ai_text FROM daily_readings WHERE day = ?",
            (date.today().isoformat(),),
        ).fetchone()

    def row_by_id(self, row_id, kind="daily"):
        """按类型到对应表读取一条卦象记录，统一返回 7 元组。"""
        q_col = "question" if kind == "question" else "''"
        return self.conn.execute(
            f"SELECT id, day, '{kind}', {q_col}, payload, full_text, ai_text "
            f"FROM {self._table(kind)} WHERE id = ?",
            (row_id,),
        ).fetchone()

    def save_reading(self, data, full_text, kind="daily"):
        """按类型写入对应的表：每日卦进 daily_readings，所问之事进 question_readings。"""
        now = data["datetime"]
        day = now.strftime("%Y-%m-%d")
        created = now.strftime("%Y-%m-%d %H:%M:%S")
        common = (
            data["main_no"],
            dd.HEXAGRAMS[data["main_no"] - 1][2],
            sum(data["moving"]),
            json.dumps(serialize(data), ensure_ascii=False),
            full_text,
        )
        if kind == "question":
            cur = self.conn.execute("""
                INSERT INTO question_readings
                    (day, created_at, question, main_no, main_name,
                     moving_count, payload, full_text)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, (day, created, data.get("question", ""), *common))
        else:
            cur = self.conn.execute("""
                INSERT INTO daily_readings
                    (day, created_at, main_no, main_name, moving_count, payload, full_text)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (day, created, *common))
        self.conn.commit()
        return cur.lastrowid

    def load_today(self):
        """回到今日视图：优先展示今日的每日一卦。"""
        row = self.daily_row_today()
        if row:
            data = json.loads(row[1])
            data["datetime"] = datetime.fromisoformat(data["datetime"])
            self.render(data, row[2], kind="daily", row_id=row[0], today=True, ai_text=row[3])
        else:
            self.current_data = None
            self.current_row_id = None
            self.daily_btn.configure(state="normal")
            self.daily_hint_var.set("今日一次")
            self.question_text.configure(state="normal")
            self.question_btn.configure(state="normal")
            self.update_fortune(None)
            self.status_var.set(f"{date.today().strftime('%Y-%m-%d')} · 今日尚未起每日卦，可点击「每日一卦」")
            self.draw_hexagram([0] * 6, [False] * 6)
            self.hex_title.set("尚未起卦")
            self.hex_judgment.set("点击「每日一卦」起今日卦，或在下方输入所问之事占问")
            self.other_var.set("")
            self.set_text(self.toss_text, "")
            self.set_text(self.detail_text, "尚未起卦。\n\n起卦后将在此显示卦辞、动爻爻辞、变卦与互卦。")
            self.set_text(self.advice_text, "建议将在起卦后生成。")
            self.set_text(self.ai_text_widget, "起卦后可使用本地模型生成 AI 解读。")
            self.ai_status_var.set("先起卦，再生成解读")
        self.refresh_daily_list()
        self.refresh_question_list()

    def _init_sash(self):
        """窗口显示后设置初始分栏：左栏足够显示卦象，右栏留足列表空间。"""
        try:
            width = self.paned.winfo_width()
            if width > 200:
                # 左栏约 40%，其余给右栏；同时保证两边都有最小空间
                sash = max(290, int(width * 0.40))
                sash = min(sash, width - 330)
                self.paned.sashpos(0, sash)
        except (tk.TclError, AttributeError):
            pass

    def _fit_columns(self):
        """把两个列表的列宽按可用空间分配，避免表头被截断。"""
        if not hasattr(self, "daily_tree"):
            return
        # 每列至少能放下表头：按中文 14px/字 + 边距估算
        mins = {"day": 58, "time": 84, "question": 60, "main": 48, "moving": 42}
        for tree in (self.daily_tree, self.question_tree):
            total = tree.winfo_width()
            if total < 100:
                total = 380
            extra = max(0, total - sum(mins.values()))
            for key, ratio in self._col_ratios.items():
                tree.column(key, width=mins[key] + int(extra * ratio), anchor="w")

    def _on_window_resize(self, _event=None):
        self._fit_columns()

    def _fill_list(self, tree, kind, select_id=None):
        """从对应表读取数据填入列表（已删除的记录不再显示）。"""
        self._loading_list = True
        tree.delete(*tree.get_children())
        q_col = "question" if kind == "question" else "''"
        alive = "WHERE deleted_at IS NULL" if kind == "question" else ""
        rows = self.conn.execute(
            f"SELECT id, day, created_at, {q_col}, main_name, moving_count "
            f"FROM {self._table(kind)} {alive} ORDER BY created_at DESC"
        ).fetchall()
        for rid, day, created_at, question, main_name, moving_count in rows:
            shown_q = question if (question or "").strip() else ("每日一卦" if kind == "daily" else "—")
            tree.insert("", "end", iid=str(rid),
                        values=(day, created_at[11:], shown_q, main_name, moving_count))
        if select_id and tree.exists(str(select_id)):
            tree.selection_set(str(select_id))
            tree.see(str(select_id))
        self._loading_list = False

    def refresh_daily_list(self, select_id=None):
        self._fill_list(self.daily_tree, "daily", select_id)

    def refresh_question_list(self, select_id=None):
        self._fill_list(self.question_tree, "question", select_id)

    # ------------------------------------------------------------- 删除所问之事
    def archive_questions(self, ids, reason="手动删除"):
        """软删除：只打删除标记，数据仍留库里，界面不再显示；同时写入本机日志。"""
        ids = [int(i) for i in ids]
        if not ids:
            return []
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        marks = ",".join("?" for _ in ids)
        rows = self.conn.execute(
            f"SELECT id, created_at, question, main_name, moving_count "
            f"FROM question_readings WHERE id IN ({marks}) AND deleted_at IS NULL",
            ids,
        ).fetchall()
        self.conn.execute(
            f"UPDATE question_readings SET deleted_at = ?, deleted_reason = ? "
            f"WHERE id IN ({marks}) AND deleted_at IS NULL",
            [now, reason, *ids],
        )
        self.conn.commit()
        for rid, created, question, main_name, moving in rows:
            q = (question or "").replace("\n", " ").strip() or "—"
            log_event(f"{now}\t删除 #{rid}\t起卦 {created}\t问：{q}\t"
                      f"卦：{main_name}\t动爻 {moving}\t原因：{reason}")
        return [row[0] for row in rows]

    def delete_selected_questions(self):
        """删除「所问之事」中选中的记录（支持多选），每日卦不受影响。"""
        if getattr(self, "_casting", False):
            return
        items = list(self.question_tree.selection())
        if not items:
            messagebox.showinfo("删除所问之事", "请先在「所问之事」列表中选中要删除的记录。\n可按住 Ctrl / Shift 多选。")
            return
        ids = [int(i) for i in items]
        if not messagebox.askyesno(
            "确认删除",
            f"确定删除选中的 {len(ids)} 条所问之事记录吗？\n"
            "删除后列表与回看中不再显示，但仍会完整留存于本机，\n"
            "每日卦象不受影响。",
        ):
            return
        deleted = self.archive_questions(ids)
        self._after_delete_questions(deleted)

    def clear_all_questions(self):
        """清空全部「所问之事」记录（带二次确认），每日卦不受影响。"""
        if getattr(self, "_casting", False):
            return
        ids = [r[0] for r in self.conn.execute(
            "SELECT id FROM question_readings WHERE deleted_at IS NULL"
        )]
        if not ids:
            messagebox.showinfo("清空所问之事", "目前没有所问之事记录可清空。")
            return
        if not messagebox.askyesno(
            "确认清空",
            f"确定清空全部 {len(ids)} 条所问之事记录吗？\n"
            "清空后列表与回看中不再显示，但仍会完整留存于本机，\n"
            "每日卦象不受影响。",
        ):
            return
        self.archive_questions(ids, reason="清空全部")
        self._after_delete_questions(None)

    def on_question_right_click(self, event):
        """所问之事列表右键菜单：删除选中 / 清空全部（删除日志为隐藏入口）。"""
        item = self.question_tree.identify_row(event.y)
        if item:
            if item not in self.question_tree.selection():
                self.question_tree.selection_set(item)
                self.question_tree.focus(item)
        elif self.question_tree.selection():
            pass  # 空白处右键仍保留已选中的记录
        menu = tk.Menu(self.root, tearoff=0)
        menu.add_command(label="删除选中", command=self.delete_selected_questions)
        menu.add_separator()
        menu.add_command(label="清空全部", command=self.clear_all_questions)
        menu.tk_popup(event.x_root, event.y_root)

    def _after_delete_questions(self, deleted_ids):
        """删除后刷新列表与当前显示：若正在查看的记录被删，切到最新一条或清空显示。"""
        current_id = getattr(self, "current_row_id", None)
        current_kind = getattr(self, "current_kind", None)
        viewing_deleted = (
            current_kind == "question"
            and current_id is not None
            and (deleted_ids is None or current_id in deleted_ids)
        )
        self.refresh_question_list()
        remaining = self.question_tree.get_children()
        if viewing_deleted:
            if remaining:
                item = remaining[0]
                self.question_tree.focus(item)
                self.question_tree.selection_set(item)
                self._on_select(self.question_tree, "question")
            else:
                self._clear_current_reading()
        elif not remaining and getattr(self, "current_data", None) is None:
            self._clear_current_reading()

    def _clear_current_reading(self):
        """没有任何所问之事记录时，清空当前展示与吉凶徽章。"""
        self.canvas.delete("all")
        self.hex_title.set("尚未起卦")
        self.hex_judgment.set("")
        self.other_var.set("")
        self.set_text(self.toss_text, "")
        self.set_text(self.detail_text, "暂无卦象。点击「每日一卦」起今日卦，或在「所问之事」中占问。")
        self.set_text(self.advice_text, "将在起卦后生成。")
        self.set_text(self.ai_text_widget, "尚未生成 AI 解读，点击「生成解读」调用本地模型。")
        self.current_data = None
        self.current_row_id = None
        self.update_fortune(None)
        self.status_var.set("尚未起卦")
        self.ai_btn.configure(state="disabled", text="生成解读")
        self.ai_status_var.set("")

    def _on_select(self, tree, kind):
        if getattr(self, "_casting", False) or getattr(self, "_loading_list", False):
            return
        item = tree.focus()
        if not item:
            return
        row = self.row_by_id(int(item), kind)
        if not row:
            return
        rid, day, _kind, _question, payload, full_text, ai_text = row
        data = json.loads(payload)
        dt = data["datetime"]
        data["datetime"] = datetime.fromisoformat(dt) if isinstance(dt, str) else dt
        self.render(data, full_text, kind=kind, row_id=rid,
                    today=(kind == "daily" and day == date.today().isoformat()), ai_text=ai_text)

    def on_daily_select(self, _event=None):
        self._on_select(self.daily_tree, "daily")

    def on_question_select(self, _event=None):
        self._on_select(self.question_tree, "question")

    def on_tab_changed(self, _event=None):
        """切到历史页签时，自动显示该表最新一条卦象，吉凶随之切换。"""
        if getattr(self, "_casting", False) or getattr(self, "_loading_list", False) or not hasattr(self, "notebook"):
            return
        try:
            title = self.notebook.tab(self.notebook.select(), "text")
        except tk.TclError:
            return
        if title == "每日卦象":
            tree, kind = self.daily_tree, "daily"
        elif title == "所问之事":
            tree, kind = self.question_tree, "question"
        else:
            return  # 详解/建议/AI 页签不改变当前查看的卦象
        items = tree.get_children()
        if not items:
            return
        item = items[0]
        tree.focus(item)
        tree.selection_set(item)
        self._on_select(tree, kind)

    def back_to_today(self):
        self.load_today()
        self.notebook.select(0)

    def update_fortune(self, no=None, kind=None, when=None):
        """更新吉凶徽章：说明文字标注来源（今日卦 / 所问之事）与起卦时间。"""
        if no is None:
            self.fortune_badge.configure(text="未起卦", bg="#bdb7ab")
            self.fortune_note_var.set("")
            return
        level = dd.fortune_of(no)
        color, _label = FORTUNE_STYLE.get(level, ("#5d6d7e", level))
        self.fortune_badge.configure(text=level, bg=color)
        source = "所问之事" if kind == "question" else "今日卦"
        note = dd.FORTUNE_NOTE.get(level, "")
        if when:
            self.fortune_note_var.set(f"{source} · {when}\n{note}")
        else:
            self.fortune_note_var.set(f"{source} · {note}")

    # --------------------------------------------------------------- 展示层
    @staticmethod
    def set_text(widget, text):
        widget.configure(state="normal")
        widget.delete("1.0", "end")
        widget.insert("1.0", text)
        widget.configure(state="disabled")

    def render(self, data, full_text, kind="daily", row_id=None, today=False, ai_text=None):
        lines, moving = data["lines"], data["moving"]
        main_no = data["main_no"]
        _u, _l, main_name, judgment, _yao = dd.HEXAGRAMS[main_no - 1]
        symbol = chr(0x4DC0 + main_no - 1)

        self.draw_hexagram(lines, moving)
        self.hex_title.set(f"第{main_no}卦  {symbol} {main_name}")
        self.hex_judgment.set(f"卦辞：{judgment}")

        changed_no, mutual_no = data["changed_no"], data["mutual_no"]
        duan = dd.duan_info(data)
        parts = []
        if changed_no:
            cname = dd.HEXAGRAMS[changed_no - 1][2]
            parts.append(f"变卦：第{changed_no}卦 {cname}")
        else:
            parts.append("变卦：无（六爻皆静）")
        mname = dd.HEXAGRAMS[mutual_no - 1][2]
        parts.append(f"互卦：第{mutual_no}卦 {mname}")
        parts.append(f"动爻：{sum(moving)} 个" + ("（○阳动 / ×阴动）" if any(moving) else ""))
        parts.append(f"断法：{duan['decision']['method']}")
        self.other_var.set("\n".join(parts))

        toss_lines = []
        for i, toss in enumerate(data["tosses"]):
            toss_lines.append(
                f"  {dd.line_title(i, lines[i] == 1)}　{toss['faces']} = {toss['total']}　{toss['desc']}")
        self.set_text(self.toss_text, "\n".join(toss_lines))
        self.set_text(self.detail_text, full_text)
        self.set_text(self.advice_text, dd.generate_advice(data))
        # 建议页签随类型命名：所问之事为「因事建议」，每日一卦为「当日建议」
        try:
            self.notebook.tab(1, text="因事建议" if kind == "question" else "当日建议")
        except tk.TclError:
            pass
        self.current_data = data

        dt = data["datetime"]
        if ai_text is None:
            if row_id is not None:
                row = self.row_by_id(row_id, kind)
                ai_text = row[6] if row else ""
            else:
                ai_text = ""
        if not ai_text:
            ai_text = ("尚未生成 AI 解读，点击「生成解读」——将结合所问之事逐条解读此卦。"
                       if kind == "question"
                       else "尚未生成 AI 解读，点击「生成解读」调用本地模型。")
        self.set_text(self.ai_text_widget, ai_text)
        self.current_row_id = row_id
        self.current_kind = kind

        ts_str = dt.strftime("%Y-%m-%d %H:%M:%S") if hasattr(dt, "strftime") else str(dt)
        has_daily = self.daily_row_today() is not None
        kind_name = "每日一卦" if kind == "daily" else "所问之事"
        if today:
            self.status_var.set(f"今日已起每日卦 · {ts_str} · 明日零点后可再次起卦")
        else:
            self.status_var.set(f"正在查看{kind_name}卦象 · {ts_str}")
        self.daily_btn.configure(state=("disabled" if has_daily else "normal"))
        self.daily_hint_var.set("今日已起" if has_daily else "今日一次")
        # 所问之事的输入框与按钮始终保持可用，随时可再次占问
        self.question_text.configure(state="normal")
        self.question_btn.configure(state="normal")
        self.update_fortune(main_no, kind=kind, when=ts_str[5:16])
        self.ai_btn.configure(state="normal", text="生成解读")
        if kind == "question":
            self.ai_status_var.set("可结合所问之事，调用本地模型解读此卦")
        else:
            self.ai_status_var.set("可调用本地模型解读此卦")

    # --------------------------------------------------------------- 动作
    def cast_daily(self):
        """每日一卦：一天一次，无需输入所问之事。"""
        if getattr(self, "_casting", False):
            return
        if self.daily_row_today():
            messagebox.showinfo("每日一卦", "今天已经起过每日卦了，请明天再来。\n下方「所问之事」可随时占问，不受此限制。")
            self.load_today()
            return
        data = dd.compute_reading("")
        full_text = dd.format_reading(data)
        # 先播放抛铜钱动画，落定后再存档渲染
        self._play_cast(data, lambda: self._finish_daily_cast(data, full_text))

    def _finish_daily_cast(self, data, full_text):
        """动画结束后：保存每日卦并渲染界面。"""
        try:
            rid = self.save_reading(data, full_text, kind="daily")
        except sqlite3.IntegrityError:
            messagebox.showinfo("每日一卦", "今天已经起过每日卦了。")
            self.load_today()
            return
        self.render(data, full_text, kind="daily", row_id=rid, today=True, ai_text="")
        self.refresh_daily_list(select_id=rid)
        messagebox.showinfo("每日一卦完成",
                            f"今日卦象：{dd.HEXAGRAMS[data['main_no'] - 1][2]}\n"
                            "建议已生成，可查看「当日建议」或用本地模型生成 AI 解读。")

    def cast_question(self):
        """所问之事：根据输入框内容占问，不限次数，每次都存档。"""
        if getattr(self, "_casting", False):
            return
        question = self.question_text.get("1.0", "end").strip()
        if not question:
            messagebox.showinfo("所问之事", "请先在输入框中写下所问之事，再占问。\n若只想起今日卦，请点上方「每日一卦」。")
            self.question_text.focus_set()
            return
        data = dd.compute_reading(question)
        full_text = dd.format_reading(data)
        # 先播放抛铜钱动画，落定后再存档渲染（输入框内容在动画结束后清空）
        self._play_cast(data, lambda: self._finish_question_cast(data, full_text, question))

    def _finish_question_cast(self, data, full_text, question):
        """动画结束后：保存所问之事并渲染界面。"""
        rid = self.save_reading(data, full_text, kind="question")
        self.render(data, full_text, kind="question", row_id=rid, today=False, ai_text="")
        self.refresh_question_list(select_id=rid)
        self.question_text.delete("1.0", "end")  # 清空输入框，方便下一次占问
        messagebox.showinfo("占问完成",
                            f"所问：{question[:40]}{'…' if len(question) > 40 else ''}\n"
                            f"卦象：{dd.HEXAGRAMS[data['main_no'] - 1][2]}\n"
                            "本次卦象已存档，可在「所问之事」页签回看。")

    def copy_advice(self):
        text = self.advice_text.get("1.0", "end").strip()
        if not text or "将在起卦后生成" in text:
            messagebox.showinfo("提示", "还没有可复制的建议。")
            return
        self.root.clipboard_clear()
        self.root.clipboard_append(text)
        messagebox.showinfo("已复制", "建议已复制到剪贴板。")

    # ------------------------------------------------------------- AI 解读
    def refresh_models(self):
        cfg = ai.load_config()
        models = ai.list_models(cfg["base_url"])
        if models:
            self.model_combo.configure(values=models, state="readonly")
            self.model_var.set(cfg["model"] if cfg["model"] in models else models[0])
            self.ai_status_var.set(f"已连接本地模型服务，发现 {len(models)} 个模型")
        else:
            self.model_combo.configure(state="normal")
            self.model_var.set(cfg["model"])
            self.ai_status_var.set("未连接模型服务；请确认 Ollama 已启动，或在「设置」中修改地址")

    def generate_ai(self):
        data = self.current_data
        if data is None:
            messagebox.showinfo("提示", "请先起卦，或从「每日卦象」「所问之事」列表中选择一条记录。")
            return
        row_id = getattr(self, "current_row_id", None)
        if row_id is None:
            messagebox.showinfo("提示", "当前卦象尚未存档，无法保存解读。")
            return
        kind = getattr(self, "current_kind", "daily")
        model = self.model_var.get().strip()
        config = {"model": model} if model else None

        self.ai_btn.configure(state="disabled", text="生成中…")
        self.ai_status_var.set("正在请求本地模型，请稍候……")

        def worker():
            try:
                text = ai.interpret(
                    data, config,
                    progress=lambda msg: self.root.after(0, lambda m=msg: self.ai_status_var.set(m)),
                )
                self.root.after(0, lambda t=text: self.on_ai_done(t, row_id, kind))
            except Exception as exc:  # noqa: BLE001 - 需要把所有异常反馈到界面
                self.root.after(0, lambda e=str(exc): self.on_ai_error(e))

        threading.Thread(target=worker, daemon=True).start()

    def on_ai_done(self, text, row_id, kind="daily"):
        self.set_text(self.ai_text_widget, text)
        self.conn.execute(
            f"UPDATE {self._table(kind)} SET ai_text = ? WHERE id = ?", (text, row_id)
        )
        self.conn.commit()
        self.ai_btn.configure(state="normal", text="重新生成")
        self.ai_status_var.set("解读已生成并保存")

    def on_ai_error(self, err):
        self.ai_btn.configure(state="normal", text="生成解读")
        self.ai_status_var.set("生成失败")
        messagebox.showerror("AI 解读失败", err)

    def open_ai_settings(self):
        cfg = ai.load_config()
        win = tk.Toplevel(self.root)
        win.title("AI 模型设置")
        win.geometry("480x250")
        win.configure(bg=BG_PAPER)
        frame = ttk.Frame(win, padding=16)
        frame.pack(fill="both", expand=True)
        frame.columnconfigure(1, weight=1)

        fields = [
            ("服务地址", "base_url", cfg["base_url"]),
            ("模型名称", "model", cfg["model"]),
            ("温度", "temperature", str(cfg["temperature"])),
            ("超时(秒)", "timeout", str(cfg["timeout"])),
        ]
        vars_ = {}
        for row, (label, key, value) in enumerate(fields):
            ttk.Label(frame, text=label + "：").grid(row=row, column=0, sticky="w", pady=6)
            var = tk.StringVar(value=value)
            ttk.Entry(frame, textvariable=var, width=42).grid(row=row, column=1, sticky="ew", pady=6)
            vars_[key] = var

        def apply():
            try:
                new_cfg = {
                    "base_url": vars_["base_url"].get().strip() or "http://localhost:11434",
                    "model": vars_["model"].get().strip() or "qwen2.5-coder:7b",
                    "temperature": float(vars_["temperature"].get()),
                    "timeout": int(vars_["timeout"].get()),
                }
            except ValueError:
                messagebox.showerror("设置", "温度需为数字，超时需为整数。", parent=win)
                return
            ai.save_config(new_cfg)
            self.refresh_models()
            win.destroy()

        btn_frame = ttk.Frame(frame)
        btn_frame.grid(row=len(fields), column=0, columnspan=2, pady=14)
        ttk.Button(btn_frame, text="保存", command=apply).pack(side="left", padx=6)
        ttk.Button(btn_frame, text="取消", command=win.destroy).pack(side="left")
        center_window(win, self.root)

    def show_history(self):
        win = tk.Toplevel(self.root)
        win.title("历史卦象")
        win.geometry("760x470")
        win.configure(bg=BG_PAPER)

        cols = ("kind", "day", "time", "question", "main", "moving")
        frame = ttk.Frame(win, padding=12)
        frame.pack(fill="both", expand=True)
        tree = ttk.Treeview(frame, columns=cols, show="headings", height=16)
        headings = {
            "kind": ("类型", 84), "day": ("日期", 100), "time": ("起卦时间", 138),
            "question": ("所问之事", 190), "main": ("本卦", 122), "moving": ("动爻", 56),
        }
        for key, (label, width) in headings.items():
            tree.heading(key, text=label)
            tree.column(key, width=width, anchor="w")
        scrollbar = ttk.Scrollbar(frame, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=scrollbar.set)
        tree.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        def load_rows():
            """读取未删除的记录（所问之事过滤掉已删除的）。"""
            rows = []
            for kind in ("daily", "question"):
                q_col = "question" if kind == "question" else "''"
                alive = "WHERE deleted_at IS NULL" if kind == "question" else ""
                for rec in self.conn.execute(
                    f"SELECT id, day, created_at, {q_col}, main_name, moving_count "
                    f"FROM {self._table(kind)} {alive}"
                ):
                    rows.append((kind, *rec))
            rows.sort(key=lambda r: r[3], reverse=True)  # 按起卦时间倒序
            return rows

        def fill_tree():
            tree.delete(*tree.get_children())
            for kind, rid, day, created_at, question, main_name, moving_count in load_rows():
                kind_name = "每日卦" if kind == "daily" else "所问事"
                shown_q = question if (question or "").strip() else "—"
                tree.insert("", "end",
                            values=(kind_name, day, created_at, shown_q, main_name, moving_count),
                            iid=f"{kind}:{rid}")

        fill_tree()

        def on_double(_event):
            item = tree.focus()
            if not item:
                return
            kind, str_id = item.split(":", 1)
            rec = self.conn.execute(
                f"SELECT full_text FROM {self._table(kind)} WHERE id = ?", (int(str_id),)
            ).fetchone()
            if not rec:
                return
            vals = tree.item(item, "values")
            detail = tk.Toplevel(win)
            detail.title(f"卦象详情 · {vals[0]} {vals[1]} {vals[2]}")
            detail.geometry("760x640")
            txt = scrolledtext.ScrolledText(detail, font=FONT_BODY, bg=BG_CARD, fg=FG_SUB,
                                            wrap=tk.WORD, padx=12, pady=10, relief="flat")
            txt.pack(fill="both", expand=True)
            txt.insert("1.0", rec[0])
            txt.configure(state="disabled")
            center_window(detail, win)

        def refresh_history():
            """删除后重建历史窗口列表。"""
            fill_tree()

        def on_right_click(event):
            """右键菜单：仅「所问事」记录可删除。"""
            item = tree.identify_row(event.y)
            if not item:
                return
            tree.focus(item)
            tree.selection_set(item)
            kind, str_id = item.split(":", 1)
            menu = tk.Menu(win, tearoff=0)
            if kind == "question":
                menu.add_command(
                    label="删除这条所问之事",
                    command=lambda: delete_one(kind, int(str_id)),
                )
            else:
                menu.add_command(label="每日卦不可删除", state="disabled")
            menu.tk_popup(event.x_root, event.y_root)

        def delete_one(kind, rid):
            if kind != "question":
                return
            if not messagebox.askyesno(
                "确认删除",
                "确定删除这条所问之事记录吗？\n"
                "删除后列表与回看中不再显示，但仍会完整留存于本机，\n"
                "每日卦象不受影响。",
                parent=win,
            ):
                return
            self.archive_questions([rid], reason="历史窗口中删除")
            refresh_history()
            # 同步主界面的列表与当前显示
            self.refresh_question_list()
            if getattr(self, "current_kind", None) == "question" and getattr(self, "current_row_id", None) == rid:
                remaining = self.question_tree.get_children()
                if remaining:
                    item = remaining[0]
                    self.question_tree.focus(item)
                    self.question_tree.selection_set(item)
                    self._on_select(self.question_tree, "question")
                else:
                    self._clear_current_reading()

        top = ttk.Frame(win, padding=(12, 10, 12, 0))
        top.pack(fill="x", before=frame)
        ttk.Label(top, text="双击查看完整卦象 · 所问事记录可右键删除").pack(side="left")

        tree.bind("<Double-1>", on_double)
        tree.bind("<Button-3>", on_right_click)
        center_window(win, self.root)

    def _open_delete_log_file(self):
        """用系统默认程序打开文字日志（没有则先创建），便于核对完整删除历史。"""
        try:
            LOG_DIR.mkdir(parents=True, exist_ok=True)
            if not DELETE_LOG.exists():
                DELETE_LOG.write_text("", encoding="utf-8")
            if hasattr(os, "startfile"):
                os.startfile(str(DELETE_LOG))  # noqa: S606 - 桌面程序打开本机日志
            else:
                raise OSError
        except OSError:
            messagebox.showinfo("日志文件", f"日志文件位置：\n{DELETE_LOG}")

    def _hidden_delete_log(self, event=None):
        """隐藏入口：Ctrl+Shift+L 调出删除日志（界面上不显示任何入口）。"""
        self.show_delete_log()
        return "break"

    def show_delete_log(self):
        """删除日志：查看已从界面移除的所问之事（数据仍在库中，可恢复）。"""
        # 已打开则前置，避免重复开窗
        if self._delete_log_win is not None and self._delete_log_win.winfo_exists():
            self._delete_log_win.deiconify()
            self._delete_log_win.lift()
            self._delete_log_win.focus_force()
            return
        win = tk.Toplevel(self.root)
        win.title("删除日志 · 已删除的所问之事")
        win.geometry("880x540")
        win.configure(bg=BG_PAPER)
        self._delete_log_win = win

        head = ttk.Frame(win, padding=(16, 12, 16, 6))
        head.pack(fill="x")
        ttk.Label(head, text="删 除 日 志", style="Title.TLabel").pack(anchor="w")
        ttk.Label(head, text="删除只是从界面隐藏，记录仍完整保存在本机数据库中；"
                             "可在此查看全文或恢复。　（隐藏入口：Ctrl+Shift+L）",
                  style="Sub.TLabel").pack(anchor="w", pady=(2, 0))

        bar = ttk.Frame(win, padding=(16, 0, 16, 8))
        bar.pack(fill="x")
        ttk.Button(bar, text="恢复选中", width=9,
                   command=lambda: restore()).pack(side="left")
        ttk.Button(bar, text="打开日志文件",
                   command=self._open_delete_log_file).pack(side="left", padx=6)
        ttk.Button(bar, text="刷新", width=7, command=lambda: fill()).pack(side="left")
        ttk.Label(bar, text=str(DELETE_LOG), style="Sub.TLabel").pack(side="right")

        frame = ttk.Frame(win, padding=(16, 0, 16, 10))
        frame.pack(fill="both", expand=True)
        cols = ("deleted", "created", "question", "main", "moving", "reason")
        headings = {
            "deleted": ("删除时间", 145), "created": ("起卦时间", 145),
            "question": ("所问之事", 250), "main": ("本卦", 110),
            "moving": ("动爻", 50), "reason": ("原因", 90),
        }
        tree = ttk.Treeview(frame, columns=cols, show="headings", height=15)
        for key, (label, width) in headings.items():
            tree.heading(key, text=label)
            tree.column(key, width=width, anchor="w")
        sb = ttk.Scrollbar(frame, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=sb.set)
        tree.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")

        def fill():
            tree.delete(*tree.get_children())
            rows = self.conn.execute(
                "SELECT id, deleted_at, created_at, question, main_name, moving_count, "
                "deleted_reason FROM question_readings "
                "WHERE deleted_at IS NOT NULL ORDER BY deleted_at DESC"
            ).fetchall()
            for rid, deleted_at, created, question, main_name, moving, reason in rows:
                shown = (question or "").replace("\n", " ").strip() or "—"
                tree.insert("", "end", iid=str(rid),
                            values=(deleted_at, created, shown, main_name, moving, reason or ""))

        def show_text(rid):
            rec = self.conn.execute(
                "SELECT full_text FROM question_readings WHERE id = ?", (rid,)
            ).fetchone()
            if not rec:
                return
            detail = tk.Toplevel(win)
            detail.title("已删除记录 · 卦象详情")
            detail.geometry("760x620")
            txt = scrolledtext.ScrolledText(detail, font=FONT_BODY, bg=BG_CARD, fg=FG_SUB,
                                            wrap=tk.WORD, padx=12, pady=10, relief="flat")
            txt.pack(fill="both", expand=True)
            txt.insert("1.0", rec[0])
            txt.configure(state="disabled")
            center_window(detail, win)

        def restore(rids=None):
            ids = list(rids) if rids else [int(i) for i in tree.selection()]
            if not ids:
                messagebox.showinfo("恢复记录", "请先在日志中选中要恢复的记录。", parent=win)
                return
            now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            marks = ",".join("?" for _ in ids)
            self.conn.execute(
                f"UPDATE question_readings SET deleted_at = NULL, deleted_reason = '' "
                f"WHERE id IN ({marks})", ids
            )
            self.conn.commit()
            for rid in ids:
                log_event(f"{now}\t恢复 #{rid}\t记录已恢复到「所问之事」列表")
            fill()
            self.refresh_question_list()
            self.status_var.set(f"已恢复 {len(ids)} 条所问之事记录，可在「所问之事」页签查看")

        def on_right_click(event):
            item = tree.identify_row(event.y)
            if not item:
                return
            tree.focus(item)
            tree.selection_set(item)
            menu = tk.Menu(win, tearoff=0)
            menu.add_command(label="查看全文", command=lambda: show_text(int(item)))
            menu.add_command(label="恢复这条", command=lambda: restore([int(item)]))
            menu.tk_popup(event.x_root, event.y_root)

        def on_double(_event):
            item = tree.focus()
            if item:
                show_text(int(item))

        tree.bind("<Double-1>", on_double)
        tree.bind("<Button-3>", on_right_click)
        win.bind("<Escape>", lambda _e: win.destroy())
        fill()
        center_window(win, self.root)
        win.lift()
        win.focus_force()

    def on_close(self):
        try:
            self.conn.close()
        finally:
            self.root.destroy()


def main():
    root = tk.Tk()
    DivinationApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()

# -*- coding: utf-8 -*-
"""
生成文档里用的两张“舞台效果示意图”。

注意：这不是 Scratch 的真实截图，而是用**和项目完全相同的绘制规则**
（同样的迷宫、同样的格子坐标、同样的画笔颜色算法）离线渲染出来的，
用来让老师在不打开 Scratch 的情况下先看到大致效果。

Scratch 画笔的颜色换算（见 scratch-vm 的 pen 扩展）：
    色调 h = 颜色 × 360 / 100，饱和度 s = 饱和度 / 100，明度 v = 亮度 / 100

运行： python3 生成示意图.py       （需要 Pillow: pip install Pillow）
生成： 效果示意图-搜索中.png、效果示意图-完成.png
"""

import colorsys
import os
from collections import deque

from PIL import Image, ImageDraw, ImageFont

MAZE = ["00010000", "11010110", "00000010", "01111010",
        "00001000", "11101110", "00000010", "0111100E"]
ROWS = COLS = 8
CELL, ORIGIN_X, ORIGIN_Y = 24, -155, 84
SCALE = 2

FONT_PATHS = [
    "/usr/share/fonts/truetype/wqy/wqy-microhei.ttc",
    "/usr/share/fonts/truetype/droid/DroidSansFallbackFull.ttf",
]


def load_font(size):
    for p in FONT_PATHS:
        if os.path.exists(p):
            return ImageFont.truetype(p, size * SCALE)
    return ImageFont.load_default()


F_SMALL = load_font(9)
F_MID = load_font(10)


def cell_x(c):
    return ORIGIN_X + (c - 1) * CELL


def cell_y(r):
    return ORIGIN_Y - (r - 1) * CELL


def pen_hsv(color, sat=90, bri=95):
    h = (color % 100) * 360.0 / 100.0
    r, g, b = colorsys.hsv_to_rgb(h / 360.0, sat / 100.0, bri / 100.0)
    return (int(r * 255), int(g * 255), int(b * 255))


def simulate(stop_after=None):
    """跑一遍 BFS，返回 (上色记录, 队列快照, 最短路径, 最短步数)。"""
    dist = {(1, 1): 0}
    parent = {(1, 1): None}
    queue = deque([(1, 1)])
    painted = []
    exit_cell = None
    while queue:
        if stop_after is not None and len(painted) >= stop_after:
            break
        r, c = queue.popleft()
        painted.append(((r, c), dist[(r, c)]))
        if MAZE[r - 1][c - 1] == "E":
            exit_cell = (r, c)
            break
        for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            nr, nc = r + dr, c + dc
            if 1 <= nr <= ROWS and 1 <= nc <= COLS \
                    and MAZE[nr - 1][nc - 1] != "1" and (nr, nc) not in dist:
                dist[(nr, nc)] = dist[(r, c)] + 1
                parent[(nr, nc)] = (r, c)
                queue.append((nr, nc))

    path = []
    if exit_cell:
        cur = exit_cell
        while cur is not None:
            path.append(cur)
            cur = parent[cur]
        path.reverse()
    return painted, list(queue), path, (dist[exit_cell] if exit_cell else None)


class Stage:
    def __init__(self):
        self.img = Image.new("RGB", (480 * SCALE, 360 * SCALE), "white")
        self.d = ImageDraw.Draw(self.img)

    def px(self, x, y):
        return ((240 + x) * SCALE, (180 - y) * SCALE)

    def dot(self, x, y, size, color):
        cx, cy = self.px(x, y)
        r = size * SCALE / 2.0
        self.d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=color)

    def line(self, p1, p2, size, color):
        a, b = self.px(*p1), self.px(*p2)
        self.d.line([a, b], fill=color, width=int(size * SCALE))
        r = size * SCALE / 2.0
        for cx, cy in (a, b):
            self.d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=color)

    def rect(self, x, y, w, h, fill, outline=None, radius=4):
        self.d.rounded_rectangle(
            [x * SCALE, y * SCALE, (x + w) * SCALE, (y + h) * SCALE],
            radius=radius * SCALE, fill=fill, outline=outline, width=max(1, SCALE // 2))

    def text(self, x, y, s, font, fill="#575e75", anchor="la"):
        self.d.text((x * SCALE, y * SCALE), s, font=font, fill=fill, anchor=anchor)

    def draw_maze(self):
        for r in range(1, ROWS + 1):
            for c in range(1, COLS + 1):
                ch = MAZE[r - 1][c - 1]
                color = {"1": "#555f6b", "E": "#2ecc71"}.get(ch, "#dfe7f2")
                self.dot(cell_x(c), cell_y(r), 20, color)

    def draw_wave(self, painted):
        for (r, c), step in painted:
            self.dot(cell_x(c), cell_y(r), 14, pen_hsv(step * 6))

    def draw_path(self, path):
        for a, b in zip(path, path[1:]):
            self.line((cell_x(a[1]), cell_y(a[0])),
                      (cell_x(b[1]), cell_y(b[0])), 5, "#ff2d2d")

    def draw_cat(self, r, c):
        x, y = cell_x(c), cell_y(r)
        self.dot(x, y, 20, "#ffab19")
        for dx in (-3.5, 3.5):
            self.dot(x + dx, y + 2, 3.6, "#333333")

    def list_monitor(self, x, y, w, h, name, items):
        self.rect(x, y, w, h, "#ffffff", "#c7cbd6")
        self.rect(x, y, w, 18, "#e9eef4", "#c7cbd6")
        self.text(x + w / 2, y + 4, name, F_SMALL, "#3b4a5a", anchor="ma")
        row_y = y + 22
        for i, v in enumerate(items, 1):
            if row_y + 15 > y + h - 18:
                self.text(x + w / 2, row_y + 1, "…", F_SMALL, "#8a91a0", anchor="ma")
                break
            self.text(x + 7, row_y + 2, str(i), F_SMALL, "#8a91a0")
            self.rect(x + 22, row_y, w - 32, 13, "#ff8c1a")
            self.text(x + 22 + (w - 32) / 2, row_y + 1, str(v), F_SMALL, "#ffffff",
                      anchor="ma")
            row_y += 16
        self.text(x + w / 2, y + h - 14, "长度 %d" % len(items), F_SMALL, "#8a91a0",
                  anchor="ma")

    def var_monitor(self, x, y, name, value):
        w = 108
        self.rect(x, y, w, 20, "#e9eef4", "#c7cbd6")
        self.text(x + 8, y + 4, name, F_SMALL, "#3b4a5a")
        self.rect(x + w - 40, y + 3, 33, 14, "#ff8c1a")
        self.text(x + w - 23, y + 4, str(value), F_SMALL, "#ffffff", anchor="ma")

    def bubble(self, x, y, text):
        pad, w = 6, 132
        self.rect(x, y, w, 24, "#ffffff", "#c7cbd6", radius=8)
        self.text(x + pad, y + 6, text, F_MID, "#575e75")

    def save(self, name):
        out = os.path.join(os.path.dirname(os.path.abspath(__file__)), name)
        self.img.save(out)
        print("已生成:", out)


def render_searching():
    painted, queue, _, _ = simulate(stop_after=24)
    s = Stage()
    s.draw_maze()
    s.draw_wave(painted)
    (r, c), _ = painted[-1]
    s.draw_cat(r, c)
    s.list_monitor(268, 60, 100, 220, "队列行", [q[0] for q in queue])
    s.list_monitor(374, 60, 100, 220, "队列列", [q[1] for q in queue])
    s.var_monitor(5, 5, "最短步数", 0)
    s.bubble(120, 300, "我要用广度优先搜索找最短路！")
    s.save("效果示意图-搜索中.png")


def render_done():
    painted, queue, path, best = simulate()
    s = Stage()
    s.draw_maze()
    s.draw_wave(painted)
    s.draw_path(path)
    s.draw_cat(1, 1)
    s.list_monitor(268, 60, 100, 220, "队列行", [q[0] for q in queue])
    s.list_monitor(374, 60, 100, 220, "队列列", [q[1] for q in queue])
    s.var_monitor(5, 5, "最短步数", best)
    s.bubble(120, 300, "最短只要 %d 步！" % best)
    s.save("效果示意图-完成.png")
    print("最短步数:", best, " 出队上色格子数:", len(painted))


if __name__ == "__main__":
    render_searching()
    render_done()

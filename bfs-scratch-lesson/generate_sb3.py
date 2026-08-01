# -*- coding: utf-8 -*-
"""
生成一个可以直接在 Scratch（scratch.mit.edu）里打开的 .sb3 项目文件。

项目主题：小猫用“广度优先搜索（BFS）”走迷宫，并画出最短路径。
- 舞台上先画出一张 8x8 的迷宫（灰色是墙，浅色是路，绿色是出口）。
- 小猫用一个“队列”（两个列表 队列行 / 队列列 配合）一层一层地向外扩散，
  就像往水里丢石头荡开的波纹；每一格按“第几步到达”染上不同颜色。
- 找到出口后，顺着 来自行 / 来自列 记录的“我是从哪来的”倒着走回起点，
  用红线画出这条 **最短路径**。

与 DFS 的对比（同一张迷宫）：
- DFS：只探了 23 格，但找到的路要走 18 步（不是最短）。
- BFS：探了 34 格，找到的路只要 14 步（一定最短）。

运行： python3 generate_sb3.py
生成： 广度优先搜索走迷宫.sb3
"""

import json
import hashlib
import os
import zipfile
from collections import deque

# ---------------------------------------------------------------------------
# 迷宫数据（和 DFS 那一课用的是同一张图，方便对比）：
# '0' 是路， '1' 是墙， 'E' 是出口。起点在第 1 行第 1 列。
# ---------------------------------------------------------------------------
MAZE = [
    "00010000",
    "11010110",
    "00000010",
    "01111010",
    "00001000",
    "11101110",
    "00000010",
    "0111100E",
]
ROWS = len(MAZE)
COLS = len(MAZE[0])

# 画图参数（迷宫靠左摆，右边留出位置显示“队列”两个列表）
CELL = 24
ORIGIN_X = -155
ORIGIN_Y = 84


def bfs_reference():
    """用 Python 跑一遍同样的 BFS，返回（是否找到, 最短步数, 出队格子数）。"""
    dist = {(0, 0): 0}
    parent = {(0, 0): None}
    queue = deque([(0, 0)])
    popped = 0
    while queue:
        r, c = queue.popleft()
        popped += 1
        if MAZE[r][c] == "E":
            return True, dist[(r, c)], popped
        for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            nr, nc = r + dr, c + dc
            if 0 <= nr < ROWS and 0 <= nc < COLS and MAZE[nr][nc] != "1" \
                    and (nr, nc) not in dist:
                dist[(nr, nc)] = dist[(r, c)] + 1
                parent[(nr, nc)] = (r, c)
                queue.append((nr, nc))
    return False, -1, popped


# ---------------------------------------------------------------------------
# 一个很小的 Scratch 积木构造器
# ---------------------------------------------------------------------------
_counter = [0]


def nid():
    _counter[0] += 1
    return "b%03d" % _counter[0]


blocks = {}

# 各种数字输入槽对应的“影子积木”类型，和真正的 Scratch 保持一致
NUM = 4          # math_number
POSITIVE = 5     # math_positive_number
WHOLE = 6        # math_whole_number
INTEGER = 7      # math_integer


def _num_in(v, parent, shadow=NUM):
    """数字输入槽：v 可以是字面量，也可以是 ('B', id) 表示一个积木。"""
    if isinstance(v, tuple) and v[0] == "B":
        bid = v[1]
        blocks[bid]["parent"] = parent
        return [3, bid, [shadow, "0"]]
    return [1, [shadow, str(v)]]


def _text_in(v, parent):
    if isinstance(v, tuple) and v[0] == "B":
        bid = v[1]
        blocks[bid]["parent"] = parent
        return [3, bid, [10, ""]]
    return [1, [10, str(v)]]


def _bool_in(v, parent):
    bid = v[1]
    blocks[bid]["parent"] = parent
    return [2, bid]


def _color_in(hexstr):
    return [1, [9, hexstr]]


# ---- 汇报类积木（reporter / boolean），返回 ('B', id) ----

def variable(name, vid):
    bid = nid()
    blocks[bid] = {"opcode": "data_variable", "next": None, "parent": None,
                   "inputs": {}, "fields": {"VARIABLE": [name, vid]},
                   "shadow": False, "topLevel": False}
    return ("B", bid)


def arg(name):
    bid = nid()
    blocks[bid] = {"opcode": "argument_reporter_string_number", "next": None,
                   "parent": None, "inputs": {}, "fields": {"VALUE": [name, None]},
                   "shadow": False, "topLevel": False}
    return ("B", bid)


def _binop(opcode, n1, n2, a, b, numeric=True):
    bid = nid()
    inf = _num_in if numeric else _text_in
    blocks[bid] = {"opcode": opcode, "next": None, "parent": None,
                   "inputs": {n1: inf(a, bid), n2: inf(b, bid)},
                   "fields": {}, "shadow": False, "topLevel": False}
    return ("B", bid)


def op_add(a, b):
    return _binop("operator_add", "NUM1", "NUM2", a, b)


def op_sub(a, b):
    return _binop("operator_subtract", "NUM1", "NUM2", a, b)


def op_mul(a, b):
    return _binop("operator_multiply", "NUM1", "NUM2", a, b)


def op_eq(a, b):
    return _binop("operator_equals", "OPERAND1", "OPERAND2", a, b, numeric=False)


def op_gt(a, b):
    return _binop("operator_gt", "OPERAND1", "OPERAND2", a, b, numeric=False)


def op_lt(a, b):
    return _binop("operator_lt", "OPERAND1", "OPERAND2", a, b, numeric=False)


def op_join(a, b):
    return _binop("operator_join", "STRING1", "STRING2", a, b, numeric=False)


def op_and(a, b):
    bid = nid()
    blocks[bid] = {"opcode": "operator_and", "next": None, "parent": None,
                   "inputs": {"OPERAND1": _bool_in(a, bid), "OPERAND2": _bool_in(b, bid)},
                   "fields": {}, "shadow": False, "topLevel": False}
    return ("B", bid)


def op_or(a, b):
    bid = nid()
    blocks[bid] = {"opcode": "operator_or", "next": None, "parent": None,
                   "inputs": {"OPERAND1": _bool_in(a, bid), "OPERAND2": _bool_in(b, bid)},
                   "fields": {}, "shadow": False, "topLevel": False}
    return ("B", bid)


def op_not(a):
    bid = nid()
    blocks[bid] = {"opcode": "operator_not", "next": None, "parent": None,
                   "inputs": {"OPERAND": _bool_in(a, bid)},
                   "fields": {}, "shadow": False, "topLevel": False}
    return ("B", bid)


def letter_of(index, string):
    bid = nid()
    blocks[bid] = {"opcode": "operator_letter_of", "next": None, "parent": None,
                   "inputs": {"LETTER": _num_in(index, bid, WHOLE),
                              "STRING": _text_in(string, bid)},
                   "fields": {}, "shadow": False, "topLevel": False}
    return ("B", bid)


def item_of(index, listname, listid):
    bid = nid()
    blocks[bid] = {"opcode": "data_itemoflist", "next": None, "parent": None,
                   "inputs": {"INDEX": _num_in(index, bid, INTEGER)},
                   "fields": {"LIST": [listname, listid]},
                   "shadow": False, "topLevel": False}
    return ("B", bid)


def length_of_list(listname, listid):
    bid = nid()
    blocks[bid] = {"opcode": "data_lengthoflist", "next": None, "parent": None,
                   "inputs": {}, "fields": {"LIST": [listname, listid]},
                   "shadow": False, "topLevel": False}
    return ("B", bid)


# ---- 指令类积木（stack），返回 id 字符串 ----

def stmt(opcode, inputs=None, fields=None, mutation=None):
    bid = nid()
    blocks[bid] = {"opcode": opcode, "next": None, "parent": None,
                   "inputs": inputs or {}, "fields": fields or {},
                   "shadow": False, "topLevel": False}
    if mutation:
        blocks[bid]["mutation"] = mutation
    return bid


def set_var(name, vid, value):
    bid = stmt("data_setvariableto", fields={"VARIABLE": [name, vid]})
    blocks[bid]["inputs"]["VALUE"] = _text_in(value, bid)
    return bid


def change_var(name, vid, value):
    bid = stmt("data_changevariableby", fields={"VARIABLE": [name, vid]})
    blocks[bid]["inputs"]["VALUE"] = _num_in(value, bid)
    return bid


def replace_item(listname, listid, index, item):
    bid = stmt("data_replaceitemoflist", fields={"LIST": [listname, listid]})
    blocks[bid]["inputs"]["INDEX"] = _num_in(index, bid, INTEGER)
    blocks[bid]["inputs"]["ITEM"] = _text_in(item, bid)
    return bid


def delete_item(listname, listid, index):
    bid = stmt("data_deleteoflist", fields={"LIST": [listname, listid]})
    blocks[bid]["inputs"]["INDEX"] = _num_in(index, bid, INTEGER)
    return bid


def delete_all(listname, listid):
    return stmt("data_deletealloflist", fields={"LIST": [listname, listid]})


def add_to_list(listname, listid, item):
    bid = stmt("data_addtolist", fields={"LIST": [listname, listid]})
    blocks[bid]["inputs"]["ITEM"] = _text_in(item, bid)
    return bid


def wait(sec):
    bid = stmt("control_wait")
    blocks[bid]["inputs"]["DURATION"] = _num_in(sec, bid, POSITIVE)
    return bid


def gotoxy(x, y):
    bid = stmt("motion_gotoxy")
    blocks[bid]["inputs"]["X"] = _num_in(x, bid)
    blocks[bid]["inputs"]["Y"] = _num_in(y, bid)
    return bid


def say(msg):
    bid = stmt("looks_say")
    blocks[bid]["inputs"]["MESSAGE"] = _text_in(msg, bid)
    return bid


def stop_this_script():
    return stmt("control_stop", fields={"STOP_OPTION": ["this script", None]},
                mutation={"tagName": "mutation", "children": [], "hasnext": "false"})


def pen(opcode):
    return stmt(opcode)


def pen_color(hexstr):
    bid = stmt("pen_setPenColorToColor")
    blocks[bid]["inputs"]["COLOR"] = _color_in(hexstr)
    return bid


def pen_color_param(param, value):
    """将笔的[颜色/饱和度/亮度/透明度]设为 (值)"""
    bid = stmt("pen_setPenColorParamTo")
    menu = nid()
    blocks[menu] = {"opcode": "pen_menu_colorParam", "next": None, "parent": bid,
                    "inputs": {}, "fields": {"colorParam": [param, None]},
                    "shadow": True, "topLevel": False}
    blocks[bid]["inputs"]["COLOR_PARAM"] = [1, menu]
    blocks[bid]["inputs"]["VALUE"] = _num_in(value, bid)
    return bid


def pen_size(v):
    bid = stmt("pen_setPenSizeTo")
    blocks[bid]["inputs"]["SIZE"] = _num_in(v, bid)
    return bid


def link(seq):
    """把一串指令积木首尾相连，返回 (第一个 id, 最后一个 id)。"""
    seq = [s for s in seq if s]
    for i, b in enumerate(seq):
        blocks[b]["next"] = seq[i + 1] if i + 1 < len(seq) else None
        blocks[b]["parent"] = seq[i - 1] if i > 0 else None
    return seq[0], seq[-1]


def if_then(cond, body_seq):
    bid = stmt("control_if")
    first, _ = link(body_seq)
    blocks[first]["parent"] = bid
    blocks[bid]["inputs"]["CONDITION"] = _bool_in(cond, bid)
    blocks[bid]["inputs"]["SUBSTACK"] = [2, first]
    return bid


def if_else(cond, then_seq, else_seq):
    bid = stmt("control_if_else")
    f1, _ = link(then_seq)
    f2, _ = link(else_seq)
    blocks[f1]["parent"] = bid
    blocks[f2]["parent"] = bid
    blocks[bid]["inputs"]["CONDITION"] = _bool_in(cond, bid)
    blocks[bid]["inputs"]["SUBSTACK"] = [2, f1]
    blocks[bid]["inputs"]["SUBSTACK2"] = [2, f2]
    return bid


def repeat(times, body_seq):
    bid = stmt("control_repeat")
    first, _ = link(body_seq)
    blocks[first]["parent"] = bid
    blocks[bid]["inputs"]["TIMES"] = _num_in(times, bid, WHOLE)
    blocks[bid]["inputs"]["SUBSTACK"] = [2, first]
    return bid


def repeat_until(cond, body_seq):
    bid = stmt("control_repeat_until")
    first, _ = link(body_seq)
    blocks[first]["parent"] = bid
    blocks[bid]["inputs"]["CONDITION"] = _bool_in(cond, bid)
    blocks[bid]["inputs"]["SUBSTACK"] = [2, first]
    return bid


# ---------------------------------------------------------------------------
# 变量 / 列表
# ---------------------------------------------------------------------------
VARS = {
    "找到终点": ("v_found", 0),
    "行数": ("v_rows", ROWS),
    "列数": ("v_cols", COLS),
    "格子大小": ("v_cell", CELL),
    "起点X": ("v_ox", ORIGIN_X),
    "起点Y": ("v_oy", ORIGIN_Y),
    "当前行": ("v_cr", 0),
    "当前列": ("v_cc", 0),
    "出口行": ("v_er", 0),
    "出口列": ("v_ec", 0),
    "最短步数": ("v_best", 0),
    "路径行": ("v_pr", 0),
    "路径列": ("v_pc", 0),
    "临时行": ("v_tr", 0),
    "临时列": ("v_tc", 0),
    "画行": ("v_dr", 0),
    "画列": ("v_dc", 0),
    "当前字符": ("v_ch", ""),
}

L_MAZE = ("迷宫", "l_maze")
L_VISITED = ("已访问", "l_visited")
L_QROW = ("队列行", "l_qrow")
L_QCOL = ("队列列", "l_qcol")
L_FROMROW = ("来自行", "l_fromrow")
L_FROMCOL = ("来自列", "l_fromcol")
L_STEPS = ("步数", "l_steps")


def V(name):
    return variable(name, VARS[name][0])


def cell_x(col_val):
    return op_add(V("起点X"), op_mul(op_sub(col_val, 1), V("格子大小")))


def cell_y(row_val):
    return op_sub(V("起点Y"), op_mul(op_sub(row_val, 1), V("格子大小")))


def pos(row_val, col_val):
    """把 (行, 列) 换算成列表里的第几项： (行-1)*列数 + 列"""
    return op_add(op_mul(op_sub(row_val, 1), V("列数")), col_val)


def maze_char(row_val, col_val):
    return letter_of(col_val, item_of(row_val, *L_MAZE))


def _define(proccode, argnames, warp, body_seq, x, y):
    """创建一个自制积木的定义，返回定义积木的 id。"""
    proto = nid()
    definition = nid()
    first, _ = link(body_seq)

    argids = ["arg_%s_%d" % (proccode.split()[0], i) for i in range(len(argnames))]
    inputs = {}
    for aid, aname in zip(argids, argnames):
        sh = nid()
        blocks[sh] = {"opcode": "argument_reporter_string_number", "next": None,
                      "parent": proto, "inputs": {}, "fields": {"VALUE": [aname, None]},
                      "shadow": True, "topLevel": False}
        inputs[aid] = [1, sh]

    blocks[definition] = {"opcode": "procedures_definition", "next": first, "parent": None,
                          "inputs": {"custom_block": [1, proto]}, "fields": {},
                          "shadow": False, "topLevel": True, "x": x, "y": y}
    blocks[first]["parent"] = definition
    blocks[proto] = {
        "opcode": "procedures_prototype", "next": None, "parent": definition,
        "inputs": inputs, "fields": {}, "shadow": True, "topLevel": False,
        "mutation": {"tagName": "mutation", "children": [], "proccode": proccode,
                     "argumentids": json.dumps(argids),
                     "argumentnames": json.dumps(argnames, ensure_ascii=False),
                     "argumentdefaults": json.dumps(["1"] * len(argnames)),
                     "warp": "true" if warp else "false"},
    }
    return definition, argids


def _call(proccode, argids, args, warp):
    bid = stmt("procedures_call",
               mutation={"tagName": "mutation", "children": [], "proccode": proccode,
                         "argumentids": json.dumps(argids),
                         "warp": "true" if warp else "false"})
    for aid, val in zip(argids, args):
        blocks[bid]["inputs"][aid] = _num_in(val, bid)
    return bid


# ===========================================================================
# 自制积木一：重置数据
# ===========================================================================
PC_RESET = "重置数据"


def build_reset():
    body = [
        delete_all(*L_VISITED),
        delete_all(*L_QROW),
        delete_all(*L_QCOL),
        delete_all(*L_FROMROW),
        delete_all(*L_FROMCOL),
        delete_all(*L_STEPS),
        repeat(op_mul(V("行数"), V("列数")), [
            add_to_list(*L_VISITED, "0"),
            add_to_list(*L_FROMROW, "0"),
            add_to_list(*L_FROMCOL, "0"),
            add_to_list(*L_STEPS, "0"),
        ]),
    ]
    return _define(PC_RESET, [], True, body, 40, 40)


# ===========================================================================
# 自制积木二：画迷宫
# ===========================================================================
PC_DRAW = "画迷宫"


def build_draw_maze():
    body = [
        set_var("画行", VARS["画行"][0], 0),
        repeat(V("行数"), [
            change_var("画行", VARS["画行"][0], 1),
            set_var("画列", VARS["画列"][0], 0),
            repeat(V("列数"), [
                change_var("画列", VARS["画列"][0], 1),
                set_var("当前字符", VARS["当前字符"][0], maze_char(V("画行"), V("画列"))),
                pen_color("#dfe7f2"),
                if_then(op_eq(V("当前字符"), "1"), [pen_color("#555f6b")]),
                if_then(op_eq(V("当前字符"), "E"), [pen_color("#2ecc71")]),
                pen("pen_penUp"),
                gotoxy(cell_x(V("画列")), cell_y(V("画行"))),
                pen_size(20),
                pen("pen_penDown"),
                pen("pen_penUp"),
            ]),
        ]),
    ]
    return _define(PC_DRAW, [], True, body, 40, 240)


# ===========================================================================
# 自制积木三：尝试入队 (行) (列) (父行) (父列)
#   —— BFS 的“把邻居请进队伍排队”
# ===========================================================================
PC_PUSH = "尝试入队 %n %n %n %n"


def build_push():
    r = lambda: arg("行")
    c = lambda: arg("列")
    pr = lambda: arg("父行")
    pc = lambda: arg("父列")

    body = [
        # 出界就不排队
        if_then(op_or(op_or(op_lt(r(), 1), op_gt(r(), V("行数"))),
                      op_or(op_lt(c(), 1), op_gt(c(), V("列数")))),
                [stop_this_script()]),
        # 是墙就不排队
        if_then(op_eq(maze_char(r(), c()), "1"), [stop_this_script()]),
        # 已经排过队/来过了，就不重复排队（非常重要！）
        if_then(op_eq(item_of(pos(r(), c()), *L_VISITED), "1"), [stop_this_script()]),

        # 做记号 + 记下“我是从哪来的” + 记下“这是第几步”
        replace_item(*L_VISITED, pos(r(), c()), "1"),
        replace_item(*L_FROMROW, pos(r(), c()), pr()),
        replace_item(*L_FROMCOL, pos(r(), c()), pc()),
        replace_item(*L_STEPS, pos(r(), c()),
                     op_add(item_of(pos(pr(), pc()), *L_STEPS), 1)),
        # 排到队伍最后面
        add_to_list(*L_QROW, r()),
        add_to_list(*L_QCOL, c()),
    ]
    return _define(PC_PUSH, ["行", "列", "父行", "父列"], True, body, 40, 470)


# ===========================================================================
# 自制积木四：广度优先搜索（主循环）
# ===========================================================================
PC_BFS = "广度优先搜索"


def build_bfs(push_argids):
    cr = lambda: V("当前行")
    cc = lambda: V("当前列")

    body = [
        # 起点先做记号、第 0 步、排进队伍
        replace_item(*L_VISITED, pos(1, 1), "1"),
        replace_item(*L_STEPS, pos(1, 1), "0"),
        add_to_list(*L_QROW, "1"),
        add_to_list(*L_QCOL, "1"),

        repeat_until(op_or(op_eq(length_of_list(*L_QROW), 0), op_eq(V("找到终点"), 1)), [
            # 队头出队
            set_var("当前行", VARS["当前行"][0], item_of(1, *L_QROW)),
            set_var("当前列", VARS["当前列"][0], item_of(1, *L_QCOL)),
            delete_item(*L_QROW, 1),
            delete_item(*L_QCOL, 1),

            # 按“第几步到达”染色，形成一圈圈的波纹
            pen("pen_penUp"),
            gotoxy(cell_x(cc()), cell_y(cr())),
            pen_color_param("color", op_mul(item_of(pos(cr(), cc()), *L_STEPS), 6)),
            pen_size(14),
            pen("pen_penDown"),
            pen("pen_penUp"),
            wait(0.08),

            if_else(op_eq(maze_char(cr(), cc()), "E"),
                    [
                        set_var("找到终点", VARS["找到终点"][0], 1),
                        set_var("出口行", VARS["出口行"][0], cr()),
                        set_var("出口列", VARS["出口列"][0], cc()),
                        set_var("最短步数", VARS["最短步数"][0],
                                item_of(pos(cr(), cc()), *L_STEPS)),
                    ],
                    [
                        _call(PC_PUSH, push_argids, [op_sub(cr(), 1), cc(), cr(), cc()], True),
                        _call(PC_PUSH, push_argids, [op_add(cr(), 1), cc(), cr(), cc()], True),
                        _call(PC_PUSH, push_argids, [cr(), op_sub(cc(), 1), cr(), cc()], True),
                        _call(PC_PUSH, push_argids, [cr(), op_add(cc(), 1), cr(), cc()], True),
                    ]),
        ]),
    ]
    return _define(PC_BFS, [], False, body, 520, 40)


# ===========================================================================
# 自制积木五：画最短路径（从出口顺着“来自”倒着走回起点）
# ===========================================================================
PC_PATH = "画最短路径"


def build_path():
    pr = lambda: V("路径行")
    pc = lambda: V("路径列")

    body = [
        pen("pen_penUp"),
        pen_color("#ff2d2d"),
        pen_size(5),
        set_var("路径行", VARS["路径行"][0], V("出口行")),
        set_var("路径列", VARS["路径列"][0], V("出口列")),
        gotoxy(cell_x(pc()), cell_y(pr())),
        pen("pen_penDown"),
        repeat_until(op_and(op_eq(pr(), 1), op_eq(pc(), 1)), [
            set_var("临时行", VARS["临时行"][0], item_of(pos(pr(), pc()), *L_FROMROW)),
            set_var("临时列", VARS["临时列"][0], item_of(pos(pr(), pc()), *L_FROMCOL)),
            set_var("路径行", VARS["路径行"][0], V("临时行")),
            set_var("路径列", VARS["路径列"][0], V("临时列")),
            gotoxy(cell_x(pc()), cell_y(pr())),
            wait(0.1),
        ]),
        pen("pen_penUp"),
    ]
    return _define(PC_PATH, [], False, body, 520, 560)


# ===========================================================================
# 主脚本：当绿旗被点击
# ===========================================================================
def build_main(bfs_argids, path_argids, reset_argids, draw_argids):
    hat = nid()
    body = [
        pen("pen_clear"),
        set_var("找到终点", VARS["找到终点"][0], 0),
        set_var("最短步数", VARS["最短步数"][0], 0),
        set_var("行数", VARS["行数"][0], ROWS),
        set_var("列数", VARS["列数"][0], COLS),
        set_var("格子大小", VARS["格子大小"][0], CELL),
        set_var("起点X", VARS["起点X"][0], ORIGIN_X),
        set_var("起点Y", VARS["起点Y"][0], ORIGIN_Y),
        _call(PC_RESET, reset_argids, [], True),
        _call(PC_DRAW, draw_argids, [], True),
        # 波纹用的画笔：先定一个基准色，再单独调“饱和度/亮度”，
        # 之后每一格只改“颜色”这一项，就能画出彩虹一样的一圈圈
        pen_color("#ff9500"),
        pen_color_param("saturation", 90),
        pen_color_param("brightness", 95),
        pen_color_param("transparency", 0),
        pen("pen_penUp"),
        gotoxy(cell_x(1), cell_y(1)),
        say("我要用广度优先搜索找最短路！"),
        _call(PC_BFS, bfs_argids, [], False),
        if_then(op_eq(V("找到终点"), 1), [
            _call(PC_PATH, path_argids, [], False),
            say(op_join("最短只要 ", op_join(V("最短步数"), " 步！"))),
        ]),
        if_then(op_eq(V("找到终点"), 0), [say("这张迷宫走不通～")]),
    ]
    first, _ = link(body)
    blocks[hat] = {"opcode": "event_whenflagclicked", "next": first, "parent": None,
                   "inputs": {}, "fields": {}, "shadow": False, "topLevel": True,
                   "x": 1020, "y": 40}
    blocks[first]["parent"] = hat
    return hat


# ===========================================================================
# 资源文件（SVG 造型）
# ===========================================================================
BACKDROP_SVG = (
    '<svg xmlns="http://www.w3.org/2000/svg" width="480" height="360" '
    'viewBox="0 0 480 360"><rect width="480" height="360" fill="#ffffff"/></svg>'
)
EXPLORER_SVG = (
    '<svg xmlns="http://www.w3.org/2000/svg" width="26" height="26" '
    'viewBox="0 0 26 26"><circle cx="13" cy="13" r="10" fill="#ffab19" '
    'stroke="#cf8b17" stroke-width="2"/><circle cx="9.5" cy="11" r="1.8" fill="#333"/>'
    '<circle cx="16.5" cy="11" r="1.8" fill="#333"/>'
    '<path d="M9 16.5 Q13 20 17 16.5" stroke="#333" stroke-width="1.4" fill="none"/></svg>'
)


def md5_of(text):
    return hashlib.md5(text.encode("utf-8")).hexdigest()


def costume(name, svg, cx, cy):
    m = md5_of(svg)
    return {
        "assetId": m, "name": name, "bitmapResolution": 1,
        "md5ext": m + ".svg", "dataFormat": "svg",
        "rotationCenterX": cx, "rotationCenterY": cy,
    }, (m + ".svg", svg)


# ===========================================================================
# 舞台上的监视器（让学生亲眼看到“队列”怎么进怎么出）
# ===========================================================================
def build_monitors():
    return [
        {"id": VARS["最短步数"][0], "mode": "default", "opcode": "data_variable",
         "params": {"VARIABLE": "最短步数"}, "spriteName": None, "value": 0,
         "width": 0, "height": 0, "x": 5, "y": 5, "visible": True,
         "sliderMin": 0, "sliderMax": 100, "isDiscrete": True},
        {"id": L_QROW[1], "mode": "list", "opcode": "data_listcontents",
         "params": {"LIST": L_QROW[0]}, "spriteName": None, "value": [],
         "width": 100, "height": 220, "x": 268, "y": 60, "visible": True},
        {"id": L_QCOL[1], "mode": "list", "opcode": "data_listcontents",
         "params": {"LIST": L_QCOL[0]}, "spriteName": None, "value": [],
         "width": 100, "height": 220, "x": 374, "y": 60, "visible": True},
    ]


# ===========================================================================
# 组装 project.json
# ===========================================================================
def build_project():
    found, best, popped = bfs_reference()
    if not found:
        raise SystemExit("迷宫走不通，请修改 MAZE 后再生成！")

    _, reset_args = build_reset()
    _, draw_args = build_draw_maze()
    _, push_args = build_push()
    _, bfs_args = build_bfs(push_args)
    _, path_args = build_path()
    build_main(bfs_args, path_args, reset_args, draw_args)

    stage_variables = {vid: [name, val] for name, (vid, val) in VARS.items()}
    stage_lists = {
        L_MAZE[1]: [L_MAZE[0], list(MAZE)],
        L_VISITED[1]: [L_VISITED[0], ["0"] * (ROWS * COLS)],
        L_QROW[1]: [L_QROW[0], []],
        L_QCOL[1]: [L_QCOL[0], []],
        L_FROMROW[1]: [L_FROMROW[0], ["0"] * (ROWS * COLS)],
        L_FROMCOL[1]: [L_FROMCOL[0], ["0"] * (ROWS * COLS)],
        L_STEPS[1]: [L_STEPS[0], ["0"] * (ROWS * COLS)],
    }

    backdrop, backdrop_file = costume("背景", BACKDROP_SVG, 240, 180)
    explorer, explorer_file = costume("小猫", EXPLORER_SVG, 13, 13)

    stage = {
        "isStage": True, "name": "Stage", "variables": stage_variables,
        "lists": stage_lists, "broadcasts": {}, "blocks": {}, "comments": {},
        "currentCostume": 0, "costumes": [backdrop], "sounds": [], "volume": 100,
        "layerOrder": 0, "tempo": 60, "videoTransparency": 50, "videoState": "off",
        "textToSpeechLanguage": None,
    }
    sprite = {
        "isStage": False, "name": "探险家", "variables": {}, "lists": {},
        "broadcasts": {}, "blocks": blocks, "comments": {}, "currentCostume": 0,
        "costumes": [explorer], "sounds": [], "volume": 100, "layerOrder": 1,
        "visible": True, "x": ORIGIN_X, "y": ORIGIN_Y, "size": 100, "direction": 90,
        "draggable": False, "rotationStyle": "all around",
    }

    project = {
        "targets": [stage, sprite],
        "monitors": build_monitors(),
        "extensions": ["pen"],
        "meta": {"semver": "3.0.0", "vm": "0.2.0", "agent": "bfs-lesson-generator"},
    }
    return project, [backdrop_file, explorer_file], best, popped


def main():
    project, asset_files, best, popped = build_project()
    out_dir = os.path.dirname(os.path.abspath(__file__))
    sb3_path = os.path.join(out_dir, "广度优先搜索走迷宫.sb3")

    # 用固定的时间戳打包，保证每次生成的 .sb3 一模一样（否则 git 里会出现无意义的改动）
    def entry(name):
        info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
        info.compress_type = zipfile.ZIP_DEFLATED
        return info

    with zipfile.ZipFile(sb3_path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr(entry("project.json"), json.dumps(project, ensure_ascii=False))
        for fname, data in asset_files:
            z.writestr(entry(fname), data)

    print("已生成:", sb3_path)
    print("积木数量:", len(blocks))
    print("参考答案 -> 最短步数:", best, " 出队格子数:", popped)


if __name__ == "__main__":
    main()

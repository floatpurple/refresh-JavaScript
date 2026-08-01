# -*- coding: utf-8 -*-
"""
生成一个可以直接在 Scratch（scratch.mit.edu）里打开的 .sb3 项目文件。

项目主题：小猫用“深度优先搜索（DFS）”走迷宫。
- 舞台上先画出一张 8x8 的迷宫（灰色是墙，浅色是路，绿色是出口）。
- 小猫从左上角出发，用一条会“递归调用自己”的自制积木《深度优先 行 列》，
  一条路走到底，走不通就原路返回（回溯），直到找到出口。
- 画笔会把小猫走过的路线画成红线，回溯时也会画出来，方便学生观察 DFS 的过程。

运行： python3 generate_sb3.py
生成： 深度优先搜索走迷宫.sb3
"""

import json
import hashlib
import os
import zipfile

# ---------------------------------------------------------------------------
# 迷宫数据： '0' 是路， '1' 是墙， 'E' 是出口。起点在 (1,1)。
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


def check_solvable():
    """用和 Scratch 里一样的顺序（上下左右）做一次 DFS，确认迷宫能走通。"""
    visited = [[False] * COLS for _ in range(ROWS)]
    found = [False]

    def dfs(r, c):
        if r < 0 or r >= ROWS or c < 0 or c >= COLS:
            return
        if MAZE[r][c] == "1" or visited[r][c] or found[0]:
            return
        visited[r][c] = True
        if MAZE[r][c] == "E":
            found[0] = True
            return
        dfs(r - 1, c)
        dfs(r + 1, c)
        dfs(r, c - 1)
        dfs(r, c + 1)

    dfs(0, 0)
    return found[0]


# ---------------------------------------------------------------------------
# 一个很小的 Scratch 积木构造器
# ---------------------------------------------------------------------------
_counter = [0]


def nid():
    _counter[0] += 1
    return "b%03d" % _counter[0]


blocks = {}


def _num_in(v, parent):
    """数字输入槽：v 可以是字面量，也可以是 ('B', id) 表示一个积木。"""
    if isinstance(v, tuple) and v[0] == "B":
        bid = v[1]
        blocks[bid]["parent"] = parent
        return [3, bid, [4, "0"]]
    return [1, [4, str(v)]]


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
                   "inputs": {"LETTER": _num_in(index, bid), "STRING": _text_in(string, bid)},
                   "fields": {}, "shadow": False, "topLevel": False}
    return ("B", bid)


def item_of(index, listname, listid):
    bid = nid()
    blocks[bid] = {"opcode": "data_itemoflist", "next": None, "parent": None,
                   "inputs": {"INDEX": _num_in(index, bid)},
                   "fields": {"LIST": [listname, listid]},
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
    blocks[bid]["inputs"]["INDEX"] = _num_in(index, bid)
    blocks[bid]["inputs"]["ITEM"] = _text_in(item, bid)
    return bid


def delete_all(listname, listid):
    return stmt("data_deletealloflist", fields={"LIST": [listname, listid]})


def add_to_list(listname, listid, item):
    bid = stmt("data_addtolist", fields={"LIST": [listname, listid]})
    blocks[bid]["inputs"]["ITEM"] = _text_in(item, bid)
    return bid


def wait(sec):
    bid = stmt("control_wait")
    blocks[bid]["inputs"]["DURATION"] = _num_in(sec, bid)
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
    first, last = link(body_seq)
    blocks[first]["parent"] = bid
    blocks[bid]["inputs"]["CONDITION"] = _bool_in(cond, bid)
    blocks[bid]["inputs"]["SUBSTACK"] = [2, first]
    return bid


def repeat(times, body_seq):
    bid = stmt("control_repeat")
    first, last = link(body_seq)
    blocks[first]["parent"] = bid
    blocks[bid]["inputs"]["TIMES"] = _num_in(times, bid)
    blocks[bid]["inputs"]["SUBSTACK"] = [2, first]
    return bid


# ---------------------------------------------------------------------------
# 变量 / 列表 的 id
# ---------------------------------------------------------------------------
VARS = {
    "找到终点": ("v_found", 0),
    "列数": ("v_cols", COLS),
    "行数": ("v_rows", ROWS),
    "格子大小": ("v_cell", 30),
    "起点X": ("v_ox", -105),
    "起点Y": ("v_oy", 105),
    "画行": ("v_dr", 0),
    "画列": ("v_dc", 0),
    "当前字符": ("v_ch", ""),
}
LIST_MAZE = ("迷宫", "l_maze")
LIST_VISITED = ("已访问", "l_visited")


def V(name):
    return variable(name, VARS[name][0])


# 每个格子中心坐标： x = 起点X + (列-1)*格子大小 ; y = 起点Y - (行-1)*格子大小
def cell_x(col_val):
    return op_add(V("起点X"), op_mul(op_sub(col_val, 1), V("格子大小")))


def cell_y(row_val):
    return op_sub(V("起点Y"), op_mul(op_sub(row_val, 1), V("格子大小")))


# 已访问列表里的下标： (行-1)*列数 + 列
def visited_index(row_val, col_val):
    return op_add(op_mul(op_sub(row_val, 1), V("列数")), col_val)


# 迷宫里 (行,列) 那个字符
def maze_char(row_val, col_val):
    return letter_of(col_val, item_of(row_val, *LIST_MAZE))


# ===========================================================================
# 自制积木一：重置已访问（把“已访问”列表清空，再填满 行数*列数 个 "0"）
# ===========================================================================
def build_reset():
    proto = nid()
    definition = nid()
    body = link([
        delete_all(*LIST_VISITED),
        repeat(op_mul(V("行数"), V("列数")), [add_to_list(*LIST_VISITED, "0")]),
    ])
    blocks[definition] = {
        "opcode": "procedures_definition", "next": body[0], "parent": None,
        "inputs": {"custom_block": [1, proto]}, "fields": {},
        "shadow": False, "topLevel": True, "x": 40, "y": 40,
    }
    blocks[body[0]]["parent"] = definition
    blocks[proto] = {
        "opcode": "procedures_prototype", "next": None, "parent": definition,
        "inputs": {}, "fields": {}, "shadow": True, "topLevel": False,
        "mutation": {"tagName": "mutation", "children": [], "proccode": "重置已访问",
                     "argumentids": "[]", "argumentnames": "[]",
                     "argumentdefaults": "[]", "warp": "true"},
    }
    return definition


def call_reset():
    return stmt("procedures_call",
                mutation={"tagName": "mutation", "children": [], "proccode": "重置已访问",
                          "argumentids": "[]", "warp": "true"})


# ===========================================================================
# 自制积木二：画迷宫（把整张迷宫画到舞台上）
# ===========================================================================
def build_draw_maze():
    proto = nid()
    definition = nid()
    body = link([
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
                pen_size(26),
                pen("pen_penDown"),
                pen("pen_penUp"),
            ]),
        ]),
    ])
    blocks[definition] = {
        "opcode": "procedures_definition", "next": body[0], "parent": None,
        "inputs": {"custom_block": [1, proto]}, "fields": {},
        "shadow": False, "topLevel": True, "x": 40, "y": 220,
    }
    blocks[body[0]]["parent"] = definition
    blocks[proto] = {
        "opcode": "procedures_prototype", "next": None, "parent": definition,
        "inputs": {}, "fields": {}, "shadow": True, "topLevel": False,
        "mutation": {"tagName": "mutation", "children": [], "proccode": "画迷宫",
                     "argumentids": "[]", "argumentnames": "[]",
                     "argumentdefaults": "[]", "warp": "true"},
    }
    return definition


def call_draw_maze():
    return stmt("procedures_call",
                mutation={"tagName": "mutation", "children": [], "proccode": "画迷宫",
                          "argumentids": "[]", "warp": "true"})


# ===========================================================================
# 自制积木三：深度优先 行 列（递归本体）
# ===========================================================================
ARG_ROW = "arg_row"
ARG_COL = "arg_col"


def call_dfs(row_val, col_val):
    bid = stmt("procedures_call",
               mutation={"tagName": "mutation", "children": [],
                         "proccode": "深度优先 %n %n",
                         "argumentids": "[\"%s\",\"%s\"]" % (ARG_ROW, ARG_COL),
                         "warp": "false"})
    blocks[bid]["inputs"][ARG_ROW] = _num_in(row_val, bid)
    blocks[bid]["inputs"][ARG_COL] = _num_in(col_val, bid)
    return bid


def build_dfs():
    proto = nid()
    definition = nid()

    R = lambda: arg("行")
    C = lambda: arg("列")

    not_found = lambda: op_not(op_eq(V("找到终点"), 1))

    body = link([
        # 越界就退出
        if_then(op_or(op_or(op_lt(R(), 1), op_gt(R(), V("行数"))),
                      op_or(op_lt(C(), 1), op_gt(C(), V("列数")))),
                [stop_this_script()]),
        # 是墙就退出
        if_then(op_eq(maze_char(R(), C()), "1"), [stop_this_script()]),
        # 已经走过就退出
        if_then(op_eq(item_of(visited_index(R(), C()), *LIST_VISITED), "1"),
                [stop_this_script()]),
        # 标记为走过
        replace_item(*LIST_VISITED, visited_index(R(), C()), "1"),
        # 小猫走到这个格子，画出路线
        pen("pen_penDown"),
        gotoxy(cell_x(C()), cell_y(R())),
        wait(0.15),
        # 到出口了吗？
        if_then(op_eq(maze_char(R(), C()), "E"),
                [set_var("找到终点", VARS["找到终点"][0], 1)]),
        # 依次尝试 上、下、左、右
        if_then(not_found(), [call_dfs(op_sub(R(), 1), C())]),
        if_then(not_found(), [call_dfs(op_add(R(), 1), C())]),
        if_then(not_found(), [call_dfs(R(), op_sub(C(), 1))]),
        if_then(not_found(), [call_dfs(R(), op_add(C(), 1))]),
        # 四个方向都没找到，就原路返回（回溯）：走回自己这一格
        if_then(not_found(),
                [pen("pen_penDown"), gotoxy(cell_x(C()), cell_y(R())), wait(0.05)]),
    ])

    blocks[definition] = {
        "opcode": "procedures_definition", "next": body[0], "parent": None,
        "inputs": {"custom_block": [1, proto]}, "fields": {},
        "shadow": False, "topLevel": True, "x": 40, "y": 420,
    }
    blocks[body[0]]["parent"] = definition

    # 原型里两个参数的“影子”积木
    sh_row = nid()
    sh_col = nid()
    blocks[sh_row] = {"opcode": "argument_reporter_string_number", "next": None,
                      "parent": proto, "inputs": {}, "fields": {"VALUE": ["行", None]},
                      "shadow": True, "topLevel": False}
    blocks[sh_col] = {"opcode": "argument_reporter_string_number", "next": None,
                      "parent": proto, "inputs": {}, "fields": {"VALUE": ["列", None]},
                      "shadow": True, "topLevel": False}
    blocks[proto] = {
        "opcode": "procedures_prototype", "next": None, "parent": definition,
        "inputs": {ARG_ROW: [1, sh_row], ARG_COL: [1, sh_col]}, "fields": {},
        "shadow": True, "topLevel": False,
        "mutation": {"tagName": "mutation", "children": [],
                     "proccode": "深度优先 %n %n",
                     "argumentids": "[\"%s\",\"%s\"]" % (ARG_ROW, ARG_COL),
                     "argumentnames": "[\"行\",\"列\"]",
                     "argumentdefaults": "[\"1\",\"1\"]",
                     "warp": "false"},
    }
    return definition


# ===========================================================================
# 主脚本：当绿旗被点击
# ===========================================================================
def build_main():
    hat = nid()
    body = link([
        pen("pen_clear"),
        set_var("找到终点", VARS["找到终点"][0], 0),
        set_var("列数", VARS["列数"][0], COLS),
        set_var("行数", VARS["行数"][0], ROWS),
        set_var("格子大小", VARS["格子大小"][0], 30),
        set_var("起点X", VARS["起点X"][0], -105),
        set_var("起点Y", VARS["起点Y"][0], 105),
        call_reset(),
        call_draw_maze(),
        pen_color("#ff4d4d"),
        pen_size(8),
        pen("pen_penUp"),
        gotoxy(cell_x(1), cell_y(1)),
        say("我要用深度优先搜索找出口啦！"),
        call_dfs(1, 1),
        if_then(op_eq(V("找到终点"), 1), [say("找到出口啦！")]),
        if_then(op_eq(V("找到终点"), 0), [say("这张迷宫走不通～")]),
    ])
    blocks[hat] = {"opcode": "event_whenflagclicked", "next": body[0], "parent": None,
                   "inputs": {}, "fields": {}, "shadow": False, "topLevel": True,
                   "x": 40, "y": 620}
    blocks[body[0]]["parent"] = hat
    return hat


# ===========================================================================
# 资源文件（SVG 造型）
# ===========================================================================
BACKDROP_SVG = (
    '<svg xmlns="http://www.w3.org/2000/svg" width="480" height="360" '
    'viewBox="0 0 480 360"><rect width="480" height="360" fill="#ffffff"/></svg>'
)
EXPLORER_SVG = (
    '<svg xmlns="http://www.w3.org/2000/svg" width="30" height="30" '
    'viewBox="0 0 30 30"><circle cx="15" cy="15" r="12" fill="#ffab19" '
    'stroke="#cf8b17" stroke-width="2"/><circle cx="11" cy="13" r="2" fill="#333"/>'
    '<circle cx="19" cy="13" r="2" fill="#333"/>'
    '<path d="M10 19 Q15 23 20 19" stroke="#333" stroke-width="1.5" fill="none"/></svg>'
)


def md5_of(text):
    return hashlib.md5(text.encode("utf-8")).hexdigest()


def costume(name, svg):
    m = md5_of(svg)
    return {
        "assetId": m, "name": name, "bitmapResolution": 1,
        "md5ext": m + ".svg", "dataFormat": "svg",
        "rotationCenterX": 15, "rotationCenterY": 15,
    }, (m + ".svg", svg)


# ===========================================================================
# 组装 project.json
# ===========================================================================
def build_project():
    if not check_solvable():
        raise SystemExit("迷宫走不通，请修改 MAZE 后再生成！")

    build_reset()
    build_draw_maze()
    build_dfs()
    build_main()

    # 去掉内部临时字段，保持 Scratch 需要的格式
    stage_variables = {vid: [name, val] for name, (vid, val) in VARS.items()}
    stage_lists = {
        LIST_MAZE[1]: [LIST_MAZE[0], list(MAZE)],
        LIST_VISITED[1]: [LIST_VISITED[0], ["0"] * (ROWS * COLS)],
    }

    backdrop, backdrop_file = costume("背景", BACKDROP_SVG)
    backdrop["rotationCenterX"] = 240
    backdrop["rotationCenterY"] = 180
    explorer, explorer_file = costume("小猫", EXPLORER_SVG)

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
        "visible": True, "x": -105, "y": 105, "size": 100, "direction": 90,
        "draggable": False, "rotationStyle": "all around",
    }

    project = {
        "targets": [stage, sprite],
        "monitors": [],
        "extensions": ["pen"],
        "meta": {"semver": "3.0.0", "vm": "0.2.0", "agent": "dfs-lesson-generator"},
    }
    return project, [backdrop_file, explorer_file]


def main():
    project, asset_files = build_project()
    out_dir = os.path.dirname(os.path.abspath(__file__))
    sb3_path = os.path.join(out_dir, "深度优先搜索走迷宫.sb3")

    project_json = json.dumps(project, ensure_ascii=False)

    # 用固定的时间戳打包，保证每次生成的 .sb3 一模一样（否则 git 里会出现无意义的改动）
    def entry(name):
        info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
        info.compress_type = zipfile.ZIP_DEFLATED
        return info

    with zipfile.ZipFile(sb3_path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr(entry("project.json"), project_json)
        for fname, data in asset_files:
            z.writestr(entry(fname), data)

    print("已生成:", sb3_path)
    print("积木数量:", len(blocks))
    print("迷宫可解:", check_solvable())


if __name__ == "__main__":
    main()

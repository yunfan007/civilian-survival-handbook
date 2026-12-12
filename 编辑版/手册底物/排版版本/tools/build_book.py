# -*- coding: utf-8 -*-
r"""
平民求生手册 Markdown -> LaTeX 转换脚本
用法: python tools/build_book.py
职责:
  1. 解析源 Markdown 的册/部/卷层级
  2. 逐部调用 Pandoc 转为 LaTeX 片段(卷/章/节标题映射为 section/subsection/subsubsection)
  3. 生成 chapters/*.tex 与 body.tex(册分部页 + 章节装配)
  4. 校验: 自动编号与源文档编号一致、无残留 Markdown 痕迹

层级映射(五级 + 框):
  册(#)   -> \bookpartpage  第一册…第七册
  部(##)  -> \chapter       第一部…第三十部
  卷(###) -> \section       1-1
  章(####)-> \subsection    1-1-1
  节(#####)-> \subsubsection 1-1-1-1
  框      -> warnbox / \skillcardline 内的 \theboxno(章内连续编号)
"""
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
# 源 Markdown 现位于 编辑版/手册底物/底稿/，本工程位于 编辑版/手册底物/排版版本/。
SRC = ROOT.parent / "底稿" / "极端环境生存与安全综合技能手册.md"
if not SRC.exists():                      # 旧布局: 编辑版/手册/
    SRC = ROOT.parent.parent / "手册" / "极端环境生存与安全综合技能手册.md"
if not SRC.exists():                      # 更旧布局: 编辑版/产物/手册/
    SRC = ROOT.parent / "手册" / "极端环境生存与安全综合技能手册.md"
OUT = ROOT / "chapters"
def _find_pandoc() -> str:
    """定位 pandoc: 环境变量 PANDOC > PATH > 常见安装位置。全部找不到时交给 PATH 解析。"""
    cands = []
    if os.environ.get("PANDOC"):
        cands.append(Path(os.environ["PANDOC"]))
    found = shutil.which("pandoc")
    if found:
        cands.append(Path(found))
    cands += [
        Path.home() / "AppData" / "Local" / "Pandoc" / "pandoc.exe",
        Path(r"C:\Program Files\Pandoc\pandoc.exe"),
        Path(r"C:\Program Files (x86)\Pandoc\pandoc.exe"),
        Path("/usr/bin/pandoc"),
        Path("/usr/local/bin/pandoc"),
        Path("/opt/homebrew/bin/pandoc"),
    ]
    for c in cands:
        if c.exists():
            return str(c)
    return "pandoc"


PANDOC = _find_pandoc()

PARTS = []  # [(册名, [部编号...])]

# 中文数字 -> 整数(支持 一..九十九, 覆盖册/部/卷/章/节的序数)
_CN2NUM = {c: i for i, c in enumerate("零一二三四五六七八九")}
def cn_to_int(s: str) -> int:
    s = s.strip()
    if '十' not in s:
        return _CN2NUM[s]
    if s == '十':
        return 10
    if s.startswith('十'):
        return 10 + _CN2NUM.get(s[1:], 0)
    if s.endswith('十'):
        return _CN2NUM[s[0]] * 10
    left, right = s.split('十')
    return _CN2NUM[left] * 10 + _CN2NUM.get(right, 0)

# ---------------------------------------------------------------- 工具函数
def esc(text: str) -> str:
    """转义 LaTeX 特殊字符(用于手工注入的原文片段)。"""
    table = {
        "\\": r"\textbackslash{}", "&": r"\&", "%": r"\%", "$": r"\$",
        "#": r"\#", "_": r"\_", "{": r"\{", "}": r"\}",
        "~": r"\textasciitilde{}", "^": r"\textasciicircum{}",
    }
    return "".join(table.get(ch, ch) for ch in text)


def esc_rich(text: str) -> str:
    """转义特殊字符, 但把 Markdown 的 **强调** 转成 \\textbf{}。"""
    parts = re.split(r"(\*\*.+?\*\*)", text)
    out = []
    for p in parts:
        if len(p) > 4 and p.startswith("**") and p.endswith("**"):
            out.append(r"\textbf{" + esc(p[2:-2]) + "}")
        else:
            out.append(esc(p))
    return "".join(out)


def pandoc(md: str) -> str:
    # -smart: 关掉 pandoc 的「智能标点」。默认会把中文全角引号 “” 转成 TeX 的
    #   `` 与 '', 在 xeCJK 下印出来是西文引号, 与源文档不一致。关掉后 “” 原样
    #   透传, 由 xeCJK 按中文标点排成全角。源文档不含 -- / ... 之类依赖 smart
    #   的写法, 关闭无副作用(ASCII " 已在 main() 里归一为中文引号)。
    p = subprocess.run(
        [PANDOC, "-f", "markdown+raw_tex-smart", "-t", "latex", "--wrap=none"],
        input=md, capture_output=True, text=True, encoding="utf-8",
    )
    if p.returncode != 0:
        raise RuntimeError("pandoc 失败: " + p.stderr[:2000])
    return p.stdout


def normalize_quotes(text: str) -> str:
    r"""把正文里误用的 ASCII 双引号 " 归一为中文全角引号 “”。

    源文档共 82 个 ASCII 引号, 全部当中文引号用(如 发布"进入室内隐蔽"),
    且逐行成对。按行交替替换即可准确区分开引号与闭引号。
    代码块与行内代码里的引号原样保留。
    """
    out, in_fence = [], False
    for ln in text.splitlines():
        if ln.lstrip().startswith("```"):
            in_fence = not in_fence
            out.append(ln)
            continue
        if in_fence or '"' not in ln:
            out.append(ln)
            continue
        # 行内代码 `...` 段内的引号不动
        segs = re.split(r"(`[^`]*`)", ln)
        for i, seg in enumerate(segs):
            if seg.startswith("`") and seg.endswith("`") and len(seg) > 1:
                continue
            if '"' not in seg:
                continue
            buf, open_q = [], True
            for ch in seg:
                if ch == '"':
                    buf.append("\u201c" if open_q else "\u201d")
                    open_q = not open_q
                else:
                    buf.append(ch)
            segs[i] = "".join(buf)
        out.append("".join(segs))
    return "\n".join(out)


def shift_headings(md: str) -> str:
    r"""卷/章/节 标题层级上移两级(h3->h1, h4->h2, h5->h3), 并剥离源中文编号前缀
    (编号由 LaTeX 自动编号复现: 卷 第一卷, 章 第一章, 节 第一节;
    章标题尾部的「· 代号 §N」为引用标签, 保留不剥离)。

    两类标题不参与自动编号, 改用 \*section + \addcontentsline(仍进目录):

    1. 附章「第四章之一」「第四章之二」——若参与编号, 会把其后的第五章及以后
       全部顶后一位, 与源文档 311 章的编号对照关系失配。
    2. 「第四章之二 执行模式分类总览」矩阵内部的「### 第X部」分组小标签(30 个)
       ——它们只是 311 章分类表的行组标签, 不是真正的「卷」, 若参与编号会
       冒领 30 个「节」号, 把该部的节计数从 4 撑到 34。"""
    CMD = {1: "section", 2: "subsection", 3: "subsubsection"}

    def unnumbered(raw, level):
        cmd = CMD[level]
        # \phantomsection: 带星标题不步进计数器, hyperref 会沿用上一个锚点,
        # 导致"书签锚点与父锚点相同"警告; 先立一个新锚点即可消除。
        return (f"\\{cmd}*{{{raw}}}\n"
                f"\\phantomsection\n"
                f"\\addcontentsline{{toc}}{{{cmd}}}{{{raw}}}")

    def repl(m):
        hashes = m.group(1)
        level = len(hashes) - 2          # 1=卷 2=章 3=节
        raw = m.group(2)
        # 附章: 第X章之一 / 第X章之二
        if re.match(r"^第[一二三四五六七八九十百]+章之[一二三四五六七八九十]+", raw):
            return unnumbered(raw, level)
        # 矩阵分组标签: 第X部(仅出现在分类总览章内, 全篇共 30 处)
        # 源里写作 ###(与「卷」同级), 但实质是章内 311 行分类表的行组标签,
        # 故落到「节」级且不编号。这类标签不进目录、不进书签: 它们与真正的
        # 「第X部」条目长得一模一样, 混在目录里会让读者以为是部级条目。
        if re.match(r"^第[一二三四五六七八九十百]+部", raw):
            return (f"\\subsubsection*{{{raw}}}\n"
                    f"\\phantomsection\n")
        title = re.sub(r"^第[一二三四五六七八九十百]+[卷章节]　", "", raw)
        return f"{'#' * level} {title}"
    return re.sub(r"(?m)^(#{3,5}) (第[一二三四五六七八九十百]+[卷章节部](?:之[一二三四五六七八九十]+)?　.*)$",
                  repl, md)


# ---------------------------------------------------------------- 解析
def parse_source(text: str):
    lines = text.splitlines()
    # 跳过书名与目录(第 1 行), 自第一个一级册标题起解析
    start = next(i for i, ln in enumerate(lines[1:], 1) if ln.startswith("# "))
    books = []          # [{name, intro_md, parts:[{num,name,intro_md,body_md}]}]
    cur_book = None
    cur_part = None

    def flush_buf():
        return "\n".join(buf).strip("\n")

    buf = []
    for ln in lines[start:]:
        m_b = re.match(r"^# (.+)$", ln)
        m_p = re.match(r"^## 第([一二三四五六七八九十百]+)部　(.+?)(?:　·\s?(.+))?\s*$", ln)
        if m_b:
            if cur_book:
                if cur_part:
                    cur_part["body_md"] = flush_buf(); buf = []
                else:
                    cur_book["intro_md"] = flush_buf(); buf = []
                books.append(cur_book)
            cur_book = {"name": m_b.group(1).strip(), "intro_md": "", "parts": []}
            cur_part = None
            continue
        if m_p and cur_book:
            if cur_part:
                cur_part["body_md"] = flush_buf(); buf = []
            else:
                cur_book["intro_md"] = flush_buf(); buf = []
            cur_part = {"num": cn_to_int(m_p.group(1)),
                        "name": m_p.group(2).strip(),
                        "code": (m_p.group(3) or "").strip(),
                        "intro_md": "", "body_md": ""}
            cur_book["parts"].append(cur_part)
            continue
        buf.append(ln)
    # 收尾
    if cur_book:
        if cur_part:
            cur_part["body_md"] = flush_buf()
        else:
            cur_book["intro_md"] = flush_buf()
        books.append(cur_book)
    return books


# ---------------------------------------------------------------- 单部转换
RE_SKILLLINE = re.compile(r"^\s*▣\s*技能卡：(.+?)\s*$")
RE_WARNLINE = re.compile(r"^>\s*▣?\s*【警示】\s*(.+?)\s*$")
# 章末技能卡: 标题行 + 紧随其后的引用块表格(十九个字段)
RE_CARDHEAD = re.compile(r"^>\s*▣\s*\*\*【技能档案卡\s*(.+?)】\*\*\s*$")
RE_CARDROW = re.compile(r"^>\s*\|(.+)\|\s*$")


def take_card(lines, i):
    """从 lines[i](卡片标题行) 起吃掉整张卡, 返回 (LaTeX 行列表, 下一行下标)。"""
    title = RE_CARDHEAD.match(lines[i]).group(1).strip()
    i += 1
    fields = []
    # 卡片标题与字段表之间常隔一个空行(新增卡片沿用了这种写法),
    # 故先跳过空行; 字段表中若夹空行, 只要后面还有 ">" 行就继续吃。
    while i < len(lines):
        ln = lines[i]
        if ln.strip() == "":
            j = i
            while j < len(lines) and lines[j].strip() == "":
                j += 1
            if j < len(lines) and lines[j].startswith(">"):
                i = j
                continue
            break
        if not ln.startswith(">"):
            break
        m = RE_CARDROW.match(ln)
        if m:
            cells = [c.strip() for c in m.group(1).split("|")]
            if (len(cells) == 2 and cells[0] != "项目"
                    and cells[0].strip("-: ")):
                fields.append(cells)
        i += 1
    # 卡片不再排成十九行的表格, 改排为几段连贯的文字:
    # 字段名做行内小标签, 同一组的字段用「；」串成一句, 组与组之间分段。
    # 这样既保留全部信息, 又不会在正文里插进一块"数据库表格"。
    GROUPS = [
        ("适用与边界", ["适用灾况", "触发条件", "禁用条件"]),
        ("需要什么", ["前置技能", "最低工具", "时间/人力/资源"]),
        ("要担什么风险", ["人身风险", "法律风险", "伦理风险"]),
        ("会怎么失败", ["失败模式", "停止条件", "替代方案"]),
        ("怎么练、怎么验", ["训练方法", "考核标准", "复训周期", "案例"]),
        ("依据与出处", ["依据与限度", "跨册引用"]),
    ]
    SHORT = {"适用灾况": "适用", "触发条件": "触发", "禁用条件": "禁用",
             "前置技能": "前置", "最低工具": "工具",
             "时间/人力/资源": "时间与人力", "人身风险": "人身风险",
             "法律风险": "法律风险", "伦理风险": "伦理风险",
             "失败模式": "常见失败", "停止条件": "停止条件",
             "替代方案": "替代方案", "训练方法": "训练",
             "考核标准": "考核", "复训周期": "复训周期", "案例": "案例",
             "依据与限度": "依据与限度", "跨册引用": "参见"}
    val = {k: v for k, v in fields}
    out = [r"\phantomsection\label{card:" + card_key(title) + "}",
           r"\begin{skillcard}{" + esc(title) + "}"]
    used = set()
    for gname, keys in GROUPS:
        parts = []
        for k in keys:
            if k not in val:
                continue
            v = esc(val[k]).rstrip("。；")
            parts.append(r"\skillkey{" + SHORT.get(k, esc(k)) + "}" + v)
            used.add(k)
        if parts:
            out.append(r"\skillpara{" + gname + "}{" + "；".join(parts) + "。}")
    for k, v in fields:          # 未归组的字段照样保留, 不丢内容
        if k in used or k == "技能编号/名称":
            continue
        out.append(r"\skillpara{其他}{\skillkey{" + esc(k) + "}"
                   + esc(v).rstrip("。；") + "。}")
    out += [r"\end{skillcard}", ""]
    return out, i


def transform_part_md(md: str) -> str:
    lines = md.splitlines()
    out = []
    i = 0
    while i < len(lines):
        ln = lines[i]
        if re.match(r"^\s*-{3,}\s*$", ln):          # 分隔线剔除
            i += 1
            continue
        if RE_CARDHEAD.match(ln):
            card, i = take_card(lines, i)
            out.extend(card)
            continue
        m = RE_SKILLLINE.match(ln)
        if m:
            out.append(r"\skillcardline{" + esc(m.group(1)) + "}")
            out.append("")
            i += 1
            continue
        m = RE_WARNLINE.match(ln)
        if m:
            out.append(r"\begin{warnbox}")
            out.append(esc_rich(m.group(1)))
            out.append(r"\end{warnbox}")
            out.append("")
            i += 1
            continue
        out.append(ln)
        i += 1
    return shift_headings("\n".join(out))


def split_heading_codes(tex: str) -> str:
    """把章标题里的代号与执行模式标签拆到下一行的小字里。

    源标题形如「手册定位与使用原则　· ATP 5-0 §1　【个人版】」，
    商业排版不会把代号、标签塞进标题正文；这里拆成
    「\\subsection{手册定位与使用原则}」+「\\codesub{ATP 5-0 §1　【个人版】}」，
    标题干净、代号仍留在版面上。
    """
    def rep(m):
        cmd, full = m.group(1), m.group(2)
        if "　·" not in full:
            return m.group(0)
        main, _, rest = full.partition("　·")
        return (f"\\needspace{{4\\baselineskip}}\n"
                f"\\{cmd}{{{main.strip()}}}\n\\codesub{{{rest.strip()}}}")
    return re.sub(r"\\(subsection)\{([^{}]*)\}", rep, tex)


def add_chapter_marks(tex: str) -> str:
    r"""在每个章标题后注入 \chmark{短章名}, 供奇数页页眉显示当前章。

    源标题形如「基础原料自制　· FM 5-34 §30　【双轨…】」, 页眉只取「　·」
    之前的部分; 否则一行页眉要塞进代号与执行模式标签, 必然溢出。
    """
    def repl(m):
        cmd, title = m.group(1), m.group(2)
        short = re.split(r"　·", title)[0].strip()
        return f"\\{cmd}{{{title}}}\n\\chmark{{{short}}}"
    return re.sub(r"\\(subsection\*?)\{([^}]*)\}", repl, tex)


def fix_table_widths(tex: str) -> str:
    """给 pandoc 自动生成的 longtable 过窄列一个最小宽度, 避免 dimension
    串(如 "3cm"/"2mm")因列宽不足而 Overfull。做法: 在每个表的列定义块里,
    把低于 FLOOR 的 p{} 列抬到 FLOOR, 再按比例重归一化其余列, 总宽保持约
    正文字宽。仅当表中存在过窄列时才改写, 不影响正常表格。"""
    FLOOR = 0.07
    lines = tex.split("\n")
    out, i, n = [], 0, len(lines)
    while i < n:
        if r"\begin{longtable}" in lines[i]:
            block = [lines[i]]
            j = i + 1
            while j < n and r"\toprule" not in lines[j]:
                block.append(lines[j]); j += 1
            factors = [float(m) for m in
                       re.findall(r"\\real\{([\d.]+)\}", "\n".join(block))]
            if factors and min(factors) < FLOOR:
                total = sum(factors)
                new = [f if f >= FLOOR else FLOOR for f in factors]
                scale = total / sum(new)
                new = [v * scale for v in new]
                it = iter(new)
                block = [re.sub(r"\\real\{([\d.]+)\}",
                                lambda _m: f"\\real{{{next(it):.4f}}}", ln)
                         for ln in block]
            out.extend(block)
            i = j
        else:
            out.append(lines[i]); i += 1
    return "\n".join(out)


def clean_pandoc(tex: str) -> str:
    tex = fix_table_widths(tex)
    # pandoc 为标题生成的 hypertarget 包裹展开为纯命令
    tex = re.sub(r"\\hypertarget\{[^}]*\}\{%\n(\\(?:sub)*section\{.*?\})%\n\}",
                 r"\1", tex, flags=re.S)
    # 无题注长表格: 剥离 \LTcaptype{none} 包裹(避免依赖 caption 机制)
    tex = re.sub(r"\{\n?\\def\\LTcaptype\{none\} % do not increment counter\n",
                 "", tex)
    tex = re.sub(r"(?m)^\\end\{longtable\}\n\}\n", r"\\end{longtable}\n", tex)
    # quote 环境统一改为手册引述样式
    tex = tex.replace(r"\begin{quote}", r"\begin{handquote}").replace(
        r"\end{quote}", r"\end{handquote}")
    # 中文引号还原: pandoc 的 LaTeX writer 会把 U+201C/U+201D 直接写成
    # `` 与 '', 在 xeCJK 下印成西文引号。这里换回全角中文引号, 由 xeCJK 排版。
    # (源文档已无 ASCII 引号, 故 `` 与 '' 只可能来自 U+201C/U+201D)
    tex = tex.replace("``", "\u201c").replace("''", "\u201d")
    return tex


# ---------------------------------------------------------------- 主流程
def card_key(title):
    r"""把卡片标题里的编号变成可用作 \label 的键: 1-4.1 → 1-4x1。"""
    num = title.split("｜")[0]
    return re.sub(r"[^0-9A-Za-z\-]", "x", num)


def cn_num(n):
    """整数转中文数字(1-99), 供索引里的「第X章」。"""
    d = "零一二三四五六七八九"
    if n <= 9:
        return d[n]
    if n == 10:
        return "十"
    if n < 20:
        return "十" + d[n % 10]
    if n % 10 == 0:
        return d[n // 10] + "十"
    return d[n // 10] + "十" + d[n % 10]


def make_cardindex():
    """扫描已生成的 part-*.tex, 产出书末《技能卡总索引》。

    索引与正文同源: 编号、名称直接取自卡片标题, 位置取自所在部/章,
    页码用 \\pageref 指向卡片处的 \\label, 因此增删卡片后无需手改索引。
    """
    files = sorted(OUT.glob("part-*.tex"),
                   key=lambda p: int(p.stem.split("-")[1]))
    rows = []
    for f in files:
        txt = f.read_text(encoding="utf-8")
        m = re.match(r"% 部 \d+　(.+)", txt)
        part = m.group(1).strip() if m else ""
        chapter = ""
        nchap = 0
        for ln in txt.splitlines():
            m = re.match(r"\\subsection\{(.+?)\}\s*$", ln)
            if m:
                nchap += 1
                chapter = f"第{cn_num(nchap)}章"
                continue
            m = re.match(r"\\begin\{skillcard\}\{(.+?)\}\s*$", ln)
            if m:
                title = m.group(1).replace(r"\&", "&").replace(r"\_", "_")
                did = re.split("｜", title)[0]
                key = did
                key = re.sub(r"[^0-9A-Za-z\-]", "x", key)
                name = re.split("｜", title, maxsplit=1)[1] if "｜" in title else title
                rows.append((did, key, name.strip(), part, chapter))
    out = [
        "% 由 tools/build_book.py 自动生成, 请勿手工编辑",
        r"\clearpage",
        r"\renewcommand{\leftmarkhead}{技能卡总索引}",
        r"\renewcommand{\rightmarkhead}{技能卡总索引}",
        r"\phantomsection",
        r"\addcontentsline{toc}{section}{技能卡总索引}",
        r"\section*{技能卡总索引}",
        r"\color{inkdark}",
        r"\noindent{\small 全书技能卡按正文顺序排列。查到编号后，按「所在位置」"
        r"翻到该章，或按页码直达；正文中的卡片亦可由编号反向查此表。}\par",
        r"\vspace{4pt}",
        r"\begingroup",
        r"\makeatletter\let\@textbottom\relax\makeatother",
        r"{\footnotesize\setlength{\tabcolsep}{4pt}",
        r"\begin{longtable}{@{}p{1.4cm}p{6.6cm}p{5.4cm}r@{}}",
        r"\toprule",
        r"{\heiti 编号} & {\heiti 技能卡名称} & {\heiti 所在位置} & {\heiti 页码}\\",
        r"\midrule",
        r"\endfirsthead",
        r"\toprule",
        r"{\heiti 编号} & {\heiti 技能卡名称} & {\heiti 所在位置} & {\heiti 页码}\\",
        r"\midrule",
        r"\endhead",
        r"\bottomrule",
        r"\endfoot",
    ]
    for did, key, name, part, chapter in rows:
        loc = f"{part}　{chapter}" if part else chapter
        out.append(f"{did} & {name} & {loc} & \\pageref{{card:{key}}}\\\\")
    out += [r"\end{longtable}}", r"\endgroup", ""]
    (OUT / "cardindex.tex").write_text("\n".join(out), encoding="utf-8")
    return len(rows)


def main():
    text = SRC.read_text(encoding="utf-8")
    # 正文字符规范化(保留原意的等价写法)
    text = text.replace("䓬", "卓")                       # 字体覆盖考虑
    text = re.sub(r"(?m)^(\s*)-(\d)", r"\1- \2", text)    # 列表项缺空格
    text = normalize_quotes(text)                         # ASCII " -> 中文 “”
    books = parse_source(text)
    OUT.mkdir(exist_ok=True)
    for old in OUT.glob("*.tex"):
        old.unlink()

    body = ["% 本文件由 tools/build_book.py 生成, 请勿手工编辑\n"]
    total = {"part": 0, "sec": 0, "sub": 0, "subsub": 0}   # 源文档结构统计(印刷口径)
    made = {"sec": 0, "sub": 0, "subsub": 0}               # 实际生成的 LaTeX 标题命令
    expect = {"sec": 0, "sub": 0, "subsub": 0}             # 应生成的标题命令(pandoc 映射口径)

    for bi, book in enumerate(books, 1):
        body.append(f"\\bookpartpage{{{book['name']}}}{{{PART_ICON[bi-1]}}}")
        if book["intro_md"].strip():
            iv = OUT / f"bookintro-{bi}.tex"
            iv.write_text(
                "\\begin{bookintro}\n" + clean_pandoc(pandoc(book["intro_md"])) +
                "\n\\end{bookintro}\n", encoding="utf-8")
            body.append(f"\\bookpartintro{{{iv.stem}}}")
        nums = [p["num"] for p in book["parts"]]
        PARTS.append((book["name"], nums))
        for part in book["parts"]:
            n = part["num"]
            src = part["body_md"]
            tmd = transform_part_md(src)
            tex = clean_pandoc(pandoc(tmd))
            tex = split_heading_codes(tex)
            tex = add_chapter_marks(tex)
            code = part.get("code", "")
            header = (f"% 部 {n}　{part['name']}\n"
                      f"\\needspace{{6\\baselineskip}}\n"
                      f"\\chapter{{{part['name']}}}\n")
            if code:
                header += f"\\codesub{{{code}}}\n"
            (OUT / f"part-{n:02d}.tex").write_text(header + tex, encoding="utf-8")
            body.append(f"\\input{{chapters/part-{n:02d}}}")

            # ① 源文档结构统计: 以原文标题为准, 含「第X章之一」这类附章,
            #    不含「第四章之二」矩阵内部的「第X部」分组小标题
            total["part"] += 1
            for m in re.finditer(
                    r"(?m)^(#{3,5}) 第[一二三四五六七八九十百]+([卷章节])(?:之[一二三四五六七八九十]+)?　", src):
                total[{"卷": "sec", "章": "sub", "节": "subsub"}[m.group(2)]] += 1

            # ② 实际生成的标题命令(排除 \subsection* 这类附章不编号标题)
            made["sec"] += tex.count("\\section{")
            made["sub"] += tex.count("\\subsection{")
            made["subsub"] += tex.count("\\subsubsection{")

            # ③ 按 pandoc 默认映射(h1->section, h2->subsection, h3->subsubsection)
            #    统计应生成的命令数。这里以变换后的 Markdown 为基准, 因此矩阵内的
            #    「### 第X部」分组小标题也会被正确计入。
            for m in re.finditer(r"(?m)^(#{1,3}) (\S.*)$", tmd):
                # 「第X部」矩阵分组标签已改为不编号、不入目录, 不计入应生成的标题数
                if m.group(1) == "###" and re.match(r"^第[一二三四五六七八九十百]+部", m.group(2)):
                    continue
                expect[{1: "sec", 2: "sub", 3: "subsub"}[len(m.group(1))]] += 1

    ncards = make_cardindex()
    body.append(r"\input{chapters/cardindex}")
    (ROOT / "body.tex").write_text("\n".join(body) + "\n", encoding="utf-8")

    # 编号一致性校验
    ok = True
    for key in ("sec", "sub", "subsub"):
        if made[key] != expect[key]:
            print(f"[校验失败] 层级 {key}: 生成 {made[key]} 处, 应生成 {expect[key]} 处")
            ok = False
    if total["part"] != len({p for _, ns in PARTS for p in ns}):
        print("[校验失败] 部编号重复"); ok = False

    # 残留检查(跳过生成时写入的头部注释)
    residue = []
    for f in OUT.glob("*.tex"):
        body_lines = f.read_text(encoding="utf-8").splitlines()[1:]
        t = "\n".join(body_lines)
        t = re.sub(r"(?m)^.*% do not increment counter.*$", "", t)  # pandoc 内部注释
        for pat, name in ((r"▣", "▣"), (r"(?<!\\)%", "%"), (r"\*\*", "**"),
                          (r"(?m)^\|", "|"), (r"```", "```"), (r"䓬", "䓬")):
            if re.search(pat, t):
                residue.append(f"{f.name}: {name}")
    if residue:
        print("[残留警告] " + "; ".join(residue[:20])); ok = False

    print(f"册数 {len(books)}; 部 {total['part']}; 卷 {total['sec']}; "
          f"章 {total['sub']}; 节 {total['subsub']}")
    print("校验通过" if ok else "存在问题, 见上文")
    return 0 if ok else 1


PART_ICON = ["compass", "house", "disaster", "unrest", "collapse",
             "rebuild", "cross"]  # 七册图标(与册序对应: 重建册第六, 跨册通用第七)

if __name__ == "__main__":
    sys.exit(main())

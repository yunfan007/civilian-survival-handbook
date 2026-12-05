# -*- coding: utf-8 -*-
r"""md 源文档 与 chapters/*.tex 内容一致性审计。

用法: python tools/check_sync.py
退出码: 0 = 一致, 1 = 有差异

检查三件事:
  1. 结构: 册/部/卷/章/节 标题逐条出现在 tex 中;
  2. 正文: 源文档每行抽取一段连续汉字, 去空白后在对应 tex 中查找;
  3. 体量: 逐部比对汉字数, 偏差超阈值即报出。
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT.parent / "底稿" / "极端环境生存与安全综合技能手册.md"
if not SRC.exists():
    SRC = ROOT.parent.parent / "手册" / "极端环境生存与安全综合技能手册.md"
if not SRC.exists():
    SRC = ROOT.parent / "手册" / "极端环境生存与安全综合技能手册.md"
OUT = ROOT / "chapters"

MINRUN = 12          # 片段最短汉字数
TOL = 0.01           # 汉字数允许偏差(1%)

CN = "一二三四五六七八九十百"


def strip_toc_dup(tex: str) -> str:
    r"""去掉 \addcontentsline{toc}{级}{标题} —— 它只是把标题文字再写一遍进 .toc,
    与标题本身重复, 不参与体量比对(否则附章与矩阵分组标签会被算两次)。"""
    return re.sub(r"\\addcontentsline\{[^}]*\}\{[^}]*\}\{[^}]*\}", "", tex)


def cn_to_int(s: str) -> int:
    """中文数字 -> 整数(覆盖 1..999, 本手册只用到 1..30)。"""
    if "百" in s:
        a, _, b = s.partition("百")
        return (CN.index(a) + 1 if a else 1) * 100 + (cn_to_int(b) if b else 0)
    if "十" in s:
        a, _, b = s.partition("十")
        return (CN.index(a) + 1 if a else 1) * 10 + (CN.index(b) + 1 if b else 0)
    return CN.index(s) + 1


def split_parts(text: str):
    """按与 build_book.py 相同的规则切部, 返回 [{num,name,body:[行]}]。"""
    lines = text.splitlines()
    start = next(i for i, ln in enumerate(lines[1:], 1) if ln.startswith("# "))
    parts, cur, buf = [], None, []

    def flush():
        if cur is not None:
            cur["body"] = buf[:]
            parts.append(cur)

    for ln in lines[start:]:
        m = re.match(r"^## 第([一二三四五六七八九十百]+)部　(.+?)(?:　·\s?(.+))?\s*$", ln)
        if m:
            flush()
            cur = {"num": cn_to_int(m.group(1)), "name": m.group(2).strip(), "body": []}
            buf = []
        elif ln.startswith("# "):
            flush()
            cur, buf = None, []
        else:
            if cur is not None:
                buf.append(ln)
    flush()
    return parts


def squash(s: str) -> str:
    """去掉全部空白与 LaTeX 分组花括号, 便于跨行查找。"""
    return re.sub(r"[\s{}~]", "", s)


def cjk_runs(s: str):
    return [m.group(0) for m in re.finditer(r"[\u4e00-\u9fff]{%d,}" % MINRUN, s)]


def main() -> int:
    text = SRC.read_text(encoding="utf-8")
    parts = split_parts(text)
    print(f"源文档切出 部 {len(parts)} 个")

    tex_text = {f.name: squash(strip_toc_dup(f.read_text(encoding="utf-8")))
                for f in OUT.glob("*.tex")}
    all_tex = "".join(tex_text.values())

    # ---------- 1. 结构 ----------
    # 注意: build_book.py 会把「第X卷/章/节　」前缀剥掉, 编号交给 LaTeX 自动生成;
    # 附章(第四章之一)与矩阵分组标签(第X部)则保留原文字, 改用 \*section 不编号。
    STRIP = {
        2: r"^第[一二三四五六七八九十百]+部　",
        3: r"^第[一二三四五六七八九十百]+卷　",
        4: r"^第[一二三四五六七八九十百]+章(?!之)　",
        5: r"^第[一二三四五六七八九十百]+节　",
    }
    CMD = {2: "\\chapter", 3: "\\section", 4: "\\subsection", 5: "\\subsubsection"}
    STAR = {3: "\\subsubsection*", 4: "\\subsection*"}

    def title_found(t: str, level: int) -> bool:
        # 排版版把「· 代号 【执行模式】」拆到标题下的小字行, 源标题里的这段
        # 不再出现在标题命令中, 比对时先剥掉, 否则每条都会报"缺标题"。
        t = re.split(r"　·|【", t)[0].strip()
        if CMD[level] + squash(re.sub(STRIP[level], "", t)) in all_tex:
            return True
        star = STAR.get(level)
        return bool(star) and (star + squash(t)) in all_tex

    titles = [(m.group(2), len(m.group(1)))
              for m in re.finditer(r"(?m)^(#{2,5}) (.+)$", text)
              if not m.group(2).startswith("目录")]
    miss_title = [t for t, lv in titles if not title_found(t, lv)]
    print(f"结构: 标题 {len(titles)} 条, 缺失 {len(miss_title)} 条")
    for t in miss_title[:10]:
        print("   [缺标题] " + t)

    # ---------- 2. 正文 ----------
    missing, checked = [], 0
    for p in parts:
        f = OUT / f"part-{p['num']:02d}.tex"
        if not f.exists():
            print(f"   [缺文件] part-{p['num']:02d}.tex ({p['name']})")
            continue
        tex = tex_text[f.name]
        for ln in p["body"]:
            for run in cjk_runs(ln):
                checked += 1
                if squash(run[:24]) not in tex:
                    missing.append((p["name"], run[:24]))
                    break
    print(f"正文: 抽查片段 {checked} 处, 未命中 {len(missing)} 处")
    for name, probe in missing[:15]:
        print(f"   [未命中] {name}: {probe}")

    # ---------- 3. 体量 ----------
    print("\n体量比对(汉字数):")
    dev = []
    for p in parts:
        f = OUT / f"part-{p['num']:02d}.tex"
        if not f.exists():
            dev.append(p["name"]); continue
        # 技能卡已从"表格"改写为正文式段落: 字段名去重、标点重排,
        # 逐字比对必然出现几个千分点的差, 故两边都把卡片整块剔出后再比体量。
        src_lines, in_card = [], False
        for ln in p["body"]:
            if "【技能档案卡" in ln:
                in_card = True
                continue
            if in_card:
                s = ln.strip()
                if s == "" or s.startswith(">") or s.startswith("|"):
                    continue
                in_card = False
            src_lines.append(ln)
        src_body = "\n".join(src_lines)
        # 源侧同样剥掉标题前缀(tex 里由 LaTeX 自动编号生成), 保证口径一致
        src_body = re.sub(r"(?m)^(#{3,5}) 第[一二三四五六七八九十百]+[卷章节](?!之)　",
                          r"\1 ", src_body)
        src_cjk = len(re.findall(r"[\u4e00-\u9fff]", src_body))
        tex_txt = re.sub(r"\\begin\{skillcard\}.*?\\end\{skillcard\}", "",
                         strip_toc_dup(f.read_text(encoding="utf-8")), flags=re.S)
        # \chmark 只是把章名再写一遍进页眉, 不算正文体量
        tex_txt = re.sub(r"\\chmark\{[^{}]*\}", "", tex_txt)
        tex_cjk = len(re.findall(r"[\u4e00-\u9fff]", tex_txt))
        delta = (tex_cjk - src_cjk) / src_cjk if src_cjk else 0
        # 小部只有千余字, 几处 \codesub 的标签字符就会把百分比顶到 1% 以上;
        # 故在百分比之外再给 30 字的绝对容差, 避免误报。
        flag = "" if (abs(delta) <= TOL or abs(tex_cjk - src_cjk) <= 30) \
            else "  <== 偏差过大"
        if flag:
            dev.append(p["name"])
        print(f"   {p['name'][:16]:<18} 源 {src_cjk:>7}  tex {tex_cjk:>7}  {delta * 100:+6.2f}%{flag}")

    ok = not miss_title and not missing and not dev
    print("\n一致性审计通过" if ok else "\n存在差异, 见上文")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())

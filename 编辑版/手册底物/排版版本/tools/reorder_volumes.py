# -*- coding: utf-8 -*-
"""
册序调整: 把"跨册通用"从第六册移到第七册(最后), 重建册提前为第六册。

为什么要连编号一起改:
  体例规定"部号按册序连续编排"。只挪册的顺序而不重排部号, 会出现
  部22 → 部26 → 部23 这种跳跃, 全书交叉引用也就跟着对不上了。

映射(旧→新):
  26→23  27→24  28→25  29→26  30→27   (重建册整体前移三位)
  23→28  24→29  25→30                  (跨册通用挪到最后)

用法: python tools/reorder_volumes.py [--apply]
  不带 --apply 只做 dry-run, 打印将要改动的位置统计。
"""
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT.parent / "正文" / "极端环境生存与安全综合技能手册.md"
CARDS = ROOT.parent / "正文" / "技能卡汇编.md"

MAP = {26: 23, 27: 24, 28: 25, 29: 26, 30: 27,
       23: 28, 24: 29, 25: 30}

# 首段数字后面紧跟连字符或全角空格, 才算条款号
PAT = re.compile(r"(?<![\d.])(2[3-9]|30)(?=[-　])")

BOOK_A = "# 跨册通用"
BOOK_B = "# 重建册"


def remap(text: str) -> tuple[str, int]:
    n = 0

    def repl(m: re.Match) -> str:
        nonlocal n
        n += 1
        return str(MAP[int(m.group(1))])

    return PAT.sub(repl, text), n


def split_books(body_lines: list[str]) -> list[list[str]]:
    blocks, cur = [], []
    for ln in body_lines:
        if ln.startswith("# "):
            if cur:
                blocks.append(cur)
            cur = [ln]
        else:
            cur.append(ln)
    if cur:
        blocks.append(cur)
    return blocks


def swap_books(blocks: list[list[str]]) -> list[list[str]]:
    ia = next(i for i, b in enumerate(blocks) if b[0].strip() == BOOK_A)
    ib = next(i for i, b in enumerate(blocks) if b[0].strip() == BOOK_B)
    if ia + 1 != ib:
        raise SystemExit(f"两册不相邻(第{ia}与第{ib}块), 请人工确认结构")
    blocks = blocks[:]
    blocks[ia], blocks[ib] = blocks[ib], blocks[ia]
    return blocks


def swap_toc(toc_lines: list[str]) -> list[str]:
    """目录里两个顶层条目整块互换。"""
    a = next(i for i, l in enumerate(toc_lines) if l.strip() == "- 跨册通用")
    b = next(i for i, l in enumerate(toc_lines) if l.strip() == "- 重建册")
    if a > b:
        a, b = b, a
    block_a, block_b = toc_lines[a:b], toc_lines[b:]
    return toc_lines[:a] + block_b + block_a


def main(argv: list[str]) -> int:
    apply = "--apply" in argv
    text = SRC.read_text(encoding="utf-8")
    lines = text.splitlines()

    i_toc = next(i for i, l in enumerate(lines) if l.strip() == "## 目录")
    i_body = next(i for i, l in enumerate(lines[i_toc:], i_toc) if l.startswith("# "))

    head = lines[:i_toc + 1]
    toc = lines[i_toc + 1:i_body]
    body = lines[i_body:]

    blocks = split_books(body)
    names = [b[0].strip() for b in blocks]
    print("原册序:", " | ".join(names))

    blocks = swap_books(blocks)
    print("新册序:", " | ".join(b[0].strip() for b in blocks))

    new_body = "\n".join("\n".join(b).rstrip("\n") for b in blocks) + "\n"
    new_toc = swap_toc(toc)

    full = "\n".join(head) + "\n" + "\n".join(new_toc) + "\n" + new_body
    full, n = remap(full)
    print(f"条款号重映射: {n} 处")

    if not apply:
        print("\n[dry-run] 未写入。加 --apply 执行。")
        return 0

    shutil.copy2(SRC, SRC.with_suffix(".md.bak"))
    SRC.write_text(full, encoding="utf-8")
    print(f"已写入 {SRC.name} (备份 {SRC.name}.bak)")

    if CARDS.exists():
        ctext = CARDS.read_text(encoding="utf-8")
        ctext2, cn = remap(ctext)
        shutil.copy2(CARDS, CARDS.with_suffix(".md.bak"))
        CARDS.write_text(ctext2, encoding="utf-8")
        print(f"技能卡汇编: 重映射 {cn} 处 (备份 .bak)")
    return 0


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    raise SystemExit(main(sys.argv[1:]))

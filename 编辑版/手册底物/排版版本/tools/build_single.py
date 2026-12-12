# -*- coding: utf-8 -*-
r"""
单文件版生成脚本: 将多文件工程扁平化为一个自足的 .tex
用法: python tools/build_single.py
- 递归展开 main.tex 中所有 \input{...}(宏定义内的 \input{chapters/#1} 不会展开)
- 将 \bookpartintro{bookintro-N} 调用内联为导语页代码 + 导语内容
- 输出 单文件版/平民求生手册_单文件版.tex
"""
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUTDIR = ROOT / "单文件版"
OUTNAME = "平民求生手册_单文件版.tex"

INTRO_PRELUDE = (
    "\\clearpage\\thispagestyle{plain}\n"
    "\\vspace*{0.5cm}\n"
    "\\begin{center}\n"
    "  {\\color{gold}\\rule{1.5em}{2pt}}{\\quad\\large\\heiti\\color{primary} 册导语\\quad}"
    "{\\color{gold}\\rule{1.5em}{2pt}}\n"
    "\\end{center}\n"
    "\\vspace{6pt}\n"
)


def expand(path: Path, stack=()) -> str:
    if path in stack:
        raise RuntimeError(f"循环引用: {path}")
    text = path.read_text(encoding="utf-8-sig")
    return re.sub(
        r"\\input\{([^\}#]+)\}",
        lambda m: expand(ROOT / (m.group(1) + ".tex"), stack + (path,)),
        text,
    )


def main() -> int:
    single = expand(ROOT / "main.tex")

    # 内联册导语调用
    def intro_repl(m: "re.Match[str]") -> str:
        f = ROOT / "chapters" / (m.group(1) + ".tex")
        return INTRO_PRELUDE + f.read_text(encoding="utf-8-sig").rstrip("\n")

    single, n = re.subn(r"\\bookpartintro\{([^\}]+)\}", intro_repl, single)

    header = (
        "% ============================================================\n"
        "% 平民求生手册 — 单文件版\n"
        "% Dfrisc俱乐部文艺工作团 编著\n"
        "% 本文件由 tools/build_single.py 自多文件工程扁平化生成,\n"
        "% 自足可独立编译: xelatex 本文件, 连续三次(收敛目录与书签)\n"
        "% 注意: 图片路径为 assets/logo*.png, 需与本文件同级的 assets/ 目录\n"
        "% ============================================================\n"
    )
    OUTDIR.mkdir(exist_ok=True)
    # 会标是位图, 单文件版要能独立编译就必须把 assets/ 一起带过去
    assets_src, assets_dst = ROOT / "assets", OUTDIR / "assets"
    if assets_src.exists():
        assets_dst.mkdir(exist_ok=True)
        for png in assets_src.glob("logo*.png"):
            shutil.copy2(png, assets_dst / png.name)
    out = OUTDIR / OUTNAME
    out.write_text(header + single, encoding="utf-8")
    print(f"导语内联 {n} 处; 输出 {out} ({out.stat().st_size/1024:.0f} KB, "
          f"{(header+single).count(chr(10))+1} 行); 会标素材已复制到 {assets_dst}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

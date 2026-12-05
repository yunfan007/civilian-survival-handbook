# -*- coding: utf-8 -*-
"""
俱乐部会标预处理: 白底 JPG -> 透明底 PNG
用法: python tools/make_logo.py

处理要点:
  1. 从四角 flood fill 抠掉连通的白色背景(而不是全局按亮度抠),
     这样帆面/船体内部的白色高光不会被误删成透明洞。
  2. 阈值取 38: 足以吃掉 JPEG 白底噪点, 又不会伤到船体银色高光
     (与纯白差约 55)。
  3. 按 alpha 质量分位(0.4%~99.6%)裁边, 顺手甩掉原图左上角那条
     浅灰扫描瑕疵——它没被 flood fill 吃掉, 但质量占比远低于阈值。
  4. 深色底用描边版: 船体是深藏青, 直接压在藏青封面上会糊成一团,
     故按 alpha 膨胀生成一圈白描边垫底。
产出:
  assets/logo.png         原色透明版(浅底: 扉页/版权页)
  assets/logo-mono.png    单色灰版(页眉小尺寸, 与灰字行协调)
  assets/logo-outline.png 白描边版(深底: 封面/册分部页)
"""
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT.parent / "正文" / "素材" / "Dfrisc俱乐部会标.jpg"
OUT = ROOT / "assets"

THRESH = 38
MAGENTA = (255, 0, 255)


def cut_background(im: Image.Image) -> Image.Image:
    rgb = im.convert("RGB")
    w, h = rgb.size
    # 多颗种子, 覆盖白底可能被 logo 分割成多块的情况
    for seed in ((0, 0), (w - 1, 0), (0, h - 1), (w - 1, h - 1),
                 (2, 2), (w - 3, 2), (2, h - 3), (w - 3, h - 3)):
        ImageDraw.floodfill(rgb, seed, MAGENTA, thresh=THRESH)
    arr = np.asarray(rgb)
    bg = np.all(arr == np.array(MAGENTA, dtype=np.uint8), axis=2)

    out = im.convert("RGBA")
    alpha = np.where(bg, 0, 255).astype(np.uint8)
    # 1px 羽化: 深色底上不出现白边毛刺
    out.putalpha(Image.fromarray(alpha, "L").filter(ImageFilter.GaussianBlur(0.6)))
    return out


def crop_to_content(im: Image.Image, pad: int = 8) -> Image.Image:
    """按 alpha 质量分位裁剪, 排除极少量孤立瑕疵。"""
    a = np.asarray(im.split()[-1]).astype(np.float64)
    rows, cols = a.sum(axis=1), a.sum(axis=0)
    cy = np.cumsum(rows) / rows.sum()
    cx = np.cumsum(cols) / cols.sum()
    y0, y1 = int(np.searchsorted(cy, 0.004)), int(np.searchsorted(cy, 0.996))
    x0, x1 = int(np.searchsorted(cx, 0.004)), int(np.searchsorted(cx, 0.996))
    box = (max(x0 - pad, 0), max(y0 - pad, 0),
           min(x1 + pad, im.width), min(y1 + pad, im.height))
    return im.crop(box)


def to_mono(im: Image.Image, color=(91, 101, 112)) -> Image.Image:
    solid = Image.new("RGBA", im.size, color + (0,))
    solid.putalpha(im.split()[-1])
    return solid


def to_outline(im: Image.Image, radius: int = 7) -> Image.Image:
    """白描边垫底, 供深色背景使用。"""
    a = im.split()[-1]
    ring = a.filter(ImageFilter.MaxFilter(radius * 2 + 1))
    base = Image.new("RGBA", im.size, (255, 255, 255, 0))
    base.putalpha(ring)
    base.alpha_composite(im)
    return base


def main() -> int:
    OUT.mkdir(exist_ok=True)
    src = Image.open(SRC)
    logo = crop_to_content(cut_background(src))
    logo.save(OUT / "logo.png", dpi=(300, 300))
    to_mono(logo).save(OUT / "logo-mono.png", dpi=(300, 300))
    to_outline(logo).save(OUT / "logo-outline.png", dpi=(300, 300))
    print(f"源图 {src.size[0]}x{src.size[1]} -> 会标 {logo.size[0]}x{logo.size[1]}")
    for name in ("logo.png", "logo-mono.png", "logo-outline.png"):
        print(f"  {OUT / name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

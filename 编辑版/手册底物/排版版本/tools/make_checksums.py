# -*- coding: utf-8 -*-
r"""
生成离线包校验和。

用法: python tools/make_checksums.py
输出: offline/manifest/SHA256SUMS.txt

校验方式(二选一):
  · Git Bash / WSL:  cd offline && sha256sum -c manifest/SHA256SUMS.txt
  · Windows 自带:    Get-FileHash offline\packages\ctex.tar.lzma -Algorithm SHA256
"""
import hashlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent   # 编辑版/
OFF = ROOT / "工具" / "离线LaTeX环境"


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> int:
    targets = sorted(OFF.glob("packages/*.tar.lzma")) + sorted(OFF.glob("installer/*.exe"))
    lines = []
    for p in targets:
        rel = p.relative_to(OFF).as_posix()
        lines.append(f"{sha256(p)}  {rel}")
        print(f"  {rel}")
    out = OFF / "manifest" / "SHA256SUMS.txt"
    out.write_text(
        "# 离线包 SHA-256 校验和\n"
        "# 校验: cd offline && sha256sum -c manifest/SHA256SUMS.txt\n"
        + "\n".join(lines) + "\n",
        encoding="utf-8")
    print(f"\n已生成 {len(lines)} 条记录 -> {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

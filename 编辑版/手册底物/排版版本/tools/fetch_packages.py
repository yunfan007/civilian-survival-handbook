# -*- coding: utf-8 -*-
r"""
离线包下载器 — 从 CTAN 镜像批量取 MiKTeX 的 .tar.lzma 包

用法:
  python tools/fetch_packages.py --list offline/manifest/packages-installed.txt
  python tools/fetch_packages.py --list offline/manifest/packages-all.txt --dest offline/packages-full

特性:
  · 并发下载(默认 8), 断点续传(已存在且非空则跳过)
  · 失败自动重试 3 次, 最终失败写入 manifest/failed.txt
  · 每 20 个包打印一次进度, 便于后台运行时观察

为什么用 .tar.lzma 而不是直接拷已安装的文件:
  MiKTeX 的包仓库就是这个格式, 离线时把本目录设成 mpm 的 repository
  就能直接安装, 不需要联网, 也不需要手工摆放 .sty 到 texmf 树里。
"""
import argparse
import concurrent.futures as cf
import sys
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent          # 排版/
OFF = ROOT.parent / "工具" / "离线LaTeX环境"            # 编辑版/工具/离线LaTeX环境/
BASE = "https://mirrors.tuna.tsinghua.edu.cn/CTAN/systems/win32/miktex/tm/packages"
UA = {"User-Agent": "Mozilla/5.0 (offline-pack-builder)"}

_lock = threading.Lock()
_done = 0
_failed: list[str] = []
_total = 0


def load_names(path: Path) -> list[str]:
    names = []
    for ln in path.read_text(encoding="utf-8").splitlines():
        ln = ln.strip()
        if not ln or ln.startswith("#"):
            continue
        names.append(ln.split("\t")[0])
    return names


def fetch(name: str, dest: Path, retries: int = 3) -> tuple[str, str]:
    global _done
    out = dest / f"{name}.tar.lzma"
    if out.exists() and out.stat().st_size > 0:
        with _lock:
            _done += 1
        return name, "skip"
    url = f"{BASE}/{name}.tar.lzma"
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=90) as r, open(out, "wb") as f:
                while chunk := r.read(1 << 16):
                    f.write(chunk)
            with _lock:
                _done += 1
                if _done % 20 == 0 or _done == _total:
                    print(f"  {_done}/{_total}", flush=True)
            return name, "ok"
        except urllib.error.HTTPError as e:
            if e.code == 404:
                if out.exists():
                    out.unlink()
                with _lock:
                    _done += 1
                return name, "404"
            time.sleep(1.5 * (attempt + 1))
        except Exception:
            time.sleep(1.5 * (attempt + 1))
    if out.exists():
        out.unlink()
    with _lock:
        _done += 1
        _failed.append(name)
    return name, "fail"


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--list", required=True)
    ap.add_argument("--dest", default="packages")
    ap.add_argument("--jobs", type=int, default=8)
    a = ap.parse_args(argv)

    global _total
    names = load_names(Path(a.list))
    dest = OFF / a.dest
    dest.mkdir(parents=True, exist_ok=True)
    _total = len(names)
    print(f"待下载 {_total} 个包 -> {dest} (并发 {a.jobs})", flush=True)

    t0 = time.time()
    stats = {"ok": 0, "skip": 0, "404": 0, "fail": 0}
    with cf.ThreadPoolExecutor(max_workers=a.jobs) as ex:
        for _, st in ex.map(lambda n: fetch(n, dest), names):
            stats[st] = stats.get(st, 0) + 1

    size = sum(p.stat().st_size for p in dest.glob("*.tar.lzma")) / 1e6
    print(f"完成: 新增 {stats['ok']}, 跳过 {stats['skip']}, "
          f"仓库无此包 {stats['404']}, 失败 {stats['fail']}")
    print(f"目录合计 {size:.0f} MB, 用时 {time.time()-t0:.0f}s")

    if _failed:
        fp = OFF / "manifest" / "failed.txt"
        fp.write_text("\n".join(sorted(_failed)), encoding="utf-8")
        print(f"失败清单: {fp}")
        return 1
    return 0


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    raise SystemExit(main(sys.argv[1:]))
